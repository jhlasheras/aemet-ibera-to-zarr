import os
import gribscan
import xarray as xr
import numpy as np

from .timeutils import split_date_slice_3h


PATH_REFS_ROOT = os.environ.get("TEMP") + "/nwp-forecast-zarr-creator/refs/"
PATH_REFS_FORMAT = PATH_REFS_ROOT + "{grib_ed}/{date_iso_str}Z.jsons/{level_type}.json"
SOIL_LEVELS = [810, 811, 830, 831, 840, 841]


def _time_to_str_2(t):
    return t.isoformat().replace(":", "")


def _looking_for_soil_gribs(level: int | list):
    """
    Actualmente los gribs de suelo (grib1) están separados en otro directorio
    de refs/. Esta función devuelve True si todos los level proporcionados
    están contenidos en SOIL_LEVELS
    """
    if isinstance(level, int):
        bool_value = level in SOIL_LEVELS
    elif isinstance(level, list):
        if all(lev in SOIL_LEVELS for lev in level):
            bool_value = True
        else:
            bool_value = False
    else:
        raise TypeError(
            f"level must be int or list --> type(level): {type(level)}"
        )
    return bool_value


def ensure_standard_lons(ds: xr.Dataset, lon_coord: str = "lon"):
    """
    Cuando cargo el dataset a partir de los refs generados con gribscan he visto
    que las longitudes > 180. Debemos pasarlas a estándar.
    """
    if lon_coord not in ds.coords:
        raise ValueError(f"The dataset does not have coord '{lon_coord}'")
    lon = ds[lon_coord]
    if lon.max() > 180:
        lon_standar = ((lon + 180) % 360) - 180
        ds = ds.assign_coords({lon_coord: lon_standar})
    return ds


def merge_cycles_ibera(ds_left, ds_right):
    """
    This function is necessary to deal with non-instantaneous variables. Since
    we are concatenating cycles, the FG timestep coincides with the cycle
    analysis. That is why we must filter the accumulated variables at the
    moment of analysis so that they are not duplicated. We proceed in the
    opposite manner with the instantaneous variables, removing the
    instantaneous variables corresponding to H+003 from the previous cycle's
    dataset.
    """
    ds_instant, ds_accum = None, None
    times_left = ds_left["time"]
    times_right = ds_right["time"]
    instant_vars = [v for v in ds_left.data_vars if ds_left[v].attrs.get("stepType") == "instant"]
    accum_vars = [v for v in ds_left.data_vars if ds_left[v].attrs.get("stepType") in ("accum", "max", "min")]

    if instant_vars:
        ds_left_instant = ds_left[instant_vars].sel(time=times_left[:-1])
        ds_right_instant = ds_right[instant_vars]
        ds_instant = xr.concat([ds_left_instant, ds_right_instant], dim="time")

    if accum_vars:
        # TODO: compute 1h accumulated values?
        ds_left_accum = ds_left[accum_vars]
        ds_right_accum = ds_right[accum_vars].sel(time=times_right[1:])
        ds_accum = xr.concat([ds_left_accum, ds_right_accum], dim="time")

    if ds_instant is not None and ds_accum is not None:
        ds_comb = xr.merge([ds_instant, ds_accum], compat="equals")
    elif ds_instant is None:
        ds_comb = ds_accum
    else:
        ds_comb = ds_instant
    return ds_comb


def ibera_load_cycle(
    analysis_time: slice, short_name: str | list, level_type: str, level: int | list
):
    if level_type == "heightAboveGround" and _looking_for_soil_gribs(level):
        grib_ed = "grib"
        # To avoid: KeyError: "no index found for coordinate 'level'"
        if isinstance(level, int):
            level = [level]
    else:
        grib_ed = "grib2"
    date_ini = analysis_time.start
    fp_in = PATH_REFS_FORMAT.format(
        grib_ed=grib_ed,
        date_iso_str=_time_to_str_2(date_ini),
        level_type=level_type
    )
    ds = xr.open_zarr(f"reference::{fp_in}")
    ds = ensure_standard_lons(ds)
    # The nominalTop level type only contains variables with stepType='accum',
    # so they do not appear in the analyses. This causes the cycle
    # concatenation to fail. I fill the analysis timestep with NaN.
    date_start_as_dt64 = np.datetime64(analysis_time.start, "ns")
    if date_start_as_dt64 not in ds.time.values:
        ds = ds.reindex(
            time=sorted(set(ds.time.values) | {date_start_as_dt64})
        )
    if "level" in ds.dims:
        subset = ds.sel(
            time=analysis_time,
            level=level
        )[short_name]
    else:
        subset = ds.sel(time=analysis_time)[short_name]
    return subset


def ibera_load(
    analysis_time: slice, short_name: str | list, level_type: str, level: int | list
):
    """
    Replaces (I hope) dmidc.harmonie.load
    """
    cycles = split_date_slice_3h(analysis_time)
    ds_left = None
    for cycle_iter in cycles:
        ds_right = ibera_load_cycle(
            analysis_time=cycle_iter,
            short_name=short_name,
            level_type=level_type,
            level=level
        )
        if ds_left is not None:
            ds_comb = merge_cycles_ibera(ds_left, ds_right)
            ds_left = ds_comb
        else:
            ds_left = ds_right
    return ds_comb

