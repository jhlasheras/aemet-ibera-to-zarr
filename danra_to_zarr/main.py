import datetime
import shutil
from pathlib import Path

try:
    from collections.abc import Mapping
except ImportError:
    from collections import Mapping

import warnings

import numpy as np
import fsspec
import rechunker
import xarray as xr
from loguru import logger
from zarr.convenience import consolidate_metadata

from .timeutils import create_date_slice
from .iberautils import ibera_load, _looking_for_soil_gribs, get_vars_from_steptype


def _is_listlike(v):
    return isinstance(v, list) or isinstance(v, tuple)


def _ordered_set(x):
    return sorted(set(x), key=x.index)


def create_zarr_dataset(
    fp_temp,
    fp_out,
    analysis_time,
    rechunk_to,
    level_type,
    variables,
    levels=None,
    level_name_mapping=None,
    max_memory="128MB",
):
    """
    Produce a zarr store with the given variables and levels, rechunked to the given chunk sizes.

    Parameters
    ----------
    analysis_time : datetime.datetime or slice(datetime.datetime, datetime.datetime)
        The analysis time or interval of analysis times to create a dataset for.
        NB: when a slice is provided the end time will not be included which ensures
        we can concatenate subsets over time without having duplicate time values
    fp_out : str
        File path to the output zarr store
    rechunk_to : dict
        Dictionary specifying the chunk sizes to rechunk to. Keys are dimension names, values are chunk sizes.
        e.g. {'time': 4, 'x': 512, 'y': 512}
    level_type : str
        Level type to load, e.g. 'isobaricInhPa' or 'heightAboveGround'
    variables : dict or str
        Dictionary of variables to load, e.g. {'t': [850, 500]} or ['t', 'w']
        if a dict, levels must be None
    levels : list or None
        List of levels to load, e.g. [850, 500]
        if a list, variables must be a list of variable names
    level_name_mapping : str or None
        String to use to format the variable with a given level type
        e.g. "{var_name}{level}hPa", "{var_name}{level}m" where var_name is the
        variable name and level is the level value
    """
    # remove fp_out directory if it exists
    if Path(fp_out).is_dir():
        shutil.rmtree(fp_out)

    def _get_levels_and_variables():
        # need to match `dict` and `luigi.freezing.FrozenOrderedDict` which both subclass Mapping
        if isinstance(variables, Mapping):
            # e.g. {'t': [850, 500], 'w': [850, 500, 100]}
            if levels is not None:
                raise ValueError("if variables is a dict, levels must be None")
            levels_per_variable = variables

            # first, check if all variables are to be extracted on the same levels, in which case we can load them all at once
            levels_first_variable = _ordered_set(
                next(iter(levels_per_variable.values()))
            )
            if all(
                levels_first_variable == _ordered_set(var_levels)
                for var_levels in levels_per_variable.values()
            ):
                yield list(levels_first_variable), list(variables.keys())
                return

            # otherwise group the variables so that we can load all given on the same level at once
            # e.g. {'t': [850, 500], 'w': [850, 500, 100]} -> {850: ['t', 'w'], 500: ['t', 'w'], 100: ['w']}

            # first, get a list of all the levels
            all_levels = []
            for var_name, var_levels in levels_per_variable.items():
                all_levels.extend(var_levels)
            all_levels = list(_ordered_set(all_levels))

            # now, for each level, get the variables that are defined for that level
            for level in all_levels:
                var_names = []
                for var_name, var_levels in levels_per_variable.items():
                    if level in var_levels:
                        var_names.append(var_name)
                yield level, var_names

        elif _is_listlike(variables) and _is_listlike(levels):
            for level in levels:
                yield level, sorted(variables)
        else:
            raise NotImplementedError(variables, levels)

    datasets = []
    analysis_time_extraction = analysis_time

    for level, var_names in _get_levels_and_variables():
        logger.info(f"loading {var_names} on {level_type} level {level}")

        if level_type == "CONSTANTS":
            # this is a hack, but I've used the "level-type" called "CONSTANTS"
            # here to indicate that I want to load a constant field
            level_type = None
            data_kind = "CONSTANTS"
            time_range_indicator = None
            # when reading constants dmidc doesn't allow for a list of levels currently
            if len(level) == 1:
                level = level[0]
        else:
            data_kind = "ANALYSIS"

        try:
            ds = ibera_load(
                analysis_time=analysis_time,
                short_name=var_names,
                level_type=level_type,
                level=level
            )
        except Exception as ex:
            logger.error(ex)
            raise

        if data_kind == "CONSTANTS":
            # no mapping from levels to separate variables for the constant fields
            # But we don't want to use `z` shortname since that often refers to
            # just altitude, `orography` is clearer
            if "z" in ds.data_vars:
                ds = ds.rename(dict(z="orography"))
        elif level_name_mapping is None:
            # this means we are not mapping level (coordinate) values to
            # individual variables
            if "level" not in ds.coords:
                raise NotADirectoryError(ds.coords)
            # doing selection here ensures we get the same order as the levels
            # were provided in with `level`
            if isinstance(level, list):
                ds = ds.sel(level=level)
        else:
            if _is_listlike(level) and len(level) != 1:
                # for now I've only implemented turning a single level into a
                # variable
                raise NotImplementedError(level_name_mapping)
            if "level" in ds.coords:
                ds = ds.drop_vars("level")
            for var_name in var_names:
                da_var = ds[var_name]
                ds = ds.drop(var_name)
                da_var.attrs["level"] = level
                new_var_name = level_name_mapping.format(var_name=var_name, level=level)
                ds[new_var_name] = da_var

        datasets.append(ds)

    if data_kind == "CONSTANTS":
        ds = datasets[0]
    elif level_name_mapping is None:
        ds = xr.concat(datasets, dim="level")
    else:
        ds = xr.merge(datasets, compat='no_conflicts')

    if level_name_mapping is None:
        # TODO: this should really be done in dmidc.harmonie.load
        if level_type == "isobaricInhPa":
            ds.coords["level"].attrs["units"] = "hPa"
            ds = ds.rename(dict(level="pressure"))
        elif level_type in ["heightAboveGround", "heightAboveSea"]:
            if _looking_for_soil_gribs(ds.coords["level"].values.tolist()):
                ds.coords["level"].attrs["units"] = "None"
                ds = ds.rename(dict(level="soillev"))
            else:
                ds.coords["level"].attrs["units"] = "m"
                ds = ds.rename(dict(level="altitude"))
        elif level_type in ["entireAtmosphere", "nominalTop", "surface"]:
            pass
        elif data_kind == "CONSTANTS" and level_type is None:
            pass
        else:
            raise NotImplementedError(level_type)

    if data_kind != "CONSTANTS":
        # check that all time-steps have the same length, it appears that some
        # output files are sometimes incomplete... we need to check that the source
        # files have been fixed
        da_dt = ds.time.diff(dim="time")
        if not da_dt.min() == da_dt.max():
            raise Exception(
                "Not all time increments are the same in the produced zarr dataset."
                " Maybe some of the loaded GRIB files were incomplete?"
            )
    
    if not get_vars_from_steptype(ds, ["accum", "max", "min"]):
        near_end = analysis_time.stop - np.timedelta64(30, "m")
        ds = ds.sel(time=slice(analysis_time.start, near_end))
    else:
        near_start = analysis_time.start + np.timedelta64(30, "m")
        ds = ds.sel(time=slice(near_start, analysis_time.stop))

    mapper = rechunk_and_write(
        ds=ds.astype('float32'), fp_out=fp_out, fp_temp=fp_temp, rechunk_to=rechunk_to, max_mem=max_memory
    )

    ds_zarr = xr.open_zarr(mapper)
    logger.info(ds_zarr)

    logger.info(f"{fp_out} done!", flush=True)


