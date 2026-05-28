import os
from pathlib import Path

import isodate

from .. import __version__

# FP_ROOT = Path("/dmidata/projects/cloudphysics/danra/data")
FP_DIMIDATA_ROOT = Path(os.environ.get("TEMP")) / "ibera/temp"
# FP_ROOT is the location relative to which the final dataset is written
FP_ROOT = FP_DIMIDATA_ROOT / "data"
# FP_TEMP_ROOT_DEFAULT is the path relative to which temporary files
# (zarr-dataset and extracted GRIB files) are written. This should generally be
# on local fast storage. Where this path isn't large enough this temporary path
# can be overridden for different time aggregated dataset by setting
# FP_TEMP_ROOT for different aggregate ranges below
FP_TEMP_ROOT_DEFAULT = Path(os.environ.get("TEMP")) / "ibera/tempfiles"

VERSION = f"v{__version__.split('+')[0]}"

t_start = "1989-09-01T00:00"
t_end = "1990-08-27T00:00" # "2001-06-30T00:00" # 2012-06-30T00:00

# 10 days with 24 samples/day => 240 samples, which matches chunksize 240 in time
# once we have a full chunk in time we store this on dmidata (since this will
# reduce the number of small files)
t_chunk_size = 240
dt_timestep = isodate.parse_duration("PT1H")
dt_chunk = t_chunk_size * dt_timestep

TIME_PARTITIONS_LOCALLY = ["P1D"]

TIME_PARTITIONS_ON_DMIDATA = [
    isodate.duration_isoformat(dt) for dt in [dt_chunk, dt_chunk * 6, dt_chunk * 36]
]
"""
# test for collection of 10 days
TIME_PARTITIONS_ON_DMIDATA = [
    isodate.duration_isoformat(dt_chunk)
]
"""
INTERMEDIATE_TIME_PARTITIONING = TIME_PARTITIONS_LOCALLY + TIME_PARTITIONS_ON_DMIDATA

# root path for temporary data that shouldn't be stored in the default temp path
FP_TEMP_ROOT = {
    interval: FP_DIMIDATA_ROOT / "tempfiles" for interval in TIME_PARTITIONS_ON_DMIDATA
}
FP_TEMP_ROOT["complete"] = FP_DIMIDATA_ROOT / "tempfiles"

SHOULD_DELETE = TIME_PARTITIONS_LOCALLY + TIME_PARTITIONS_ON_DMIDATA[:-1]

DELETE_INTERMEDIATE_ZARR_FILES = {
    dt_str: dt_str in SHOULD_DELETE for dt_str in INTERMEDIATE_TIME_PARTITIONING
}
DELETE_INTERMEDIATE_ZARR_FILES["collection-with-attrs"] = True
DELETE_INTERMEDIATE_ZARR_FILES["complete"] = False
DELETE_INTERMEDIATE_ZARR_FILES["CONSTANTS"] = True


# The "data collection" may contain multiple named parts (each will be put in its own zarr archive)
# Each part may contain multiple "level types" (e.g. heightAboveGround, etc)
# and a name-mapping may also be defined

