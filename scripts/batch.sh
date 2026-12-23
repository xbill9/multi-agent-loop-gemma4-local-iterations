#!/bin/bash
# The whole experiment for one machine: scripts/batch.sh <3050|cpu> <hardware label> <phase> ...
#   quality:<model>:<slots>:<reps>  12 topics, 10 rounds, both critiques, then courses from rounds 1,2,3,5,10
#   timing:<model>                  4 topics, one request at a time: judge x 1 round, fixed critique x 3 rounds, one course
# Finished runs are skipped, so a batch can be stopped and continued.
set -u
cd "$(dirname "$0")/.."; mkdir -p logs results
KIND=$1 HWL=$2; shift 2
TIMED=("the history of the Erie Canal" "the Black Death" "the life cycle of stars" "the Apollo 11 mission")

stop_server() {
  [ -f logs/server.pid ] && kill "$(cat logs/server.pid)" 2>/dev/null
  for _ in $(seq 40); do curl -s localhost:8080/health >/dev/null || break; sleep 0.5; done
}
server() {  # model slots
  stop_server
  SLOTS=$2 setsid nohup ./serve.sh "$1" "$KIND" > "logs/server-$1.log" 2>&1 < /dev/null &
  for _ in $(seq 180); do curl -sf localhost:8080/health >/dev/null && break; sleep 1; done
  curl -s localhost:8080/v1/models | grep -q "\"gemma-4-$1\"" && return  # the model asked for, not a leftover server
  echo "server for $1 did not start"; tail -5 "logs/server-$1.log"; return 1
}
loop() {  # model critique rounds jobs reps out [topic ...]
  local m=$1 c=$2 n=$3 j=$4 r=$5 o=$6; shift 6
  scripts/stack.sh GEMMA_MODEL="gemma-4-$m" LOOP_ONLY=1 LOOP_STOP=never LOOP_MAX="$n" LOOP_CRITIQUE="$c" || return 1
  OUT=$o MODEL=$m HW=$HWL CRITIQUE=$c JOBS=$j REPS=$r python3 scripts/trajectory.py "$@"
}
for phase in "$@"; do
  IFS=: read -r what m slots reps <<< "$phase"
  echo "=== $(date +%T) $phase"
  case $what in
    quality)
      server "$m" "$slots" || continue
      for c in judge fixed; do loop "$m" $c 10 "$slots" "$reps" results/quality.jsonl; done
      MODEL=$m JOBS=$slots python3 scripts/build_courses.py results/quality.jsonl results/courses.jsonl 2>&1 | grep -E '^[0-9]+ courses|^done' ;;
    timing)
      server "$m" 1 || continue
      loop "$m" judge 1 1 1 "results/timing-$HWL.jsonl" "${TIMED[@]}"
      loop "$m" fixed 3 1 1 "results/timing-$HWL.jsonl" "${TIMED[@]}"
      MODEL=$m JOBS=1 ROUNDS=1 python3 scripts/build_courses.py "results/timing-$HWL.jsonl" "results/timing-courses-$HWL.jsonl" 2>&1 | grep -E '^[0-9]+ courses|^done' ;;
  esac
done
[ -f logs/stack.pid ] && kill "$(cat logs/stack.pid)"
stop_server
echo "=== $(date +%T) finished"
