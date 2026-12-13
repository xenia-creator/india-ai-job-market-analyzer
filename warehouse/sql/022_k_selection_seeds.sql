-- k selection over several k-means seeds (cluster evaluation).
-- silhouette and ari_vs_role hold the MEAN over n_seeds random_state values; the *_std
-- columns hold the standard deviation, shown as error bars on the "Choosing k" chart.
ALTER TABLE warehouse.mining_k_selection
    ADD COLUMN IF NOT EXISTS silhouette_std numeric(6, 4) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS ari_std        numeric(6, 4) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS n_seeds        smallint      NOT NULL DEFAULT 1;
