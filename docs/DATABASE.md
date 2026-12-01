\# GVIS Database Documentation



\## 1. Database Overview



Database name: `global\_vessel\_intelligence`



Database engine: MySQL



The database supports historical AIS observation storage,

incremental ingestion, vessel intelligence, destination

normalisation, pipeline monitoring and data quality scoring.



\## 2. Entity Relationship Diagram



```mermaid

erDiagram



&#x20;   vessels ||--o{ ais\_positions : contains

&#x20;   vessels ||--o{ vessel\_static\_data : contains

&#x20;   vessels ||--o{ vessel\_quality\_scores : receives

&#x20;   ais\_positions ||--o{ data\_quality\_flags : generates

&#x20;   pipeline\_runs ||--o{ pipeline\_stage\_runs : contains



&#x20;   vessels {

&#x20;       char mmsi PK

&#x20;       varchar ship\_name

&#x20;       datetime first\_seen\_utc

&#x20;       datetime last\_seen\_utc

&#x20;   }



&#x20;   ais\_positions {

&#x20;       bigint position\_id PK

&#x20;       char mmsi FK

&#x20;       datetime received\_at\_utc

&#x20;       decimal latitude

&#x20;       decimal longitude

&#x20;       decimal speed\_over\_ground

&#x20;       varchar movement\_status

&#x20;   }



&#x20;   vessel\_static\_data {

&#x20;       bigint static\_id PK

&#x20;       char mmsi FK

&#x20;       char imo\_number

&#x20;       int ship\_type

&#x20;       varchar destination

&#x20;       decimal draught

&#x20;       datetime received\_at\_utc

&#x20;   }



&#x20;   data\_quality\_flags {

&#x20;       bigint flag\_id PK

&#x20;       bigint position\_id FK

&#x20;       varchar flag\_type

&#x20;       varchar severity

&#x20;   }



&#x20;   vessel\_quality\_scores {

&#x20;       bigint quality\_score\_id PK

&#x20;       char scoring\_run\_id

&#x20;       char mmsi FK

&#x20;       decimal data\_quality\_score

&#x20;       varchar quality\_grade

&#x20;       datetime scored\_at\_utc

&#x20;   }



&#x20;   pipeline\_runs {

&#x20;       char pipeline\_id PK

&#x20;       datetime started\_at\_utc

&#x20;       int total\_stages

&#x20;       int successful\_stages

&#x20;       varchar execution\_status

&#x20;   }



&#x20;   pipeline\_stage\_runs {

&#x20;       bigint stage\_run\_id PK

&#x20;       char pipeline\_id FK

&#x20;       varchar stage\_name

&#x20;       varchar execution\_status

&#x20;       int attempts

&#x20;       int retries

&#x20;   }

```



The diagram represents the core enforced foreign-key

relationships. Reference tables and analytical views

are documented separately.



\## 3. Core Database Tables



| Table | Purpose |

|---|---|

| vessels | Master vessel registry identified by MMSI |

| ais\_positions | Historical dynamic AIS observations |

| vessel\_static\_data | Historical static vessel observations |

| data\_quality\_flags | Position and navigation consistency flags |

| ingestion\_logs | File ingestion execution history |

| processed\_files | File fingerprinting and processing registry |

| vessel\_quality\_scores | Historical vessel quality snapshots |

| pipeline\_runs | Pipeline-level execution monitoring |

| pipeline\_stage\_runs | Individual stage execution monitoring |



\## 4. Key Data Dictionary



| Field | Description | Unit |

|---|---|---|

| mmsi | Maritime Mobile Service Identity | 9-digit identifier |

| imo\_number | IMO ship identification number | 7-digit identifier |

| latitude | Vessel latitude | Decimal degrees |

| longitude | Vessel longitude | Decimal degrees |

| speed\_over\_ground | Reported vessel speed | Knots |

| course\_over\_ground | Reported course of movement | Degrees |

| true\_heading | Reported vessel heading | Degrees |

| navigation\_status | AIS navigation status code | Category |

| ship\_type | AIS vessel type code | Category |

| draught | Reported vessel draught | Metres |

| destination | Self-reported AIS destination | Text |

| received\_at\_utc | Observation reception timestamp | UTC |

| reported\_eta\_utc | Estimated reported arrival timestamp | UTC |

| data\_quality\_score | Composite data quality score | 0-100 |

| quality\_rank | Dense rank within scoring execution | Integer |

| scoring\_run\_id | Unique scoring execution identifier | 12 characters |



\## 5. Analytical Views



\### Vessel Intelligence



\- vw\_latest\_vessel\_positions

\- vw\_latest\_vessel\_static

\- vw\_vessel\_profiles

\- vw\_tanker\_profiles



\### Destination Intelligence



\- vw\_destination\_intelligence



\### Data Quality Intelligence



\- vw\_vessel\_observation\_quality

\- vw\_vessel\_quality\_input

\- vw\_latest\_vessel\_quality

