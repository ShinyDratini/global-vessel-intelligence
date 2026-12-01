"""
Global Vessel Intelligence System (GVIS)

Destination Normalisation Engine
Phase 2.9D.2
"""

import re
import unicodedata

import pandas as pd


# =====================================================
# 1. Missing Destination Indicators
# =====================================================

INVALID_DESTINATIONS = {
    "",
    "UNKNOWN",
    "UNDEFINED",
    "N/A",
    "NA",
    "NONE",
    "NULL",
    "NOT AVAILABLE",
    "NOT DEFINED",
    "-",
    "--",
    "?",
    "0",
    "00",
    "000"
}


# =====================================================
# 2. Initial Destination Reference
# =====================================================

DESTINATION_MAPPINGS = {

    "SINGAPORE": {
        "normalized_destination": "SINGAPORE",
        "unlocode": "SGSIN",
        "country_code": "SG",
        "country_name": "Singapore",
        "location_type": "PORT"
    },

    "BATAM": {
        "normalized_destination": "BATAM",
        "unlocode": "IDBTM",
        "country_code": "ID",
        "country_name": "Indonesia",
        "location_type": "PORT"
    }

}


# =====================================================
# 3. Recognised Destination Aliases
# =====================================================

DESTINATION_ALIASES = {

    "SINGAPORE": "SINGAPORE",
    "SGSIN": "SINGAPORE",
    "SG SIN": "SINGAPORE",

    "BATAM": "BATAM",
    "IDBTM": "BATAM",
    "ID BTM": "BATAM"

}


# =====================================================
# 4. Clean Raw Destination
# =====================================================

def clean_destination(value):

    if value is None or pd.isna(value):
        return None

    value = unicodedata.normalize(
        "NFKC",
        str(value)
    )

    value = value.upper()

    # Remove AIS padding characters
    value = value.replace("@", " ")

    # Standardise whitespace
    value = re.sub(r"\s+", " ", value)

    value = value.strip()

    # Reject missing or invalid destinations
    if value in INVALID_DESTINATIONS:
        return None

    # Reject numeric-only destination placeholders
    if re.fullmatch(r"[0-9]+", value):
        return None

    return value


# =====================================================
# 5. Normalise Destination
# =====================================================

def normalize_destination(value):

    cleaned = clean_destination(value)

    result = {

        "raw_destination": cleaned,

        "normalized_destination": None,

        "unlocode": None,

        "country_code": None,

        "country_name": None,

        "location_type": None,

        "mapping_confidence": "UNRESOLVED",

        "mapping_notes": None

    }

    # Missing or invalid destination

    if cleaned is None:

        result["mapping_confidence"] = "MISSING"

        result["mapping_notes"] = (
            "Missing or invalid destination"
        )

        return result

    # Exact alias matching

    if cleaned in DESTINATION_ALIASES:

        canonical_name = (
            DESTINATION_ALIASES[cleaned]
        )

        reference = (
            DESTINATION_MAPPINGS[canonical_name]
        )

        result.update(reference)

        result["mapping_confidence"] = "HIGH"

        result["mapping_notes"] = (
            "Matched recognised destination alias"
        )

        return result

    # Unresolved destination

    result["normalized_destination"] = cleaned

    result["mapping_notes"] = (
        "Destination requires reference validation"
    )

    return result


# =====================================================
# 6. Batch Normalisation
# =====================================================

def normalize_destinations(values):

    results = [

        normalize_destination(value)

        for value in values

    ]

    return pd.DataFrame(results)


# =====================================================
# 7. Test Normalisation Engine
# =====================================================

def main():

    test_destinations = [

        "SINGAPORE",

        "SGSIN",

        "SG SIN",

        " singapore ",

        "SINGAPORE@@@",

        "BATAM",

        "ID BTM",

        "AEPB",

        "AEPA",

        "PEBGC",

        "SG PEBGC",

        "SGSIN PEBGC 1345LT",

        "UNKNOWN",

        "",

	"0",

	"000",

	"12345",

	"@@@",

        None

    ]

    results = normalize_destinations(
        test_destinations
    )

    print("\n" + "=" * 70)

    print("GVIS DESTINATION NORMALISATION TEST")

    print("=" * 70)

    print(

        results[[
            "raw_destination",
            "normalized_destination",
            "unlocode",
            "mapping_confidence"
        ]].to_string(index=False)

    )

    print("\nMAPPING SUMMARY")

    print("-" * 70)

    print(

        results["mapping_confidence"]
        .value_counts()
        .to_string()

    )

    print("=" * 70)


if __name__ == "__main__":

    main()
