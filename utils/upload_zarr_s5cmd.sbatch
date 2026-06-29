#!/bin/bash
#SBATCH --job-name=upload_zarr
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=4G
#SBATCH --time=04:00:00
#SBATCH --output=../logs/upload_zarr_%j.out
#SBATCH --error=../logs/upload_zarr_%j.err

set -euo pipefail

SUBMIT_DIR="$SLURM_SUBMIT_DIR"
mkdir -p ${SLURM_SUBMIT_DIR}/logs

TEST_NAME="${1:?Uso: sbatch upload_zarr_s5cmd.sbatch TEST_NAME [LEVEL|all] [STREAM]}"
LEVEL="${2:-all}"
STREAM="${3:-${TEST_NAME%_*}}"


LOCAL_ROOT="/lustre/utmp/pn70/ibera/temp/data"
S3_ROOT="s3://ibera-zarr-dev/work"
ENDPOINT="https://s3.waw3-1.cloudferro.com"

export AWS_ACCESS_KEY_ID=$(grep '^access_key' ~/.s3cfg | cut -d= -f2 | xargs)
export AWS_SECRET_ACCESS_KEY=$(grep '^secret_key' ~/.s3cfg | cut -d= -f2 | xargs)

unset AWS_PROFILE
unset AWS_SESSION_TOKEN

upload_one_level () {
    local level="$1"

    local src="${LOCAL_ROOT}/${TEST_NAME}/${level}.zarr/"
    local dst="${S3_ROOT}/${level}/${STREAM}/${TEST_NAME}.zarr/"

    if [ ! -d "$src" ]; then
        echo "ERROR: no existe $src"
        exit 1
    fi

    echo "Subiendo:"
    echo "  SRC=$src"
    echo "  DST=$dst"

    s5cmd \
      --endpoint-url "$ENDPOINT" \
      --numworkers 16 \
      --log info \
      sync "$src" "$dst"

    echo "Tamaño remoto:"
    s5cmd --endpoint-url "$ENDPOINT" du "$dst"
}

echo "Inicio: $(date)"
echo "TEST_NAME=$TEST_NAME"
echo "LEVEL=$LEVEL"
echo "STREAM=$STREAM"

s5cmd --endpoint-url "$ENDPOINT" ls s3://ibera-zarr-dev/ > /dev/null

if [ "$LEVEL" = "all" ]; then
    for level in single_levels_accum single_levels_inst height_levels pressure_levels soil_levels; do
        upload_one_level "$level"
    done
else
    upload_one_level "$LEVEL"
fi

echo "Fin: $(date)"
