"""
Global Vessel Intelligence System (GVIS)

AIS static and voyage-related data collector.
"""

import asyncio
import csv
import json
import os
import logging

from pathlib import Path
from datetime import datetime, timezone

import websockets
from dotenv import load_dotenv


# =====================================================
# 1. Configuration
# =====================================================

BASE_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = BASE_DIR / "data" / "raw"
LOG_DIR = BASE_DIR / "logs"

RAW_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / ".env", override=True)

API_KEY = os.getenv("AISSTREAM_API_KEY")

AISSTREAM_URL = "wss://stream.aisstream.io/v0/stream"

COLLECTION_DURATION = 600

BOUNDING_BOXES = [
    [
        [0.8, 103.3],
        [1.6, 104.5]
    ]
]


# =====================================================
# 2. Logging Configuration
# =====================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / "ais_static_collection.log",
            encoding="utf-8"
        ),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


# =====================================================
# 3. CSV Output Fields
# =====================================================

FIELDNAMES = [
    "received_at_utc",
    "mmsi",
    "imo_number",
    "ship_name",
    "call_sign",
    "ship_type",
    "dimension_to_bow",
    "dimension_to_stern",
    "dimension_to_port",
    "dimension_to_starboard",
    "draught",
    "destination",
    "eta_month",
    "eta_day",
    "eta_hour",
    "eta_minute",
    "message_type"
]


# =====================================================
# 4. Parse Static AIS Messages
# =====================================================

def parse_static_message(data):

    message_type = data.get("MessageType")

    if message_type != "ShipStaticData":
        return None

    metadata = data.get("MetaData", {})

    message = data.get("Message", {}).get(
        "ShipStaticData", {}
    )

    if not message:
        return None

    mmsi = message.get(
        "UserID",
        metadata.get("MMSI")
    )

    if mmsi is None:
        return None

    mmsi = str(mmsi).strip()

    if len(mmsi) != 9 or not mmsi.isdigit():
        return None

    dimensions = message.get("Dimension") or {}

    eta = message.get("Eta") or {}

    ship_name = (
        message.get("Name")
        or metadata.get("ShipName")
        or ""
    )

    return {
        "received_at_utc":
            datetime.now(timezone.utc).isoformat(),

        "mmsi": mmsi,

        "imo_number":
            message.get("ImoNumber"),

        "ship_name":
            ship_name.strip(),

        "call_sign":
            str(message.get("CallSign") or "").strip(),

        "ship_type":
            message.get("Type"),

        "dimension_to_bow":
            dimensions.get("A"),

        "dimension_to_stern":
            dimensions.get("B"),

        "dimension_to_port":
            dimensions.get("C"),

        "dimension_to_starboard":
            dimensions.get("D"),

        "draught":
            message.get("MaximumStaticDraught"),

        "destination":
            str(message.get("Destination") or "").strip(),

        "eta_month":
            eta.get("Month"),

        "eta_day":
            eta.get("Day"),

        "eta_hour":
            eta.get("Hour"),

        "eta_minute":
            eta.get("Minute"),

        "message_type":
            message_type
    }


# =====================================================
# 5. Collect Static AIS Data
# =====================================================

async def collect_static_data():

    if not API_KEY:

        raise ValueError(
            "AISSTREAM_API_KEY not found in .env"
        )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S")

    output_file = RAW_DIR / (
        f"ais_static_{timestamp}.csv"
    )

    subscription = {
        "APIKey": API_KEY,

        "BoundingBoxes": BOUNDING_BOXES,

        "FilterMessageTypes": [
            "ShipStaticData"
        ]
    }

    records_collected = 0

    unique_vessels = set()

    logger.info(
        "Connecting to AISStream..."
    )

    async with websockets.connect(
        AISSTREAM_URL,
        open_timeout=60,
        ping_interval=20,
        ping_timeout=30
    ) as websocket:

        await websocket.send(
            json.dumps(subscription)
        )

        logger.info(
            "Connected. Static subscription sent."
        )

        logger.info(
            "Collection duration: %s seconds",
            COLLECTION_DURATION
        )

        loop = asyncio.get_running_loop()

        start_time = loop.time()

        with open(
            output_file,
            "w",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=FIELDNAMES
            )

            writer.writeheader()

            while True:

                elapsed = loop.time() - start_time

                remaining = (
                    COLLECTION_DURATION - elapsed
                )

                if remaining <= 0:
                    break

                try:

                    raw_message = await asyncio.wait_for(
                        websocket.recv(),
                        timeout=min(30, remaining)
                    )

                except asyncio.TimeoutError:

                    continue

                try:

                    data = json.loads(raw_message)

                except json.JSONDecodeError:

                    logger.warning(
                        "Invalid JSON message skipped."
                    )

                    continue

                if "error" in data:

                    raise RuntimeError(
                        "AISStream returned an error. "
                        "Check API configuration."
                    )

                record = parse_static_message(data)

                if record is None:
                    continue

                writer.writerow(record)

                file.flush()

                records_collected += 1

                unique_vessels.add(
                    record["mmsi"]
                )

                if records_collected % 10 == 0:

                    logger.info(
                        "Records: %s | Unique vessels: %s",
                        records_collected,
                        len(unique_vessels)
                    )

    print("\n" + "=" * 60)
    print("GVIS STATIC AIS COLLECTION REPORT")
    print("=" * 60)

    print(
        f"Collection Duration : "
        f"{COLLECTION_DURATION} seconds"
    )

    print(
        f"Records Collected   : "
        f"{records_collected}"
    )

    print(
        f"Unique Vessels      : "
        f"{len(unique_vessels)}"
    )

    print(
        f"Output File         : "
        f"{output_file}"
    )

    print("=" * 60)


# =====================================================
# 6. Main Entry Point
# =====================================================

if __name__ == "__main__":

    asyncio.run(
        collect_static_data()
    )