DATA_COLLECTION = dict(
    description=f"All variables for {t_start} to {t_end} on all levels",
    # x and y chunksize are created so that domain is split into 5x5=25 roughly
    # equal chunks that we time chunksize of 240 gives ~100MB chunks for each
    # level/single-level field
    rechunk_to=dict(time=t_chunk_size, x=240, y=216, pressure=1, altitude=1, soillev=1),
    timespan=slice(t_start, t_end),
    parts=dict(
        height_levels=dict(
            heightAboveGround=dict(
                variables={
                    v: [15, 30, 50, 75, 100, 150, 200, 250, 300]
                    for v in "ws wdir r t".split()
                }
            )
        ),
        pressure_levels=dict(
            isobaricInhPa=dict(
                variables={
                    v: [
                        1000,
                        950,
                        925,
                        900,
                        850,
                        800,
                        700,
                        600,
                        500,
                        400,
                        300,
                        250,
                        200,
                        150, # ML team
                        100,
                        50, # ML team
                    ]
                    for v in "z t u v omega q".split()
                }
            )
        ),
        single_levels_instant=dict(
            heightAboveGround_instant=dict(
                source_level_type="heightAboveGround",
                variables={
                    **{
                        v: [0]
                        for v in [
                            #"hcc",
                            #"lcc",
                            #"mcc",
                            "tcc",
                            # "icei", # not found in IBERA
                            "mld",
                            "pres",
                            "prtp",
                            #"psct",
                            "pscw",
                            #"pstb",
                            # "pstbc", # not found in IBERA
                            # "sf", # not found in IBERA
                            "vis",
                            #"xhail",
                            "cb",
                            "ct",
                        ]
                    },
                    **{
                        "t": [0, 2],
                        "td": [2],
                        "r": [2],
                        # "2sh": [2], # not found in the new files of IBERA
                        "u": [10],
                        "v": [10],
                        # "ws": [10], # not available in analysis files
                        # "wdir": [10], # not available in analysis files
                    },
                },
                level_name_mapping="{var_name}{level:d}m",
            ),
            entireAtmosphere=dict(
                variables=dict(wvint=[0], cape=[0], rayd=[0]),
                level_name_mapping="{var_name}_column",
            ),
            # the variables `nswrt` and `nlwrt` are not available with timeRangeIndicator==0
            # for all source tar-files, and so I am excluding them for now
            nominalTop=dict(
                variables={v: [0] for v in "bt_wv_cl bt_ir_cl".split()},
                level_name_mapping="{var_name}_toa"
            ),
            heightAboveSea=dict(
                variables=dict(pres=[0]), level_name_mapping="{var_name}_seasurface"
            ),
            meanSea=dict(
                variables=dict(t=[0]), level_name_mapping="{var_name}_seasurface"
            )
            # This level-type named "CONSTANTS" is used to indicate we want
            # constant fields (land-sea mask and surface geopotential)
            # CONSTANTS=dict(variables=dict(lsm=[0], z=[0])),
        ),
        single_levels_accum=dict(
            heightAboveGround_accum=dict(
                source_level_type="heightAboveGround",
                variables={
                    **{
                        v: [0]
                        for v in [
                            "lwavr",
                            "swavr",
                            "rain",
                            "snow",
                            "snsub",
                            "nlwrs",
                            "nswrs",
                            "lhsub",
                            "lhe",
                            "grpl",
                            "dne",
                            "grad",
                            #"sshf", # not found in IBERA
                            "wevap",
                            "vflx",
                            "uflx",
                            "tp",
                        ]
                    },
                    **{
                        "tmin": [2],
                        "tmax": [2],
                        "fg": [10],
                    },
                },
                level_name_mapping="{var_name}{level:d}m",
            ),
            nominalTop=dict(
                variables={v: [0] for v in "bt_wv_cl bt_ir_cl".split()},
                level_name_mapping="{var_name}_toa"
            ),
        ),
        soil_levels=dict(
            heightAboveGround=dict(
                variables={
                    **{
                        v: [830, 831, 840, 841]
                        for v in "t sm".split()
                    },
                },
            ),
        )
    ),
)
# https://cfconventions.org/Data/cf-standard-names/current/build/cf-standard-name-table.html

