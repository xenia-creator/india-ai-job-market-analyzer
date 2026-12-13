-- 001_star_schema.sql
-- Syllabus: data warehouse, star schema, concept hierarchies (roll-up / drill-down paths).
-- Grain of the fact table: one cleaned job posting (after dedup) from one source.
-- Skills and cities are many-to-many, kept in bridge tables; cubes count postings
-- with COUNT(DISTINCT job_key) so a job in several cities is counted once.

-- Time: day -> week -> month -> quarter -> year
CREATE TABLE warehouse.dim_date (
    date_key      integer  PRIMARY KEY,          -- YYYYMMDD
    full_date     date     NOT NULL UNIQUE,
    day           smallint NOT NULL,
    day_of_week   smallint NOT NULL,             -- ISO, 1 = Monday
    iso_week      smallint NOT NULL,
    month         smallint NOT NULL,
    month_name    text     NOT NULL,
    quarter       smallint NOT NULL,
    year_quarter  text     NOT NULL,             -- '2026-Q2'
    year          smallint NOT NULL
);

-- Location: city -> state -> region -> All India ('Unspecified' row for no city)
CREATE TABLE warehouse.dim_location (
    location_key  serial PRIMARY KEY,
    city          text NOT NULL,
    state         text NOT NULL,
    region        text NOT NULL,
    UNIQUE (city, state)
);

-- Company: one row per resolved entity (rapidfuzz entity resolution)
CREATE TABLE warehouse.dim_company (
    company_key     serial PRIMARY KEY,
    company_name    text NOT NULL,
    name_normalised text NOT NULL UNIQUE,
    is_staffing_agency boolean NOT NULL DEFAULT false  -- recruiter posting for clients
);

-- Role: role -> role_family
CREATE TABLE warehouse.dim_role (
    role_key     serial PRIMARY KEY,
    role_name    text NOT NULL UNIQUE,
    role_family  text NOT NULL
);

-- Experience: min years -> bucket (fresher / mid / senior / unknown)
CREATE TABLE warehouse.dim_experience (
    experience_key  serial   PRIMARY KEY,
    bucket          text     NOT NULL UNIQUE,
    min_years_from  smallint,                    -- NULL for unknown
    min_years_to    smallint,                    -- NULL = open ended
    sort_order      smallint NOT NULL
);

CREATE TABLE warehouse.dim_source (
    source_key   serial PRIMARY KEY,
    source_name  text NOT NULL UNIQUE,
    source_type  text NOT NULL,
    licence      text
);

-- Skill: skill -> skill_category
CREATE TABLE warehouse.dim_skill (
    skill_key      serial  PRIMARY KEY,
    skill_name     text    NOT NULL UNIQUE,
    skill_category text    NOT NULL,
    is_emerging    boolean NOT NULL DEFAULT false
);

CREATE TABLE warehouse.fact_job_posting (
    job_key             serial   PRIMARY KEY,
    posting_hash        text     NOT NULL UNIQUE, -- md5(source|title|company|description)
    date_key            integer  NOT NULL REFERENCES warehouse.dim_date,
    company_key         integer  NOT NULL REFERENCES warehouse.dim_company,
    role_key            integer  NOT NULL REFERENCES warehouse.dim_role,
    experience_key      integer  NOT NULL REFERENCES warehouse.dim_experience,
    source_key          integer  NOT NULL REFERENCES warehouse.dim_source,
    title               text     NOT NULL,
    work_mode           text     NOT NULL,       -- hybrid / remote / unspecified
    min_exp_years       numeric(4,1),
    max_exp_years       numeric(4,1),
    salary_min          numeric(12,2),           -- INR per year, advertised salaries only
    salary_max          numeric(12,2),
    salary_is_predicted boolean,                 -- Adzuna estimate: salary columns left NULL
    date_is_approximate boolean  NOT NULL,       -- true for seed: quarter level only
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

-- Indexes for cube queries (joins on fact foreign keys and bridge lookups by dimension)
CREATE INDEX ix_fact_date       ON warehouse.fact_job_posting (date_key);
CREATE INDEX ix_fact_company    ON warehouse.fact_job_posting (company_key);
CREATE INDEX ix_fact_role       ON warehouse.fact_job_posting (role_key);
CREATE INDEX ix_fact_experience ON warehouse.fact_job_posting (experience_key);
CREATE INDEX ix_fact_source     ON warehouse.fact_job_posting (source_key);
CREATE INDEX ix_bridge_skill    ON warehouse.bridge_job_skill (skill_key);
CREATE INDEX ix_bridge_location ON warehouse.bridge_job_location (location_key);
