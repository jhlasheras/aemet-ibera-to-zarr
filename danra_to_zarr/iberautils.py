import os
import gribscan
import xarray as xr
import numpy as np

from .timeutils import split_date_slice_3h


PATH_REFS_ROOT = os.environ.get("TEMP") + "/nwp-forecast-zarr-creator/refs/"
PATH_REFS_FORMAT = PATH_REFS_ROOT + "{grib_ed}/{date_iso_str}Z.jsons/{level_type}.json"
PATH_REFS_FCH0_FORMAT = PATH_REFS_ROOT + "{grib_ed}/fcH00/{date_iso_str}Z.jsons/{level_type}.json"
SOIL_LEVELS = [810, 811, 830, 831, 840, 841]
FC_VARS = ['bt_ir_cl', 'bt_wv_cl', 'cape', 'cb', 'ct', 'prtp', 'pscw', 'rayd', 'td', 'vis']
X_COORDINATE_START = -1605001.954151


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


def _looking_for_fc_vars(short_name: str | list):
    """
    Hay algunas variables que no estan contenidas en los analisis por lo que
    hay que buscarlas en los forecast para poder rellenan los NaN resultantes
    en los inicios de ciclo. Esta función devuelve True si alguna de las
    variables a extraer esta contenida en la lista FC_VARS
    """
    if isinstance(short_name, str):
        bool_value = short_name in FC_VARS
    elif isinstance(short_name, list):
        if any(var_name in FC_VARS for var_name in short_name):
            bool_value = True
        else:
            bool_value = False
    else:
        raise TypeError(
            f"short_name must be int or list --> type(short_name): {type(short_name)}"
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


def remove_some_attrs(ds: xr.Dataset, attrs_rm=["cfName", "cfVarName", "dataType"]):
    for var in ds.data_vars:
        for attr in attrs_rm:
            ds[var].attrs.pop(attr, None)
    return ds


def get_vars_from_steptype(ds: xr.Dataset, steptype: str | list):
    if isinstance(steptype, str):
        return [v for v in ds.data_vars if ds[v].attrs.get("stepType") == steptype]
    elif isinstance(steptype, list):
        return [v for v in ds.data_vars if ds[v].attrs.get("stepType") in steptype]
    else:
        raise TypeError(f"Wrong dtype for steptype argument: {type(steptype)}")


def replace_all_coords(ds_orig, ds_dest):
    ds_dest = ds_dest.assign_coords(
        x=ds_orig.x,
        y=ds_orig.y,
        lat=ds_orig.lat,
        lon=ds_orig.lon,
    )
    return ds_dest


def fix_coordinates(ds1, ds2):
    # hack implementado porque he encontrado un ciclo (1989100912) que se
    # carga como dataset con unas coordenadas ligeramente distintas y sólo
    # para un tipo de nivel (heightAboveGround)
    checks = np.isclose(
        [ds1.x.values[0], ds2.x.values[0]],
        [X_COORDINATE_START]*2,
        atol=1e-5,
        rtol=0
    ).tolist()
    # segundo hack para los datos de suelo
    if "soillev" in ds1.coords:
        is_soil_level = True
    else:
        try:
            is_soil_level = _looking_for_soil_gribs(ds1.level.values.tolist())
        except AttributeError:
            is_soil_level = False

    if checks == [True, False]:
        ds2 = replace_all_coords(ds_orig=ds1, ds_dest=ds2)
    elif checks == [False, True]:
        ds1 = replace_all_coords(ds_orig=ds2, ds_dest=ds1)
    elif checks == [True, True] or is_soil_level:
        return ds1, ds2
    else:
        print(ds1)
        print(ds1.x)
        print(ds1.time)
        print(ds2)
        print(ds2.x)
        print(ds2.time)
        raise ValueError(
            "Ningún dataset tiene las coordenadas esperadas."
        )
    return ds1, ds2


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
    instant_vars = get_vars_from_steptype(ds_left, "instant")
    accum_vars = get_vars_from_steptype(ds_left, ["accum", "max", "min"])

    if instant_vars:
        ds_left_instant = ds_left[instant_vars].sel(time=times_left[:-1])
        ds_right_instant = ds_right[instant_vars]
        try:
            ds_left_instant_fix, ds_right_instant_fix = fix_coordinates(
                ds_left_instant, ds_right_instant
            )
            ds_instant = xr.concat([ds_left_instant_fix, ds_right_instant_fix], dim="time", join='exact')
        except Exception as e:
            raise e

    if accum_vars:
        # TODO: compute 1h accumulated values?
        ds_left_accum = ds_left[accum_vars]
        ds_right_accum = ds_right[accum_vars].sel(time=times_right[1:])
        try:
            ds_left_accum_fix, ds_right_accum_fix = fix_coordinates(
                ds_left_accum, ds_right_accum
            )
            ds_accum = xr.concat([ds_left_accum_fix, ds_right_accum_fix], dim="time", join='exact')
        except Exception as e:
            raise e

    if ds_instant is not None and ds_accum is not None:
        ds_comb = xr.merge([ds_instant, ds_accum], compat="equals")
    elif ds_instant is None:
        ds_comb = ds_accum
    else:
        ds_comb = ds_instant
    return ds_comb


def deaccumulate_in_time(ds: xr.Dataset, var_name: str, time_dim: str="time") -> xr.Dataset:
    """
    Deaccumulated the values of one accum variable on time axis. Keep the same shape and replaces the variable in the original dataset
    """
    da = ds[var_name]
    da_filled = da.fillna(0)
    deacc = da - da_filled.shift({time_dim: 1})
    deacc = deacc.clip(min=0, keep_attrs=True)
    ds[var_name] = deacc
    return ds


def ibera_load_cycle(
    analysis_time: slice, short_name: str | list, level_type: str, level: int | list
):
    if level_type == "heightAboveGround" and _looking_for_soil_gribs(level) or level_type == "meanSea":
        grib_ed = "grib"
        # To avoid: KeyError: "no index found for coordinate 'level'"
        if isinstance(level, int):
            level = [level]
        fp_in_ref = None
    elif (
            level_type == "nominalTop" or 
            (
                level_type == "heightAboveGround" and 
                (
                    np.datetime64(analysis_time.start) >= np.datetime64("2017-07-14T00", "ns") and 
                    np.datetime64(analysis_time.start) <= np.datetime64("2017-07-19T00", "ns")
                )
            )
        ):
        grib_ed = "grib2"
        fp_in_ref = PATH_REFS_FORMAT.format(
            grib_ed=grib_ed,
            date_iso_str=_time_to_str_2(analysis_time.start),
            level_type="heightAboveSea"
        )
    else:
        grib_ed = "grib2"
        fp_in_ref = None
    date_ini = analysis_time.start
    fp_in = PATH_REFS_FORMAT.format(
        grib_ed=grib_ed,
        date_iso_str=_time_to_str_2(date_ini),
        level_type=level_type
    )
    ds = xr.open_zarr(f"reference::{fp_in}")
    ds = ensure_standard_lons(ds)
    ds = remove_some_attrs(ds)
    # El grid reconstruido de nominalTop con gribscan se encuentra ligeramente
    # desplazado del resto: -1604999.170079 vs -1605001.954151 en la coord x.
    # Creo que ha sido por el cambio de las tablas de definición. Se implementa
    # este hack para sustituir el grid por el de, por ejemplo, heightAboveSea.
    # Si no, single_levels_inst.zarr no puede crearse (resultan chunks
    # incompatibles)
    if fp_in_ref:
        ds_ref = xr.open_zarr(f"reference::{fp_in_ref}")
        ds_ref = ensure_standard_lons(ds_ref)
        ds_ref = remove_some_attrs(ds_ref)
        ds = replace_all_coords(ds_ref, ds)
    # The nominalTop level type only contains variables with stepType='accum',
    # so they do not appear in the analyses. This causes the cycle
    # concatenation to fail. I fill the analysis timestep with NaN.
    date_start_as_dt64 = np.datetime64(analysis_time.start, "ns")
    if date_start_as_dt64 not in ds.time.values:
        ds = ds.reindex(
            time=sorted(set(ds.time.values) | {date_start_as_dt64})
        )
    # Optamos por reemplazar los NaNs de las variables que no estan en los
    # analisis por los valores que tienen en los fc*H+000grib2
    if _looking_for_fc_vars(short_name):
        fp_in_fc = PATH_REFS_FCH0_FORMAT.format(
            grib_ed=grib_ed,
            date_iso_str=_time_to_str_2(date_ini),
            level_type=level_type
        )
        ds_fc = xr.open_zarr(f"reference::{fp_in_fc}")
        for var_name in FC_VARS:
            try:
                ds[var_name].loc[dict(time=date_ini)] = ds_fc[var_name].values
            except KeyError:
                continue
    if "level" in ds.dims:
        subset = ds.sel(
            time=analysis_time,
            level=level
        )[short_name]
    else:
        subset = ds.sel(time=analysis_time)[short_name]
    # compute deaccumulated values if exists
    accum_vars = get_vars_from_steptype(subset, "accum")
    if accum_vars:
        for var_name in accum_vars:
            subset = deaccumulate_in_time(subset, var_name)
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

