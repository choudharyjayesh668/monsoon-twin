import numpy as np
from monsoon_r1 import stats

import train


def test_climatology_equals_the_graders_recipe():
    X, days, _ = train.load()
    keep = slice(0, 3 * 365 + 366)                         # 2005-2008, including 29 Feb 2008; keeps the kit's slow loop quick
    yyyymmdd = np.array([d.year * 10000 + d.month * 100 + d.day for d in days[keep]])
    ours = train.climatology(X[keep], days[keep])
    np.testing.assert_allclose(ours, stats.climatology(X[keep], yyyymmdd), rtol=0, atol=1e-3)


def test_load_gives_the_contract_grid_in_physical_units():
    X, days, static = train.load()
    assert X.shape == (len(days), 6, 32, 36) and static.shape == (2, 32, 36)
    assert 250 < X[:, 0].mean() < 310 and X[:, 1].min() >= 0       # t2m in K, rain never negative
    assert (days[1] - days[0]).days == 1
