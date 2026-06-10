#!/bin/bash -l

#SBATCH --time=21:00:00   # job time limit (10 días --> single_levels: 50 min; pressure_levels: 3h 10 min; )
#SBATCH --mem=40GB        # RAM in MB per node (6 GB per task)
#SBATCH -N 1              # number of nodes
#SBATCH --ntasks=5        # same as job steps (i.e. srun's) or n process (multiprocesing)

#SBATCH -p desa           # partition to use (desa by default)
#SBATCH --output=log_job-%j.out
#SBATCH --error=log_job-%j.err

ID=$1
PROGRESS_FILE="progress${ID}.log"

if [[ ! -f "$PROGRESS_FILE" ]]; then
    echo "$PROGRESS_FILE not exists" >& 2
    exit 1
fi

cd /perm/pred/pn70/repos/AEMET-ibera-to-zarr
source "$PROGRESS_FILE"

STEP_ID=$(printf "%02d" "$STEP")
NAME_DIR="IBERA${ID}_${STEP_ID}"
BASE_DATE="${DTG:0:4}-${DTG:4:2}-${DTG:6:2}"
DATE_INI=$(date -d "$BASE_DATE" +"%Y-%m-%dT%H:%M")
DATE_END=$(date -d "$BASE_DATE +60 days ${DTG:8:2}:00:00" +"%Y-%m-%dT%H:%M")

# update config file
sed -i "s/^VERSION *= *.*/VERSION = \"$NAME_DIR\"/" danra_to_zarr/pipeline/config.py
sed -i "s/^t_start *= *.*/t_start = \"$DATE_INI\"/" danra_to_zarr/pipeline/config.py
sed -i "s/^t_end *= *.*/t_end = \"$DATE_END\"/" danra_to_zarr/pipeline/config.py

parts=("single_levels_inst" "single_levels_accum" "pressure_levels" "height_levels" "soil_levels")
for part in "${parts[@]}"; do
    srun --ntasks=1 --mem=8G pixi run python -m luigi --module danra_to_zarr.pipeline DanraZarrCollection --part-id "$part" --local-scheduler &
done

wait

DIR_OUTPUT="/lustre/utmp/pn70/ibera/temp/data/${NAME_DIR}"
if [[ -d "$DIR_OUTPUT" ]]; then
    COUNT=$(lfs find "$DIR_OUTPUT" -maxdepth 1 -type d -name "*.zarr" | wc -l)
    if [[ "$COUNT" -eq 5 ]]; then
        NEW_STEP=$((STEP + 1))
        NEW_DTG=$(date -d "$BASE_DATE +60 days ${DTG:8:2}:00:00" +"%Y%m%d%H")
        sed -i "s/^STEP=.*/STEP=${NEW_STEP}/" "$PROGRESS_FILE"
        sed -i "s/^DTG=.*/DTG=${NEW_DTG}/" "$PROGRESS_FILE"
    else
        echo "Number of generated zarr files is lower than expected: ${COUNT} vs 5 for simulation ${NAME_DIR}" >& 2
    fi
else
    echo "$DIR_OUTPUT not exists" >& 2
fi

echo "This message is printed in the standar output, so log_job-ID.out will contain this chain"
echo "This message is printed in the error output, so log_job-ID.err will contain this chain" >&2

