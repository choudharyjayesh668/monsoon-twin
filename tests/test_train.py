import datetime as dt

import numpy as np
import xarray as xr

import train


def test_best_cutoff_finds_the_threshold_that_separates_rain():
    # Truth is heavy exactly where the raw forecast reaches 7, so the cutoff 7 scores a perfect CSI.
    rng = np.random.default_rng(0)
    raw = rng.uniform(0, 9.5, (40, 32, 36)).astype("f4")
    truth = np.where(raw >= 7, 15.0, 1.0)
    zeros = np.zeros_like(truth)
    assert train.best_cutoff(raw, truth, zeros, zeros, grid=np.arange(4.0, 10.01, 0.25)) == 7.0


def test_best_cutoff_keeps_the_lift_off_when_it_only_adds_false_alarms():
    # Heavy rain falls only where the forecast is driest: lifting wet cells can only add false alarms.
    rng = np.random.default_rng(1)
    raw = rng.uniform(0, 9.5, (40, 32, 36)).astype("f4")
    truth = np.where(raw < 1, 15.0, 1.0)
    zeros = np.zeros_like(truth)
    assert train.best_cutoff(raw, truth, zeros, zeros, grid=np.arange(4.0, 10.01, 0.25)) == np.inf


def test_load_preserves_synthetic_physical_fields_and_calendar(tmp_path):
    days = np.array(["2024-02-28", "2024-02-29", "2024-03-01"], dtype="datetime64[ns]")
    values = np.broadcast_to(
        np.array([290.0, 12.0, -3.0, 4.0, 101000.0, 25.0])[None, :, None, None],
        (3, 6, 32, 36),
    ).copy()
    values[1, 1, 7, 8] = 17.5
    static = np.arange(2 * 32 * 36, dtype="f8").reshape(2, 32, 36)
    path = tmp_path / "synthetic.nc"
    xr.Dataset(
        {"data": (("time", "channel", "lat", "lon"), values),
         "static": (("static_channel", "lat", "lon"), static)},
        coords={"time": days},
    ).to_netcdf(path, engine="netcdf4")

    loaded, calendar, loaded_static = train.load(path)

    assert loaded.dtype == np.float32 and loaded_static.dtype == np.float32
    np.testing.assert_array_equal(loaded, values.astype("f4"))
    np.testing.assert_array_equal(loaded_static, static.astype("f4"))
    assert calendar.tolist() == [dt.date(2024, 2, 28), dt.date(2024, 2, 29), dt.date(2024, 3, 1)]


def test_climatology_averages_calendar_slots_and_smooths_across_new_year():
    days = [dt.date(2022, 12, 31), dt.date(2023, 1, 1),
            dt.date(2024, 1, 1), dt.date(2024, 2, 29)]
    fields = np.broadcast_to(np.array([3.0, 3.0, 9.0, 12.0])[:, None, None, None], (4, 6, 1, 1))

    clim = train.climatology(fields, days, smooth=3)

    assert train.slot(dt.date(2023, 2, 28)) == 58
    assert train.slot(dt.date(2024, 2, 29)) == 59
    assert train.slot(dt.date(2023, 3, 1)) == train.slot(dt.date(2024, 3, 1)) == 60
    assert clim.shape == (366, 6, 1, 1) and clim.dtype == np.float32
    np.testing.assert_array_equal(clim[[365, 0], :, 0, 0], np.full((2, 6), 3.0))
    np.testing.assert_array_equal(clim[1, :, 0, 0], np.full(6, 2.0))
    np.testing.assert_array_equal(clim[58:61, :, 0, 0], np.full((3, 6), 4.0))
    np.testing.assert_array_equal(clim[2:58], np.zeros((56, 6, 1, 1)))
