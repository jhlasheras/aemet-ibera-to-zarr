#!/usr/bin/env python3

from pathlib import Path
import argparse
import pandas as pd
import xarray as xr
import zarr
import s3fs


LEVELS = [
    "single_levels_inst",
    "single_levels_accum",
    "height_levels",
    "pressure_levels",
    "soil_levels",
]


def read_s3cfg(path="~/.s3cfg"):
    cfg = {}
    for line in Path(path).expanduser().read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip()
    return cfg


def consolidate_zarr(path, storage_options):
    fs = s3fs.S3FileSystem(**storage_options)
    store = s3fs.S3Map(root=path, s3=fs, check=False)
    zarr.consolidate_metadata(store)


def append_block(level, stream, block, base, storage_options):
    work = f"{base}/work/{level}/{stream}/{block}.zarr"
    live = f"{base}/live/{level}/{stream}.zarr"

    print(f"\n=== {level} / {stream} / {block} ===")
    print(f"WORK: {work}")
    print(f"LIVE: {live}")

    ds_live = xr.open_zarr(
        live,
        storage_options=storage_options,
        consolidated=True,
        chunks={},
    )

    ds_work = xr.open_zarr(
        work,
        storage_options=storage_options,
        consolidated=True,
        chunks={},
    )

    last_live = ds_live.time.values[-1]
    first_work = ds_work.time.values[0]

    print("live:", ds_live.time.values[0], "->", last_live, ds_live.sizes["time"])
    print("work:", first_work, "->", ds_work.time.values[-1], ds_work.sizes["time"])

    expected = (
        pd.Timestamp(last_live) +
        pd.Timedelta(hours=1)
    ).to_datetime64()

    if first_work != expected:
        raise ValueError(
            f"Temporal discontinuity.\n"
            f"Last live : {last_live}\n"
            f"Expected  : {expected}\n"
            f"Found     : {first_work}"
        )

    print("Temporal continuity check passed.")

    non_time_vars = [
        name for name, var in ds_work.variables.items()
        if "time" not in var.dims
    ]

    ds_append = ds_work.drop_vars(non_time_vars)

    ds_append.to_zarr(
        live,
        mode="a",
        append_dim="time",
        storage_options=storage_options,
        consolidated=False,
    )

    consolidate_zarr(live, storage_options)

    ds_check = xr.open_zarr(
        live,
        storage_options=storage_options,
        consolidated=True,
        chunks={},
    )

    times = pd.Index(ds_check.time.values)
    duplicated = times[times.duplicated()]

    print("final:", ds_check.time.values[0], "->", ds_check.time.values[-1], ds_check.sizes["time"])
    print("duplicated times:", duplicated.values)

    if len(duplicated) > 0:
        raise ValueError("Duplicated times detected")

    if ds_check.time.values[-1] != ds_work.time.values[-1]:
        raise ValueError("Final live time does not match work final time")

    print("OK")


def main():
    parser = argparse.ArgumentParser(
        description="Append one work Zarr block to the corresponding live Zarr."
    )
    parser.add_argument("stream", help="Stream name, e.g. IBERA1, IBERA2, IBERA4")
    parser.add_argument("block", help="Block name, e.g. IBERA1_02")
    parser.add_argument(
        "--level",
        default="all",
        help="Level to append or 'all'. Default: all",
    )
    parser.add_argument(
        "--base",
        default="s3://ibera-zarr-dev",
        help="Base S3 path. Default: s3://ibera-zarr-dev",
    )

    args = parser.parse_args()

    cfg = read_s3cfg()

    storage_options = {
        "key": cfg["access_key"],
        "secret": cfg["secret_key"],
        "client_kwargs": {
            "endpoint_url": "https://s3.waw3-1.cloudferro.com",
        },
    }

    if args.level == "all":
        levels = LEVELS
    else:
        levels = [args.level]

    for level in levels:
        append_block(
            level=level,
            stream=args.stream,
            block=args.block,
            base=args.base,
            storage_options=storage_options,
        )


if __name__ == "__main__":
    main()