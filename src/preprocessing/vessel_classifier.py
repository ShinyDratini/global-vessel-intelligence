"""
Global Vessel Intelligence System (GVIS)

AIS vessel type classification and reference data.
"""

from src.database.connection import database_connection


# =====================================================
# 1. Classify AIS Vessel Type
# =====================================================

def classify_vessel_type(ship_type):

    if ship_type is None or ship_type == 0:
        return "Unknown"

    if 1 <= ship_type <= 19:
        return "Reserved"

    if 20 <= ship_type <= 29:
        return "Wing in Ground"

    if ship_type == 30:
        return "Fishing"

    if ship_type in [31, 32]:
        return "Towing"

    if ship_type == 33:
        return "Dredging"

    if ship_type == 34:
        return "Diving Operations"

    if ship_type == 35:
        return "Military"

    if ship_type == 36:
        return "Sailing"

    if ship_type == 37:
        return "Pleasure Craft"

    if 38 <= ship_type <= 39:
        return "Reserved"

    if 40 <= ship_type <= 49:
        return "High Speed Craft"

    special_types = {
        50: "Pilot Vessel",
        51: "Search and Rescue",
        52: "Tug",
        53: "Port Tender",
        54: "Anti Pollution",
        55: "Law Enforcement",
        56: "Local Vessel",
        57: "Local Vessel",
        58: "Medical Transport",
        59: "Special Craft"
    }

    if ship_type in special_types:
        return special_types[ship_type]

    if 60 <= ship_type <= 69:
        return "Passenger"

    if 70 <= ship_type <= 79:
        return "Cargo"

    if 80 <= ship_type <= 89:
        return "Tanker"

    if 90 <= ship_type <= 99:
        return "Other"

    return "Unknown"


# =====================================================
# 2. Generate Vessel Description
# =====================================================

def get_vessel_description(ship_type):

    category = classify_vessel_type(ship_type)

    if category in [
        "Cargo",
        "Tanker",
        "Passenger",
        "High Speed Craft",
        "Wing in Ground",
        "Other"
    ]:

        subtype = ship_type % 10

        descriptions = {
            0: "All ships of this type",
            1: "Hazard category A",
            2: "Hazard category B",
            3: "Hazard category C",
            4: "Hazard category D",
            5: "Reserved",
            6: "Reserved",
            7: "Reserved",
            8: "Reserved",
            9: "No additional information"
        }

        if category in [
            "High Speed Craft",
            "Wing in Ground"
        ] and subtype == 9:

            return f"{category} - No additional information"

        return (
            f"{category} - "
            f"{descriptions[subtype]}"
        )

    return category


# =====================================================
# 3. Identify Commercial Cargo Categories
# =====================================================

def is_commercial_cargo(ship_type):

    return classify_vessel_type(
        ship_type
    ) in ["Cargo", "Tanker"]


# =====================================================
# 4. Generate Reference Records
# =====================================================

def generate_reference_records():

    records = []

    for ship_type in range(100):

        records.append((
            ship_type,
            classify_vessel_type(ship_type),
            get_vessel_description(ship_type),
            is_commercial_cargo(ship_type)
        ))

    return records


# =====================================================
# 5. Load Reference Data into MySQL
# =====================================================

def load_reference_data():

    records = generate_reference_records()

    query = """
        INSERT INTO vessel_type_reference (
            ship_type,
            vessel_category,
            vessel_description,
            is_commercial_cargo
        )
        VALUES (%s, %s, %s, %s) AS incoming

        ON DUPLICATE KEY UPDATE

            vessel_category =
                incoming.vessel_category,

            vessel_description =
                incoming.vessel_description,

            is_commercial_cargo =
                incoming.is_commercial_cargo
    """

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            cursor.executemany(
                query,
                records
            )

        finally:

            cursor.close()

    return len(records)


# =====================================================
# 6. Main Execution
# =====================================================

def main():

    total_records = load_reference_data()

    print("=" * 60)
    print("GVIS VESSEL CLASSIFICATION REPORT")
    print("=" * 60)

    print(
        f"Reference Codes Processed : "
        f"{total_records}"
    )

    print("\nCLASSIFICATION EXAMPLES")
    print("-" * 60)

    example_codes = [
        0, 30, 36, 37, 50,
        52, 60, 70, 71, 80,
        81, 89, 90
    ]

    for code in example_codes:

        print(
            f"{code:3} | "
            f"{classify_vessel_type(code):20} | "
            f"{get_vessel_description(code)}"
        )

    print("\nExecution Status : SUCCESS")
    print("=" * 60)


if __name__ == "__main__":

    main()
