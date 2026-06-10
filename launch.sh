#!/bin/bash

WORK_DIR="$(cd "$(dirname "$0")" && pwd)"
ID=$1

sbatch -J "zarSTR${ID}" "${WORK_DIR}/batch_script.sh" "$ID"
