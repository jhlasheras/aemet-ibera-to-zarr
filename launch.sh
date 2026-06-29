#!/bin/bash

WORK_DIR="$(cd "$(dirname "$0")" && pwd)"
ID=$1
USED_NODES=$(squeue -u "$USER" -h -o "%N" | tr '\n' ',' | sed 's/,$//')

if [ -n "$USED_NODES" ]; then
    sbatch -J "zarSTR${ID}" --exclude="$USED_NODES" "${WORK_DIR}/batch_script.sh" "$ID"
else
    sbatch -J "zarSTR${ID}" "${WORK_DIR}/batch_script.sh" "$ID"
fi
