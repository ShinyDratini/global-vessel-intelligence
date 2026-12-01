# Global Vessel Intelligence System (GVIS)

[![Launch Dashboard](https://img.shields.io/badge/Launch-Live_Demo-0284C7?style=for-the-badge&logo=streamlit&logoColor=white)](https://global-vessel-intelligence.streamlit.app/)

## Interactive Dashboard

Explore the Global Vessel Intelligence System online:

**https://global-vessel-intelligence.streamlit.app/**

The public dashboard demonstrates vessel movement analytics,
interactive maritime maps, trajectory analysis and fleet intelligence.

Note: The public demonstration uses synthetic vessel data.
The local system processes actual AIS observations through
an automated Python and MySQL data pipeline.

![Python](https://img.shields.io/badge/Python-3.11-blue)
![MySQL](https://img.shields.io/badge/MySQL-Database-orange)
![Tests](https://img.shields.io/badge/Tests-5%20Passed-brightgreen)
![License](https://img.shields.io/badge/License-MIT-green)
![Status](https://img.shields.io/badge/Status-In%20Development-yellow)

## Project Overview

The Global Vessel Intelligence System (GVIS) is an
end-to-end maritime data engineering and analytics platform
designed to transform Automatic Identification System (AIS)
observations into actionable vessel intelligence.

The system currently focuses on the Singapore Strait,
one of the world's most important maritime trade corridors.

GVIS combines automated AIS collection, relational database
architecture, incremental ETL, maritime analytics, destination
normalisation and vessel data quality scoring.

## Business Objectives

- Monitor commercial vessel movements.
- Analyse cargo and tanker fleet composition.
- Identify vessel movement patterns.
- Develop destination and maritime trade intelligence.
- Assess the quality and freshness of vessel observations.
- Establish a foundation for port congestion analytics.
- Support future ETA prediction and commodity flow modelling.

## Current Project Results

Development checkpoint: 1 December 2026 (SGT).

| Metric | Result |
|---|---:|
| Unique vessel profiles | 837 |
| Vessels with quality scores | 837 |
| Automated pipeline stages | 6 |
| SQL scripts | 21 |
| Latest 10 pipeline success rate | 100% |
| Average full pipeline runtime (2 runs) | 17.19 minutes |
| Historical scoring snapshots | 7 |
| Historical quality score records | 5,426 |
| Automated dependency tests passed | 5/5 |
| Duplicate integrated vessel profiles | 0 |
| Orphan position records | 0 |
| Orphan static records | 0 |
| Orphan quality scores | 0 |

## System Architecture

```mermaid
flowchart TD

    A[AISStream WebSocket API]

    A --> B[Dynamic AIS Collection]
    A --> C[Static AIS Collection]

    B --> D[Raw Position CSV]
    C --> E[Raw Static CSV]

    D --> F[Dynamic ETL]
    E --> G[Static ETL]

    F --> H[(MySQL Database)]
    G --> H

    H --> I[Vessel Intelligence Views]
    H --> J[Destination Normalisation]
    H --> K[Data Quality Scoring]

    I --> L[Integrated Maritime Intelligence]
    J --> L
    K --> L

    L --> M[Future Streamlit Dashboard]
    L --> N[Future Machine Learning Models]
```
For database relationships, schema definitions, data dictionary
and SQL scripts, refer to the
[Database Documentation](docs/DATABASE.md).
## Automated Data Pipeline

The automated pipeline consists of six stages.

| Stage | Description |
|---|---|
| 1 | Dynamic AIS collection |
| 2 | Static AIS collection |
| 3 | Dynamic AIS ingestion |
| 4 | Static AIS ingestion |
| 5 | Destination reference loading |
| 6 | Vessel quality scoring |

Pipeline capabilities include:

- Incremental file ingestion
- SHA-256 file fingerprinting
- Duplicate observation prevention
- Database transaction management
- Automatic retry with exponential backoff
- Stage dependency management
- Execution locking
- Rotating application logs
- Pipeline execution monitoring
- Historical quality score storage
- Retry-safe quality scoring snapshots
- Windows Task Scheduler configuration

## Maritime Intelligence

### Fleet Composition

- Vessel type classification
- Cargo and tanker segmentation
- Vessel dimensions and draught analysis
- Commercial fleet composition
- Vessel profile completeness

### Movement Intelligence

- Stationary vessel identification
- Slow-moving and cruising vessel classification
- Historical movement transitions
- Observation frequency analysis
- Position freshness assessment

### Destination Intelligence

- AIS destination normalisation
- Port and country reference mapping
- UN/LOCODE integration
- Destination mapping confidence
- Commercial destination concentration analysis
- Unresolved destination prioritisation

### Data Quality Intelligence

GVIS uses a rule-based scoring framework to assess
the analytical suitability of vessel observations.

| Component | Maximum Score |
|---|---:|
| Attribute completeness | 35 |
| Observation freshness | 25 |
| Navigation consistency | 20 |
| Historical observation depth | 20 |
| Total | 100 |

Each scoring execution generates a historical snapshot
that can be linked to its corresponding pipeline execution.

## Historical Data Quality Results

| Metric | Initial | Latest |
|---|---:|---:|
| Vessels scored | 706 | 837 |
| Average quality score | 41.56 | 50.14 |
| Completeness | 17.98 | 20.62 |
| Freshness | 8.24 | 12.49 |
| Consistency | 12.20 | 13.01 |
| Historical depth | 3.13 | 4.02 |

The average fleet quality score increased by 20.64%
between the initial and latest stored scoring snapshots.

Changes in fleet composition and observation freshness
should be considered when interpreting these results.

## Technology Stack

| Category | Technology |
|---|---|
| Programming | Python |
| Database | MySQL |
| Data processing | Pandas, NumPy |
| Data collection | WebSockets, AISStream |
| Database connectivity | MySQL Connector |
| Geospatial analysis | GeoPandas, Shapely, Geopy |
| Visualisation | Matplotlib, Seaborn, Folium |
| Automation | Windows Task Scheduler |
| Testing | Pytest, unittest |
| Version control | Git, GitHub |
| Future dashboard | Streamlit, Plotly |
| Future machine learning | Scikit-learn, XGBoost |

## Repository Structure

```text
global-vessel-intelligence/
|
|-- config/
|-- data/
|   |-- raw/
|   |-- processed/
|   |-- reference/
|
|-- notebooks/
|-- src/
|   |-- analytics/
|   |-- database/
|   |-- ingestion/
|   |-- preprocessing/
|   |-- pipeline/
|   |-- models/
|   |-- reporting/
|   |-- utils/
|
|-- sql/
|-- scripts/
|-- tests/
|-- dashboard/
|-- docs/
|-- reports/
|-- logs/
|
|-- .env.example
|-- .gitignore
|-- requirements.txt
|-- README.md
|-- LICENSE
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/ShinyDratini/global-vessel-intelligence.git

cd global-vessel-intelligence
```

### 2. Create the Python environment

```bash
conda create -n gvis python=3.11 -y

conda activate gvis

pip install -r requirements.txt
```

### 3. Configure environment variables

Create a local `.env` file using `.env.example`
as a configuration template.

Configure your own AISStream API key and MySQL credentials.

Never commit the `.env` file to version control.

### 4. Initialise the database

Execute the database schema, migration and view creation
scripts in dependency order.

Refer to the database documentation for setup instructions.

Migration scripts should not be repeatedly executed
against an already configured database.

### 5. Run the automated pipeline

```bash
python -m src.pipeline.run_pipeline
```

### 6. Process existing observations only

```bash
python -m src.pipeline.run_pipeline --skip-collection
```

### 7. Generate vessel quality scores

```bash
python -m src.analytics.vessel_quality_loader
```

### 8. Run automated tests

```bash
python -m pytest tests -v
```

## Testing and Reliability

Automated dependency tests cover:

- Successful pipeline execution
- Dynamic ingestion failure
- Static ingestion failure
- Destination loading failure
- Quality scoring failure

Additional validation includes:

- Duplicate profile detection
- Referential integrity checks
- Score component validation
- Historical snapshot validation
- Sequential retry idempotency

## Project Roadmap

| Phase | Description | Status |
|---|---|---|
| 1 | Project setup and AIS collection | Completed |
| 2 | Database, ETL and maritime intelligence | Finalising |
| 3 | Vessel tracking and trajectory analytics | Planned |
| 4 | Port congestion and geofencing | Planned |
| 5 | ETA prediction and machine learning | Planned |
| 6 | Commodity flow intelligence | Planned |
| 7 | Maritime risk and anomaly detection | Planned |
| 8 | Interactive Streamlit dashboard | Planned |
| 9 | Advanced automation | Planned |
| 10 | Deployment | Planned |

## Current Limitations

- AIS collection is intermittent rather than continuous.
- Monitoring currently focuses on the Singapore Strait.
- Historical vessel observation depth remains limited.
- AIS destinations are self-reported and may be ambiguous.
- Vessel type does not establish actual cargo carried.
- Navigation inconsistencies are indicators, not confirmed
  maritime incidents.
- Data quality scores are heuristic rather than externally
  validated reliability measures.
- Local scheduled execution depends on computer availability.
- ETA prediction and commodity flow modelling are future work.

## Data Source

AIS observations are collected using AISStream.

https://aisstream.io/

Raw AIS observations, database credentials and generated
data reports are excluded from the public repository.

Users must comply with applicable data provider terms.

## License

This project's source code is distributed under the MIT License.
Third-party AIS data remains subject to its applicable terms.

## Author

Developed as an independent maritime analytics and
data engineering portfolio project, combining logistics
domain knowledge with Python, SQL, automation and analytics.