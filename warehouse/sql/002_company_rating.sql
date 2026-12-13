-- Company rating from AmbitionBox (carried in the Naukri HF dataset, ambitionBoxData).
-- Descriptive attributes of dim_company; NULL when no source gives a rating.
ALTER TABLE warehouse.dim_company
    ADD COLUMN IF NOT EXISTS rating       numeric(2,1),   -- AmbitionBox AggregateRating, 0-5
    ADD COLUMN IF NOT EXISTS review_count integer;        -- AmbitionBox ReviewsCount
