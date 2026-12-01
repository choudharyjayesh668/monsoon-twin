import datetime as dt

from monsoon_r1 import contract, stats

import twin


def _days(year):
    d = dt.date(year, 1, 1)
    while d.year == year:
        yield d
        d += dt.timedelta(days=1)


def test_clim_slot_matches_the_kit_calendar_in_a_normal_year():
    for d in _days(2023):
        s, c = contract.doy_sincos(d.timetuple().tm_yday)
        assert twin.clim_slot(s, c) == stats._doy_index(d), d


def test_clim_slot_is_at_most_one_day_off_in_a_leap_year():
    for d in _days(2024):
        s, c = contract.doy_sincos(d.timetuple().tm_yday)
        gap = abs(twin.clim_slot(s, c) - stats._doy_index(d))
        assert min(gap, 366 - gap) <= 1, d


def test_clim_slot_counts_forecast_steps_forward_across_new_year():
    s, c = contract.doy_sincos(365)                        # 31 Dec of a normal year
    assert twin.clim_slot(s, c, 1) == stats._doy_index(dt.date(2024, 1, 1))
    assert twin.clim_slot(s, c, 8) == stats._doy_index(dt.date(2024, 1, 8))
