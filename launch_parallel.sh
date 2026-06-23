#!/bin/bash

WORK_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$WORK_DIR" || exit 1

#STREAMS=("1" "1b" "2" "3" "4")
STREAMS=("1b" "2" "3" "4")
for strid in "${STREAMS[@]}"; do
    ./launch.sh "$strid"
    sleep 60
done

