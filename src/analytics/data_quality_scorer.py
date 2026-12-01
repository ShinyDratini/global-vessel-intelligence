"""
Global Vessel Intelligence System (GVIS)

Vessel Data Quality Scoring Engine
Phase 2.9E.3
"""

import math

import pandas as pd

from src.preprocessing.destination_normalizer import (
    clean_destination
)


# =====================================================
# 1. Scoring Configuration
# =====================================================

ATTRIBUTE_WEIGHTS = {
    "position": 7,
    "static": 5,
    "imo": 4,
    "ship_type": 4,
    "length": 3,
    "beam": 2,
    "draught": 3,
    "destination": 4,
    "eta": 3
}


# =====================================================
# 2. Attribute Availability
# =====================================================

def is_available(value):

    if value is None or pd.isna(value):
        return False

    if isinstance(value, str):
        return bool(value.strip())

    return True


def is_positive(value):

    if not is_available(value):
        return False

    try:
        number = float(value)

        return math.isfinite(number) and number > 0

    except (ValueError, TypeError):
        return False


# =====================================================
# 3. Attribute Completeness Score
# Maximum: 35 points
# =====================================================

def score_completeness(profile):

    checks = {

        "position":
            profile.get("has_position_data") == 1,

        "static":
            profile.get("has_static_data") == 1,

        "imo":
            is_available(profile.get("imo_number")),

        "ship_type":
            is_available(profile.get("vessel_category"))
            and profile.get("vessel_category")
            not in ("Unknown", "Reserved"),

        "length":
            is_positive(profile.get("vessel_length_m")),

        "beam":
            is_positive(profile.get("vessel_beam_m")),

        "draught":
            is_positive(profile.get("draught_m")),

        "destination":
            clean_destination(
                profile.get("destination")
            ) is not None,

        "eta":
            is_available(
                profile.get("reported_eta_utc")
            )

    }

    return sum(

        ATTRIBUTE_WEIGHTS[attribute]

        for attribute, available in checks.items()

        if available

    )


# =====================================================
# 4. Position Freshness Score
# Maximum: 25 points
# =====================================================

def score_freshness(age_minutes):

    if not is_available(age_minutes):
        return 0

    try:
        age = float(age_minutes)

    except (ValueError, TypeError):
        return 0

    if not math.isfinite(age) or age < 0:
        return 0

    if age < 15:
        return 25

    if age < 60:
        return 20

    if age < 360:
        return 15

    if age < 1440:
        return 10

    if age < 10080:
        return 5

    return 0


# =====================================================
# 5. Navigation Consistency Score
# Maximum: 20 points
# =====================================================

def score_consistency(
    assessable_records,
    flagged_records
):

    if assessable_records <= 0:
        return 0

    if flagged_records < 0:
        raise ValueError(
            "Flagged records cannot be negative."
        )

    if flagged_records > assessable_records:
        raise ValueError(
            "Flagged records exceed assessable records."
        )

    flag_rate = (
        flagged_records / assessable_records
    )

    return round(
        20 * (1 - flag_rate),
        2
    )


# =====================================================
# 6. Historical Observation Depth
# Maximum: 20 points
# =====================================================

def score_history(position_records):

    if position_records <= 0:
        return 0

    if position_records == 1:
        return 2

    if position_records < 5:
        return 5

    if position_records < 10:
        return 10

    if position_records < 20:
        return 15

    return 20


# =====================================================
# 7. Data Quality Grade
# =====================================================

def assign_quality_grade(score):

    if score >= 85:
        return "Excellent"

    if score >= 70:
        return "Good"

    if score >= 50:
        return "Moderate"

    if score >= 30:
        return "Poor"

    return "Insufficient"


# =====================================================
# 8. Integrated Vessel Quality Score
# =====================================================

def calculate_quality_score(profile):

    completeness = score_completeness(
        profile
    )

    freshness = score_freshness(
        profile.get("position_age_minutes")
    )

    consistency = score_consistency(

        profile.get("assessable_records", 0),

        profile.get("flagged_records", 0)

    )

    history = score_history(
        profile.get("position_records", 0)
    )

    total_score = round(

        completeness
        + freshness
        + consistency
        + history,

        2

    )

    return {

        "mmsi": profile.get("mmsi"),

        "ship_name": profile.get("ship_name"),

        "completeness_score": completeness,

        "freshness_score": freshness,

        "consistency_score": consistency,

        "history_score": history,

        "data_quality_score": total_score,

        "quality_grade": assign_quality_grade(
            total_score
        )

    }


# =====================================================
# 9. Batch Scoring
# =====================================================

def calculate_quality_scores(profiles):

    results = [

        calculate_quality_score(profile)

        for profile in profiles

    ]

    return pd.DataFrame(results)


# =====================================================
# 10. Test Scoring Engine
# =====================================================

def main():

    complete_profile = {

        "mmsi": "TEST001",
        "ship_name": "COMPLETE VESSEL",

        "has_position_data": 1,
        "has_static_data": 1,

        "imo_number": "1234567",
        "vessel_category": "Tanker",

        "vessel_length_m": 330,
        "vessel_beam_m": 60,
        "draught_m": 18,

        "destination": "SGSIN",
        "reported_eta_utc": "2026-12-01",

        "position_age_minutes": 5,

        "position_records": 25,
        "assessable_records": 25,
        "flagged_records": 0

    }

    moderate_profile = {

        "mmsi": "TEST002",
        "ship_name": "MODERATE VESSEL",

        "has_position_data": 1,
        "has_static_data": 1,

        "imo_number": "1234567",
        "vessel_category": "Cargo",

        "vessel_length_m": 200,
        "vessel_beam_m": 32,
        "draught_m": None,

        "destination": "SGSIN",
        "reported_eta_utc": None,

        "position_age_minutes": 90,

        "position_records": 8,
        "assessable_records": 8,
        "flagged_records": 4

    }

    limited_profile = {

        "mmsi": "TEST003",
        "ship_name": "LIMITED VESSEL",

        "has_position_data": 1,
        "has_static_data": 0,

        "vessel_category": "Unknown",

        "position_age_minutes": 2000,

        "position_records": 1,
        "assessable_records": 1,
        "flagged_records": 1

    }

    missing_profile = {

        "mmsi": "TEST004",
        "ship_name": "MISSING DATA VESSEL",

        "has_position_data": 0,
        "has_static_data": 0,

        "destination": "0",

        "position_records": 0,
        "assessable_records": 0,
        "flagged_records": 0

    }

    profiles = [

        complete_profile,
        moderate_profile,
        limited_profile,
        missing_profile

    ]

    results = calculate_quality_scores(
        profiles
    )

    print("\n" + "=" * 75)

    print("GVIS DATA QUALITY SCORING TEST")

    print("=" * 75)

    print(results.to_string(index=False))

    # Validate expected results

    expected_scores = [100, 64, 14, 0]

    assert (
        results["data_quality_score"].tolist()
        == expected_scores
    )

    assert results[
        "data_quality_score"
    ].between(0, 100).all()

    assert score_freshness(-1) == 0

    assert score_consistency(0, 0) == 0

    assert clean_destination("0") is None

    print("\nAll scoring tests passed.")

    print("=" * 75)


if __name__ == "__main__":

    main()
