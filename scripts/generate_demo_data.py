"""
GVIS Public Demonstration Data Generator

Generates fictional vessel observations.
Does not query MySQL or read actual AIS records.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.analytics.trajectory_builder import (
    build_trajectories
)

from src.analytics.trajectory_quality import (
    generate_quality_scores
)

from src.analytics.voyage_segmenter import (
    segment_voyages,
    build_episode_summary
)

from src.analytics.movement_behaviour import (
    build_vessel_profiles
)

# =====================================================
# 1. Configuration
# =====================================================

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "demo_data"

RNG = np.random.default_rng(42)

VESSEL_COUNT = 300
OBSERVATIONS_PER_VESSEL = 12

SNAPSHOT_ID = "synthetic_demo_v1"

SNAPSHOT_TIME = pd.Timestamp(
    "2026-12-01 12:00:00",
    tz="UTC"
)

for folder in [
    OUTPUT / "movement_behaviour",
    OUTPUT / "voyages",
    OUTPUT / "dashboard" / SNAPSHOT_ID
]:
    folder.mkdir(parents=True, exist_ok=True)

# =====================================================
# 2. Generate Fictional Vessels
# =====================================================

categories = (
    ["Tanker"] * 100
    + ["Cargo"] * 120
    + ["Tug"] * 30
    + ["Passenger"] * 20
    + ["Fishing"] * 15
    + ["Unknown"] * 15
)

RNG.shuffle(categories)

vessel_records = []
position_records = []

position_id = 1

for i, category in enumerate(categories):

    mmsi = str(990000001 + i)

    ship_name = (
        f"DEMO {category.upper()} {i + 1:03d}"
    )

    commercial = int(
        category in ["Cargo", "Tanker"]
    )

    if category == "Tanker":

        length = RNG.uniform(120, 330)
        beam = length * RNG.uniform(0.14, 0.19)
        draught = RNG.uniform(6, 18)
        ship_type = int(RNG.integers(80, 90))

    elif category == "Cargo":

        length = RNG.uniform(90, 350)
        beam = length * RNG.uniform(0.13, 0.18)
        draught = RNG.uniform(4, 15)
        ship_type = int(RNG.integers(70, 80))

    else:

        length = RNG.uniform(15, 100)
        beam = length * 0.22
        draught = RNG.uniform(1, 6)

        ship_type = {
            "Tug": 52,
            "Passenger": 60,
            "Fishing": 30,
            "Unknown": 0
        }.get(category, 0)

    destination = str(RNG.choice([
        "SINGAPORE",
        "BATAM",
        "PORT KLANG",
        "ROTTERDAM",
        "SHANGHAI",
        "FUJAIRAH",
        "UNKNOWN"
    ]))

    vessel_records.append({
        "mmsi": mmsi,
        "ship_name": ship_name,
        "imo_number": None,
        "call_sign": f"DEMO{i + 1:03d}",
        "ship_type": ship_type,
        "vessel_category": category,
        "vessel_description": (
            f"Synthetic {category}"
        ),
        "is_commercial_cargo": commercial,
        "vessel_length_m": round(length, 2),
        "vessel_beam_m": round(beam, 2),
        "draught_m": round(draught, 2),
        "destination": destination
    })

    # Synthetic maritime observation corridor.
    # These are not verified navigable routes.

    longitude = RNG.uniform(103.55, 104.15)

    latitude = (
        1.15
        + 0.12 * (longitude - 103.85)
        + RNG.uniform(-0.025, 0.025)
    )

    behaviour = str(RNG.choice(
        ["Stationary", "Moving", "Mixed"],
        p=[0.45, 0.35, 0.20]
    ))

    direction = int(RNG.choice([-1, 1]))

    observation_age = float(
        RNG.uniform(0, 18)
    )

    end_time = SNAPSHOT_TIME - pd.Timedelta(
        hours=observation_age
    )

    start_time = end_time - pd.Timedelta(
        minutes=55
    )

    cruising_speed = float(
        RNG.uniform(5, 18)
    )

    for j in range(OBSERVATIONS_PER_VESSEL):

        timestamp = start_time + pd.Timedelta(
            minutes=j * 5
        )

        if behaviour == "Stationary":

            speed = float(RNG.uniform(0, 0.15))

        elif behaviour == "Moving":

            speed = cruising_speed

        else:

            speed = (
                0.1 if j < 5
                else cruising_speed
            )

        if speed < 0.5:
            movement = "Stationary"
            navigation_status = 1

        elif speed < 5:
            movement = "Slow Moving"
            navigation_status = 0

        elif speed < 15:
            movement = "Cruising"
            navigation_status = 0

        else:
            movement = "High Speed"
            navigation_status = 0

        course = 90 if direction == 1 else 270

        if j > 0:

            distance_nm = speed * 5 / 60

            longitude += (
                direction
                * distance_nm
                / (
                    60
                    * np.cos(np.radians(latitude))
                )
            )

        position_records.append({
            "position_id": position_id,
            "mmsi": mmsi,
            "ship_name": ship_name,
            "received_at_utc": timestamp,
            "latitude": round(latitude, 6),
            "longitude": round(longitude, 6),
            "speed_over_ground": round(speed, 2),
            "course_over_ground": float(course),
            "true_heading": course,
            "navigation_status": navigation_status,
            "movement_status": movement,
            "position_accuracy": 1,
            "rate_of_turn": 0.0
        })

        position_id += 1

positions = pd.DataFrame(position_records)
vessels = pd.DataFrame(vessel_records)

positions = positions.sort_values([
    "mmsi",
    "received_at_utc",
    "position_id"
]).reset_index(drop=True)

# =====================================================
# 3. Run Existing GVIS Analytics Engine
# =====================================================

print("Building synthetic trajectories...")

trajectories = build_trajectories(positions)

print("Generating trajectory quality scores...")

quality = generate_quality_scores(
    trajectories
)

print("Segmenting vessel movements...")

segments = segment_voyages(quality)

print("Building voyage episodes...")

episodes = build_episode_summary(
    segments
)

print("Building movement behaviour profiles...")

profiles = build_vessel_profiles(
    segments,
    episodes
)

# =====================================================
# 4. Export Movement Analytics
# =====================================================

segments.to_csv(
    OUTPUT / "voyages"
    / "voyage_segments_20261201_120000.csv",
    index=False
)

episodes.to_csv(
    OUTPUT / "voyages"
    / "voyage_episodes_20261201_120000.csv",
    index=False
)

profiles.to_csv(
    OUTPUT / "movement_behaviour"
    / "vessel_movement_profiles_20261201_120000.csv",
    index=False
)

# =====================================================
# 5. Export Maritime Overview Snapshot
# =====================================================

snapshot_dir = (
    OUTPUT / "dashboard" / SNAPSHOT_ID
)

latest_positions = (
    positions
    .sort_values("received_at_utc")
    .drop_duplicates("mmsi", keep="last")
    .drop(columns=["ship_name"])
)

vessels.to_csv(
    snapshot_dir / "vessel_profiles.csv",
    index=False
)

latest_positions.to_csv(
    snapshot_dir / "latest_vessel_positions.csv",
    index=False
)

summary = pd.DataFrame([{
    "total_vessels": len(vessels),
    "total_positions": len(positions),
    "total_static_records": len(vessels),
    "latest_position_utc": (
        positions["received_at_utc"].max()
    )
}])

summary.to_csv(
    snapshot_dir / "database_summary.csv",
    index=False
)

metadata = {
    "snapshot_id": SNAPSHOT_ID,
    "generated_at_utc": SNAPSHOT_TIME.isoformat(),
    "data_source": "Synthetic demonstration data",
    "is_synthetic": True
}

with open(
    OUTPUT / "dashboard" / "latest.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(metadata, file, indent=4)

# =====================================================
# 6. Summary
# =====================================================

print()
print("=" * 65)
print("GVIS SYNTHETIC DEMONSTRATION SUMMARY")
print("=" * 65)

print(f"Fictional vessels: {len(vessels):,}")
print(f"Synthetic positions: {len(positions):,}")
print(f"Trajectory segments: {len(segments):,}")
print(f"Voyage episodes: {len(episodes):,}")
print(f"Movement profiles: {len(profiles):,}")
print(f"Output directory: {OUTPUT}")
print("Actual AIS records exported: 0")
print("Status: SUCCESS")