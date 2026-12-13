# Warehouse star schema (schema `warehouse`)

Syllabus: data warehouse models, star schema, concept hierarchies for OLAP roll-up / drill-down.

**Grain of the fact table:** one cleaned job posting (after dedup), from one source.
Many-to-many links (skills, cities) live in bridge tables, so cubes count postings with
`COUNT(DISTINCT job_key)`.

## Concept hierarchies (roll-up paths)

| Dimension | Hierarchy (fine → coarse) |
|---|---|
| dim_date | day → week → month → quarter → year |
| dim_location | city → state → region → All India |
| dim_role | role → role_family |
| dim_skill | skill → skill_category |
| dim_experience | min years → bucket (fresher / mid / senior / unknown) |

## Diagram

```mermaid
erDiagram
    fact_job_posting ||--o{ bridge_job_skill : has
    fact_job_posting ||--o{ bridge_job_location : "listed in"
    dim_skill ||--o{ bridge_job_skill : ""
    dim_location ||--o{ bridge_job_location : ""
    dim_date ||--o{ fact_job_posting : "posted on"
    dim_company ||--o{ fact_job_posting : ""
    dim_role ||--o{ fact_job_posting : ""
    dim_experience ||--o{ fact_job_posting : ""
    dim_source ||--o{ fact_job_posting : ""

    fact_job_posting {
        int job_key PK
        int date_key FK
        int company_key FK
        int role_key FK
        int experience_key FK
        int source_key FK
        text posting_hash UK "natural key"
        text title
        text work_mode
        numeric min_exp_years
        numeric max_exp_years
        numeric salary_min
        numeric salary_max
        bool salary_is_predicted
        bool date_is_approximate
        int skill_count
        int location_count
    }
    dim_date {
        int date_key PK "YYYYMMDD"
        date full_date
        int day
        int iso_week
        int month
        text month_name
        int quarter
        text year_quarter
        int year
    }
    dim_location {
        int location_key PK
        text city
        text state
        text region
    }
    dim_company {
        int company_key PK
        text company_name
        text name_normalised UK
        bool is_staffing_agency
    }
    dim_role {
        int role_key PK
        text role_name UK
        text role_family
    }
    dim_experience {
        int experience_key PK
        text bucket UK
        int min_years_from
        int min_years_to
        int sort_order
    }
    dim_source {
        int source_key PK
        text source_name UK
        text source_type
        text licence
    }
    dim_skill {
        int skill_key PK
        text skill_name UK
        text skill_category
        bool is_emerging
    }
    bridge_job_skill {
        int job_key PK
        int skill_key PK
    }
    bridge_job_location {
        int job_key PK
        int location_key PK
    }
```

## DDL (applied: warehouse/sql/001_star_schema.sql, migration 0004)

```sql
CREATE TABLE warehouse.dim_date (
    date_key      integer PRIMARY KEY,           -- YYYYMMDD
    full_date     date    NOT NULL UNIQUE,
    day           smallint NOT NULL,
    day_of_week   smallint NOT NULL,             -- ISO 1 = Monday
    iso_week      smallint NOT NULL,
    month         smallint NOT NULL,
    month_name    text    NOT NULL,
    quarter       smallint NOT NULL,
    year_quarter  text    NOT NULL,              -- '2026-Q2'
    year          smallint NOT NULL
);

CREATE TABLE warehouse.dim_location (
    location_key  serial PRIMARY KEY,
    city          text NOT NULL,                 -- 'Unspecified' for no city
    state         text NOT NULL,
    region        text NOT NULL,                 -- North / South / West / East / Central / Unspecified
    UNIQUE (city, state)
);

CREATE TABLE warehouse.dim_company (
    company_key     serial PRIMARY KEY,
    company_name    text NOT NULL,               -- display name of the resolved entity
    name_normalised text NOT NULL UNIQUE,        -- lower, no suffix (pvt ltd, inc, ...)
    is_staffing_agency boolean NOT NULL DEFAULT false  -- recruiter posting for clients
);

CREATE TABLE warehouse.dim_role (
    role_key     serial PRIMARY KEY,
    role_name    text NOT NULL UNIQUE,
    role_family  text NOT NULL                   -- e.g. AI/ML, Data, Engineering, Other
);

CREATE TABLE warehouse.dim_experience (
    experience_key  serial PRIMARY KEY,
    bucket          text NOT NULL UNIQUE,        -- fresher / mid / senior / unknown
    min_years_from  smallint,                    -- NULL for unknown
    min_years_to    smallint,                    -- NULL = open ended
    sort_order      smallint NOT NULL
);

CREATE TABLE warehouse.dim_source (
    source_key   serial PRIMARY KEY,
    source_name  text NOT NULL UNIQUE,           -- naukri_seed / adzuna
    source_type  text NOT NULL,                  -- csv snapshot / api
    licence      text
);

CREATE TABLE warehouse.dim_skill (
    skill_key      serial PRIMARY KEY,
    skill_name     text NOT NULL UNIQUE,         -- canonical (machine learning, not ml)
    skill_category text NOT NULL,                -- language / framework / cloud / genai / concept / tool / other
    is_emerging    boolean NOT NULL DEFAULT false
);

CREATE TABLE warehouse.fact_job_posting (
    job_key             serial PRIMARY KEY,
    posting_hash        text NOT NULL UNIQUE,    -- md5(source | title | company | description): re-runnable load
    date_key            integer NOT NULL REFERENCES warehouse.dim_date,
    company_key         integer NOT NULL REFERENCES warehouse.dim_company,
    role_key            integer NOT NULL REFERENCES warehouse.dim_role,
    experience_key      integer NOT NULL REFERENCES warehouse.dim_experience,
    source_key          integer NOT NULL REFERENCES warehouse.dim_source,
    title               text NOT NULL,
    work_mode           text NOT NULL,           -- hybrid / remote / unspecified
    min_exp_years       numeric(4,1),
    max_exp_years       numeric(4,1),
    salary_min          numeric(12,2),           -- INR per year, advertised salaries only
    salary_max          numeric(12,2),
    salary_is_predicted boolean,                 -- Adzuna estimate: salary columns left NULL
    date_is_approximate boolean NOT NULL,        -- true for seed: use quarter level only
    skill_count         smallint NOT NULL DEFAULT 0,
    location_count      smallint NOT NULL DEFAULT 1
);

CREATE TABLE warehouse.bridge_job_skill (
    job_key    integer REFERENCES warehouse.fact_job_posting ON DELETE CASCADE,
    skill_key  integer REFERENCES warehouse.dim_skill,
    PRIMARY KEY (job_key, skill_key)
);

CREATE TABLE warehouse.bridge_job_location (
    job_key       integer REFERENCES warehouse.fact_job_posting ON DELETE CASCADE,
    location_key  integer REFERENCES warehouse.dim_location,
    PRIMARY KEY (job_key, location_key)
);

-- indexes on fact foreign keys and bridge second columns for cube queries
```