CF_CANONICAL_UNITS = dict(
    air_temperature="K",
    relative_humidity="1",
    x_wind="m s-1",
    y_wind="m s-1",
    lagrangian_tendency_of_air_pressure="Pa s-1",
    geopotential="m2 s-2",
    atmosphere_mass_content_of_cloud_ice="kg m-2",
    atmosphere_mass_content_of_cloud_liquid_water="kg m-2",
    low_type_cloud_area_fraction="1",
    medium_type_cloud_area_fraction="1",
    high_type_cloud_area_fraction="1",
    cloud_area_fraction="1",
    atmosphere_convective_available_potential_energy_wrt_surface="J kg-1",
    cloud_base_altitude="m",
    cloud_top_altitude="m",
    atmosphere_mass_content_of_graupel="kg m-2",
    brightness_temperature_at_cloud_top="K",
    rainfall_amount="kg m-2",
    snowfall_amount="kg m-2",
    visibility_in_air="m",
    air_pressure="Pa",
    upward_air_velocity="m s-1",
    atmosphere_mass_content_of_water_vapor="kg m-2",
    air_pressure_at_mean_sea_level="Pa",
    surface_geopotential="m**2 s**-2",
    land_binary_mask="1",
    atmosphere_boundary_layer_thickness="m",
    predominant_precipitation_type_at_surface=None,  # doens't have any canonical units
    surface_snow_sublimation_amount="kg m-2",
    surface_net_downward_longwave_flux="J m**-2",  # XXX: should be `W m-2`
    surface_net_downward_shortwave_flux="J m**-2",  # XXX: should be `W m-2`
    surface_upward_latent_heat_flux_due_to_sublimation="J m**-2",  # XXX: should be `W m-2`
    surface_upward_latent_heat_flux_due_to_evaporation="J m**-2",  # XXX: should be `W m-2`
    graupel_fall_amount="kg m-2",
    water_evaporation_amount="kg m-2",
    downward_northward_momentum_flux_in_air="Pa",
    downward_eastward_momentum_flux_in_air="Pa",
    precipitation_amount="kg m-2",
    dew_point_temperature="K",
    specific_humidity="1",
    wind_speed="m s-1",
    wind_from_direction="degree",
    wind_speed_of_gust="m s-1",
    surface_roughness_length="m",
    surface_temperature="K",
)

CF_EXTRA_FIELDS = dict(
    predominant_precipitation_type_at_surface=dict(
        flag_values=[],
        flag_meanings=[],
    )
)

