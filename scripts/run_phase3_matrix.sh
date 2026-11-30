#!/bin/bash
# Phase 3 main matrix: systems x scenarios, run back to back. Resumable: skips runs whose
# results folder already has a config.yaml. Summary appended to results/p3-summary.txt.
# (Plain case statements: macOS ships bash 3.2, which has no associative arrays.)
cd ~/BFTBrain
caffeinate -i -t 14400 &>/dev/null &
CAF=$!

args_for() { case $1 in orig) echo "";; forget) echo "--replay-buffer 50";; dwell) echo "--dwell 1";; probe) echo "--probe 1";; esac; }
conf_for() { case $1 in trap) echo exp/pilot/phase3-trap-test.yaml;; onoff) echo exp/pilot/phase2-onoff-adaptive.yaml;; noattack) echo exp/pilot/phase3-noattack.yaml;; esac; }
dur_for()  { case $1 in trap) echo 2000;; *) echo 900;; esac; }

RUNS=${RUNS:-"trap:forget trap:dwell onoff:probe onoff:forget onoff:dwell noattack:orig noattack:forget noattack:dwell noattack:probe"}

for r in $RUNS; do
  scen=${r%%:*}; sys=${r##*:}; out=results/p3-$scen-$sys; a=$(args_for $sys)
  if [ -f "$out/config.yaml" ]; then echo "skip $out"; continue; fi
  echo "$(date '+%F %T') start $out ($a)"
  LEARNING_ARGS="$a" scripts/pilot_run.sh "$(conf_for $scen)" pbft "$(dur_for $scen)" "$out" learning > "$out.out" 2>&1
  {
    echo "=== $out  args='$a'  $(date '+%F %T')"
    if [ "$scen" = trap ]; then .venv/bin/python scripts/analyze_pilot.py "$out" 60; grep -h "ATTACK STATE" "$out"/logs/*.log
    else .venv/bin/python scripts/analyze_phase2.py "$out" | head -12; fi
    echo
  } >> results/p3-summary.txt 2>&1
done
kill $CAF 2>/dev/null
echo "$(date '+%F %T') all done"
