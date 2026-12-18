#!/usr/bin/env bash
# One B attempt: fresh copy of the pre-fight master save, recording, scripted fight. usage: bash run_B.sh TAG [budget_s]
set -u
TAG=$1; BUDGET=${2:-2400}
ROOT=/c/Reinforce_Agent/minecraft-rl; PY=/c/Reinforce_Agent/.venv/Scripts/python.exe
cd "$ROOT"
echo "[$(date +%T)] attempt $TAG: restore master"
bash restart_endtest.sh
sleep 15
rm -f results/endB/STOP_RECORDING
"$PY" -u record_game.py "results/endB/$TAG.mp4" 6 60 > "runs/progress/rec_$TAG.log" 2>&1 &
echo "[$(date +%T)] fight start"
"$PY" -u end_fight.py "$TAG" "$BUDGET" > "runs/progress/end$TAG.log" 2> "runs/progress/end$TAG.err"
echo "[$(date +%T)] fight exit code $?"
touch results/endB/STOP_RECORDING; sleep 3
grep -a "END_FIGHT\|KILLED" "runs/progress/end$TAG.log"
grep -a "Free the End\|free_the_end" server_endtest/console_detached.log
