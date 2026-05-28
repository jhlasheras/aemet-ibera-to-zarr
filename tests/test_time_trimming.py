import datetime

import numpy as np
import pytest
import xarray as xr

from danra_to_zarr.iberautils import trim_time_interval_boundary


def _dataset(step_type):
    times = np.array(
        [np.datetime64(f"2020-01-01T{hour:02d}:00") for hour in range(4)],
        dtype="datetime64[ns]",
    )
    ds = xr.Dataset(
        data_vars={
            "var": xr.DataArray(
                np.arange(4),
                dims=("time",),
                coords={"time": times},
                attrs={"stepType": step_type},
            )
        }
    )
    return ds


def test_trim_instant_variables_to_left_closed_interval():
    ds = _dataset("instant")
    trimmed = trim_time_interval_boundary(
        ds,
        slice(
            datetime.datetime(2020, 1, 1, 0),
            datetime.datetime(2020, 1, 1, 3),
        ),
    )

    assert trimmed.sizes["time"] == 3
    assert trimmed.time.values[-1] == np.datetime64("2020-01-01T02:00:00", "ns")


def test_trim_accumulated_variables_to_right_closed_interval():
    ds = _dataset("accum")
    trimmed = trim_time_interval_boundary(
        ds,
        slice(
            datetime.datetime(2020, 1, 1, 0),
            datetime.datetime(2020, 1, 1, 3),
        ),
    )

    assert trimmed.sizes["time"] == 3
    assert trimmed.time.values[0] == np.datetime64("2020-01-01T01:00:00", "ns")


def test_trim_mixed_step_types_requires_separate_datasets():
    ds = _dataset("instant")
    ds["accum"] = xr.DataArray(
        np.arange(4),
        dims=("time",),
        coords={"time": ds.time},
        attrs={"stepType": "accum"},
    )

    with pytest.raises(ValueError, match="Split these variables first"):
        trim_time_interval_boundary(
            ds,
            slice(
                datetime.datetime(2020, 1, 1, 0),
                datetime.datetime(2020, 1, 1, 3),
            ),
        )