CF_STANDARD_NAME_TO_DANRA_NAME = dict(
    CONSTANTS=dict(orog="surface_geopotential", lsm="land_binary_mask"),
    isobaricInhPa=dict(
        z="geopotential",
        t="air_temperature",
        u="x_wind",
        v="y_wind",
        # tw="upward_air_velocity",
        omega="lagrangian_tendency_of_air_pressure",
        # r="relative_humidity",
        q="specific_humidity",
        # ciwc_cond="atmosphere_mass_content_of_cloud_ice",  # NOTE: ciwc is the column integrated cloud ice content
        # cwat_cond="atmosphere_mass_content_of_cloud_liquid_water",  # NOTE: cwat is the column integrated cloud liquid water content
    ),
    heightAboveGround=dict(
        t="air_temperature",
        r="relative_humidity",
        u="x_wind",  # NOTE: not u_wind as the winds are grid-aligned and the grid is rotated
        v="y_wind",  # NOTE: same as above
        # single level fields that are given on "heightAboveGround" in DANRA:
        hcc="high_type_cloud_area_fraction",
        mcc="medium_type_cloud_area_fraction",
        lcc="low_type_cloud_area_fraction",
        tcc="cloud_area_fraction",
        # icei=None,  # XXX: not sure that what this is and not found in IBERA
        mld="atmosphere_boundary_layer_thickness",
        pres="air_pressure",
        lwavr=None,  # XXX: not sure whether this near-surface or top-of-atmosphere longwave radiation flux
        swavr=None,  # XXX: not sure whether this is near-surface of top-of-atmosphere shortwave radiation flux
        prtp="predominant_precipitation_type_at_surface",
        psct="brightness_temperature_at_cloud_top",
        pscw=None,  # doesn't appear to have an equivalent in CF conventions
        pstb=None,  # doesn't appear to have an equivalent in CF conventions
        # pstbc=None,  # doesn't appear to have an equivalent in CF conventions and not found in IBERA
        # sf="snowfall_amount", # not found in IBERA
        vis="visibility_in_air",
        xhail=None,  # XXX: I think this might be "hail_fall_amount" but I'm not sure about the accumulation window
        rain="rainfall_amount", # duplicada en heightAboveGround por ser instantánea o acumulada ¿Cuál se está guardando?
        snow="snowfall_amount", # duplicada en heightAboveGround por ser instantánea o acumulada ¿Cuál se está guardando?
        snsub="surface_snow_sublimation_amount",
        # nlwrs="surface_net_downward_longwave_flux", # up/downward?
        # nswrs="surface_net_downward_shortwave_flux", # up/downward?
        lhsub="surface_upward_latent_heat_flux_due_to_sublimation",
        lhe="surface_upward_latent_heat_flux_due_to_evaporation",
        grpl="graupel_fall_amount", # Standard names for "graupel_and_hail" should be used to describe data produced by models that do not distinguish between hail and graupel
        # "dne",
        # "grad",
        # "sshf", # not found in IBERA
        wevap="water_evaporation_amount",
        vflx="downward_northward_momentum_flux_in_air",
        uflx="downward_eastward_momentum_flux_in_air",
        tp="precipitation_amount",
        cb="cloud_base_altitude",
        ct="cloud_top_altitude",
        td="dew_point_temperature",
        tmin=None,  # doesn't appear to have an equivalent in CF conventions
        tmax=None,  # doesn't appear to have an equivalent in CF conventions
        # 2sh="specific_humidity", # XXX: raise error due to start with a digit
        ws="wind_speed",
        wdir="wind_from_direction", # or wind_to_direction? Exception: Units missmatch for wdir10m, wind_from_direction Degree true != degree
        fg="wind_speed_of_gust",
        #sr="surface_roughness_length", # not sure
        #sm="",
    ),
    entireAtmosphere=dict(
        # CAPE appears be calculated wrt surface in Harmonie, https://github.com/Hirlam/Harmonie/blob/abf7cdbe6c4d2460005ab2c00e286198b2f384c1/util/gl/grb/cape.f90#L35
        cape="atmosphere_convective_available_potential_energy_wrt_surface",
        wvint="atmosphere_mass_content_of_water_vapor"
    ),
    nominalTop=dict(
        # nswrt="toa_net_downward_shortwave_flux", # up/downward?
        # nlwrt="toa_net_downward_longwave_flux", # up/downward? 
    ),
    heightAboveSea=dict(pres="air_pressure_at_mean_sea_level"),
    meanSea=dict(t="surface_temperature")
)
CF_STANDARD_NAME_TO_DANRA_NAME["heightAboveGround"]["2sh"] = "specific_humidity"

SINGLE_LEVEL_VARIABLE_RENAMING = dict(
    # These are all fields which shouldn't have been on "height levels" in my
    # (Leif) opinion. Rather than implementing functiontionality to make the
    # formatting string conditional I will just rename these variables before
    # writing the final output
    hcc0m="hcc",
    # icei0m="icei",
    lcc0m="lcc",
    lwavr0m="lwavr",
    mcc0m="mcc",
    mld0m="mld",
    prtp0m="prtp",
    psct0m="psct",
    pscw0m="pscw",
    pstb0m="pstb",
    # pstbc0m="pstbc",
    swavr0m="swavr",
    xhail0m="xhail",
    tcc0m="tcc",
    # sf0m="sf",
    vis0m="vis",
    rain0m="rain",
    snow0m="snow",
    snsub0m="snsub",
    nlwrs0m="nlwrs",
    nswrs0m="nswrs",
    lhsub0m="lhsub",
    lhe0m="lhe",
    grpl0m="grpl",
    dne0m="dne",
    grad0m="grad",
    sshf0m="sshf",
    wevap0m="wevap",
    vflx0m="vflx",
    uflx0m="uflx",
    tp0m="tp",
    cb0m="cb",
    ct0m="ct",
)
SINGLE_LEVEL_VARIABLE_RENAMING["2sh2m"] = "q2m"

VARIABLE_RENAMING = dict(
    single_levels_instant=SINGLE_LEVEL_VARIABLE_RENAMING,
    single_levels_accum=SINGLE_LEVEL_VARIABLE_RENAMING,
)
