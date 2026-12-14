"""Tableau export helpers (no database needed)."""

import pandas as pd

from analysis import tableau_export as te

LOCATIONS = pd.DataFrame(
    {
        "posting_id": [1, 1, 2, 3, 4],
        "city": ["Pune", "Bengaluru", "Bengaluru", "Unspecified", "Pune"],
        "state": ["Maharashtra", "Karnataka", "Karnataka", "Unspecified", "Maharashtra"],
        "region": ["West", "South", "South", "Unspecified", "West"],
    }
)


def test_primary_city_is_biggest_market_and_skips_unspecified():
    first = te.primary_city(LOCATIONS).set_index("posting_id")["city"].to_dict()
    assert first == {1: "Bengaluru", 2: "Bengaluru", 3: "Unspecified", 4: "Pune"}


def test_location_weights_sum_to_one_per_posting():
    weights = te.locations_table(LOCATIONS).groupby("posting_id")["weight"].sum()
    assert (weights.round(3) == 1).all()