\- vw\_vessel\_quality\_intelligence

\- vw\_commercial\_quality\_intelligence

\- vw\_tanker\_quality\_intelligence

\- vw\_high\_quality\_vessels



These views provide reusable analytical datasets without

requiring consumers to reconstruct complex joins.



\## 6. SQL Script Catalogue



| Script | Purpose |

|---|---|

| 01\_create\_tables.sql | Core database schema |

| 02\_ingestion\_upgrade.sql | Incremental ingestion registry |

| 03\_static\_data\_upgrade.sql | Static observation schema upgrade |

| 04\_vessel\_type\_reference.sql | Vessel classification reference |

| 05\_vessel\_intelligence\_views.sql | Integrated vessel profiles |

| 06\_fleet\_composition.sql | Fleet composition analytics |

| 07\_tanker\_intelligence.sql | Tanker analytics |

| 08\_data\_quality\_analysis.sql | Data quality assessment |

| 09\_ingestion\_monitoring.sql | Ingestion and pipeline monitoring queries |

| 10\_pipeline\_monitoring.sql | Pipeline monitoring schema |

| 11\_advanced\_fleet\_analytics.sql | Advanced fleet analytics |

| 12\_vessel\_movement\_analytics.sql | Movement intelligence |

| 13\_destination\_reference.sql | Destination reference architecture |

| 14\_destination\_intelligence\_views.sql | Destination analytical views |

| 15\_destination\_flow\_analytics.sql | Destination flow analysis |

| 16\_destination\_validation.sql | Destination validation |

| 17\_destination\_quality\_remediation.sql | Destination quality remediation |

| 18\_vessel\_quality\_views.sql | Quality scoring input views |

| 19\_vessel\_quality\_scores.sql | Historical quality score storage |

| 20\_quality\_intelligence\_views.sql | Integrated quality intelligence |

| 21\_final\_phase2\_validation.sql | Database integrity validation |



\## 7. Database Initialisation



For a new database, the intended schema dependency

sequence is:



1\. 01\_create\_tables.sql

2\. 02\_ingestion\_upgrade.sql

3\. 03\_static\_data\_upgrade.sql

4\. 04\_vessel\_type\_reference.sql

5\. 05\_vessel\_intelligence\_views.sql

6\. 10\_pipeline\_monitoring.sql

7\. 13\_destination\_reference.sql

8\. 14\_destination\_intelligence\_views.sql

9\. 17\_destination\_quality\_remediation.sql

10\. 18\_vessel\_quality\_views.sql

11\. 19\_vessel\_quality\_scores.sql

12\. 20\_quality\_intelligence\_views.sql



Review each script before execution.



Some scripts contain both schema statements and

analytical validation queries. Execute schema statements

first, followed by reference data loading and validation.



Populate the vessel type reference and destination

reference data using the corresponding Python modules.



The complete fresh-install sequence has not yet been

independently validated against an empty database.



Do not repeatedly execute ALTER TABLE migrations against

an existing database.



\## 8. Data Integrity Controls



GVIS implements:



\- Primary and foreign key constraints

\- Unique observation identifiers

\- Duplicate observation prevention

\- SHA-256 file fingerprinting

\- Coordinate range validation

\- Transaction-based database writes

\- Historical scoring snapshot preservation

\- Quality score component validation

\- Pipeline execution locking

\- Dependency-aware stage execution



\## 9. Historical Quality Scoring



Each vessel receives a composite score based on:



| Component | Maximum |

|---|---:|

| Completeness | 35 |

| Freshness | 25 |

| Consistency | 20 |

| Historical depth | 20 |

| Total | 100 |



Quality scores are stored as historical snapshots

rather than overwritten.



For pipeline-generated scores, scoring\_run\_id matches

the pipeline\_id.



This is a logical relationship rather than an enforced

foreign key because standalone scoring executions

are also supported.



\## 10. Database Validation Results



Development checkpoint: 1 December 2026 (SGT).



| Validation | Result |

|---|---:|

| Master vessel profiles | 837 |

| Integrated vessel profiles | 837 |

| Unique integrated quality profiles | 837 |

| Vessels with quality scores | 837 |

| Duplicate integrated profiles | 0 |

| Orphan position records | 0 |

| Orphan static records | 0 |

| Orphan quality scores | 0 |



\## 11. Security and Data Governance



\- Database credentials are stored in a local .env file.

\- Credentials must never be committed to GitHub.

\- Raw AIS observations are excluded from version control.

\- Generated reports and runtime logs remain local.

\- Third-party AIS data is subject to provider terms.

\- Observation timestamps are standardised to UTC.



\## 12. Current Limitations



\- Historical observations are collected intermittently.

\- AIS destinations may be incomplete or ambiguous.

\- Vessel characteristics are self-reported.

\- Quality scores are heuristic indicators.

\- Database performance at production scale has not

&#x20; yet been benchmarked.

\- Database backup and disaster recovery procedures

&#x20; remain future development work.
