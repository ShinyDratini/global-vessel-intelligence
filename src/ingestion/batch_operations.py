"""
Global Vessel Intelligence System (GVIS)

Optimised batch database operations.
"""

from decimal import Decimal

import pandas as pd


BATCH_SIZE = 500


QUALITY_FLAGS = {
    "Underway but Stationary":
        "Vessel reports underway status but has low speed.",

    "Anchored but Moving":
        "Vessel reports anchored status but is moving.",

    "Moored but Moving":
        "Vessel reports moored status but is moving."
}


# =====================================================
# 1. Utility Functions
# =====================================================

def chunk_records(records, size=BATCH_SIZE):

    for start in range(0, len(records), size):

        yield records[start:start + size]


def nullable(value):

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        return value.item()

    return value


def mysql_datetime(value):

    timestamp = pd.Timestamp(value)

    if timestamp.tzinfo is not None:

        timestamp = (
            timestamp
            .tz_convert("UTC")
            .tz_localize(None)
        )

    return timestamp.to_pydatetime()


def coordinate(value):

    return Decimal(str(value)).quantize(
        Decimal("0.000001")
    )


def position_key(row):

    return (
        str(row["mmsi"]),
        mysql_datetime(row["received_at_utc"]),
        coordinate(row["latitude"]),
        coordinate(row["longitude"])
    )


# =====================================================
# 2. Batch Vessel Upsert
# =====================================================

def batch_upsert_vessels(cursor, df):

    query = """
        INSERT INTO vessels (
            mmsi,
            ship_name,
            first_seen_utc,
            last_seen_utc
        )
        VALUES (%s, %s, %s, %s) AS incoming

        ON DUPLICATE KEY UPDATE

            ship_name = CASE

                WHEN incoming.last_seen_utc
                     >= vessels.last_seen_utc

                THEN COALESCE(
                    incoming.ship_name,
                    vessels.ship_name
                )

                ELSE COALESCE(
                    vessels.ship_name,
                    incoming.ship_name
                )

            END,

            first_seen_utc = LEAST(
                vessels.first_seen_utc,
                incoming.first_seen_utc
            ),

            last_seen_utc = GREATEST(
                vessels.last_seen_utc,
                incoming.last_seen_utc
            )
    """

    records = []

    for mmsi, group in df.groupby("mmsi"):

        group = group.sort_values(
            "received_at_utc"
        )

        names = group["ship_name"].dropna()

        ship_name = (
            str(names.iloc[-1])[:120]
            if not names.empty
            else None
        )

        records.append((
            str(mmsi),
            ship_name,
            mysql_datetime(
                group["received_at_utc"].min()
            ),
            mysql_datetime(
                group["received_at_utc"].max()
            )
        ))

    for batch in chunk_records(records):

        cursor.executemany(query, batch)

    return len(records)


# =====================================================
# 3. Bulk Position Key Matching
# =====================================================

def fetch_existing_positions(cursor, keys):

    existing = {}

    for batch in chunk_records(keys):

        placeholders = ", ".join(
            ["(%s, %s, %s, %s)"] * len(batch)
        )

        query = f"""
            SELECT
                position_id,
                mmsi,
                received_at_utc,
                latitude,
                longitude
            FROM ais_positions
            WHERE (
                mmsi,
                received_at_utc,
                latitude,
                longitude
            ) IN ({placeholders})
        """

        parameters = tuple(
            value
            for key in batch
            for value in key
        )

        cursor.execute(query, parameters)

        for result in cursor.fetchall():

            position_id = result[0]

            key = (
                str(result[1]),
                result[2],
                coordinate(result[3]),
                coordinate(result[4])
            )

            existing[key] = position_id

    return existing


# =====================================================
# 4. Prepare Position Records
# =====================================================

def prepare_position(row):

    heading = nullable(row["true_heading"])
    status = nullable(row["navigation_status"])

    return (
        str(row["mmsi"]),
        mysql_datetime(row["received_at_utc"]),
        coordinate(row["latitude"]),
        coordinate(row["longitude"]),
        nullable(row["speed_over_ground"]),
        nullable(row["course_over_ground"]),
        int(heading) if heading is not None else None,
        int(status) if status is not None else None,
        nullable(row["rate_of_turn"]),
        nullable(row["position_accuracy"]),
        nullable(row["message_type"]),
        row["movement_status"],
        row["source_file"]
    )


# =====================================================
# 5. Batch Position Insertion
# =====================================================

def batch_insert_positions(cursor, df):

    rows = df.to_dict("records")

    keys = [
        position_key(row)
        for row in rows
    ]

    existing = fetch_existing_positions(
        cursor,
        keys
    )

    new_rows = []

    records_skipped = 0

    for row in rows:

        key = position_key(row)

        if key in existing:

            records_skipped += 1

        else:

            new_rows.append(row)

    query = """
        INSERT INTO ais_positions (
            mmsi,
            received_at_utc,
            latitude,
            longitude,
            speed_over_ground,
            course_over_ground,
            true_heading,
            navigation_status,
            rate_of_turn,
            position_accuracy,
            message_type,
            movement_status,
            source_file
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s
        )
    """

    records = [
        prepare_position(row)
        for row in new_rows
    ]

    records_inserted = 0

    for batch in chunk_records(records):

        cursor.executemany(query, batch)

        records_inserted += cursor.rowcount

    flags_inserted = batch_insert_quality_flags(
        cursor,
        new_rows
    )

    return {
        "records_inserted": records_inserted,
        "records_skipped": records_skipped,
        "flags_inserted": flags_inserted
    }


# =====================================================
# 6. Batch Data Quality Flag Insertion
# =====================================================

def batch_insert_quality_flags(cursor, rows):

    flagged_rows = [
        row for row in rows
        if row["data_quality_flag"] in QUALITY_FLAGS
    ]

    if not flagged_rows:
        return 0

    keys = [
        position_key(row)
        for row in flagged_rows
    ]

    position_ids = fetch_existing_positions(
        cursor,
        keys
    )

    records = []

    for row in flagged_rows:

        key = position_key(row)

        position_id = position_ids[key]

        flag = row["data_quality_flag"]

        records.append((
            position_id,
            flag,
            QUALITY_FLAGS[flag],
            "WARNING"
        ))

    query = """
        INSERT INTO data_quality_flags (
            position_id,
            flag_type,
            flag_description,
            severity
        )
        VALUES (%s, %s, %s, %s)
    """

    flags_inserted = 0

    for batch in chunk_records(records):

        cursor.executemany(query, batch)

        flags_inserted += cursor.rowcount

    return flags_inserted
