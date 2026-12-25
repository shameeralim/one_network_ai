#!/bin/sh
# Runs faults with the agent, three seeds each.
# Usage: ./run_all.sh MODEL [OUTDIR] [MAX_STEPS] [FAULTS...]
# Uses the python of your active virtual environment (or set PYTHON=/path/to/python). The model must be downloaded already.
cd "$(dirname "$0")"
M="$1"; OUT="${2:-results/run}"; STEPS="${3:-25}"; shift 3 2>/dev/null
FAULTS="${*:-1 2 3 4 5}"
mkdir -p "$OUT"
for f in $FAULTS; do
  ./faults/fault.py inject $f
  for s in 1 2 3; do
    HF_HUB_OFFLINE=1 "${PYTHON:-python}" -I agent/netagent.py --model "$M" --seed $s --max-steps $STEPS \
      --problem "client 10.1.1.10 cannot reach server 10.2.2.10" --log $OUT/fault${f}_run${s}.json > $OUT/fault${f}_run${s}.txt 2>&1
    echo "fault $f run $s done"
  done
  ./faults/fault.py restore $f
done