def rechunk_and_write(ds, fp_temp, fp_out, rechunk_to, max_mem):
    fs = fsspec.filesystem("file")
    mapper = fs.get_mapper(fp_out)

    for d in ds.dims:
        dim_len = len(ds[d])
        if d in rechunk_to and rechunk_to[d] > dim_len:
            warnings.warn(
                f"Requested chunksize for dim `{d}` is larger than then dimension"
                f" size ({rechunk_to[d]} > {dim_len}). Reducing to dimension size."
            )
            rechunk_to[d] = dim_len

    target_chunks = {}
    for d in ds.dims:
        target_chunks[d] = [rechunk_to.get(d, ds[d].size)]
    for c in ds.coords:
        # target_chunks[c] = {d: target_chunks[d] for d in ds[c].dims}
        target_chunks[c] = {d: rechunk_to.get(d, ds[d].size) for d in ds[c].dims}
    for v in ds.data_vars:
        # target_chunks[v] = {d: target_chunks[d] for d in ds[v].dims}
        target_chunks[v] = {d: rechunk_to.get(d, ds[d].size) for d in ds[v].dims}

    target_store = mapper

    r = rechunker.rechunk(
        ds,
        target_chunks=target_chunks,
        max_mem=max_mem,
        target_store=target_store,
        temp_store=fp_temp,
    )
    r.execute()

    # we have to explicitly consolidate the metadata, since rechunker doesn't do it for us
    # https://github.com/pangeo-data/rechunker/issues/114#issuecomment-1122671510
    # we do it here to save time at load-time (unconsolidated data requires the backend to list all the chunks)

    consolidate_metadata(mapper)

    return mapper


if __name__ == "__main__":
    level_type = "isobaricInhPa"
    fp_root = Path("/lustre/utmp/pn70/ibera/temp")
    fp_tempfiles = fp_root / "tempfiles"
    kwargs = dict(variables=["t", "u", "v", "r"], levels=[1000, 900])
    rechunk_to = dict(time=4, x=512, y=512)
    analysis_time = create_date_slice(
        slice("2011-08-02T00:00", "2011-08-03T00:00")
    )

    def _time_to_str(t):
        return t.isoformat().replace(":", "").replace("-", "")

    if analysis_time.step is not None:
        raise NotImplementedError("analysis_time.step must be None")

    name_parts = [
        "ibera",
        level_type,
        f"{_time_to_str(analysis_time.start)}-{_time_to_str(analysis_time.stop)}",
    ]

    fn = f"{'_'.join(name_parts)}.zarr"

    fp_out = fp_root / "data" / fn

    create_zarr_dataset(
        fp_temp=fp_tempfiles,
        fp_out=fp_out,
        analysis_time=analysis_time,
        rechunk_to=rechunk_to,
        level_type=level_type,
        **kwargs,
    )

