#!/bin/bash
# Whole-app setups on the 12 scored topics: scripts/arms.sh <3050|cpu> <hardware label> <model> [reps]
#   codelab  judge decides, cap 3, builder reads the whole session
#   fixed    2 rounds, fixed critique (the default)
#   sourced  2 rounds, the fixed critique limited to what the search returned
#   fixed1, fixed3  the default with 1 or 3 rounds
# ARMS="fixed1 fixed3" picks setups; without it the first three run.
# Courses go to results/arms-<model>-<label>.jsonl. Finished ones are skipped, so it can be stopped and
# continued; make report prints the comparison. On a laptop, run it on mains power with nothing else busy.
set -u
cd "$(dirname "$0")/.."; mkdir -p logs results
KIND=$1 HWL=$2 M=$3 REPS=${4:-1}
export SMOKE_OUT=results/arms-$M-$HWL.jsonl
curl -s localhost:8080/health >/dev/null && { echo "something already answers on :8080; run make stop first"; exit 1; }
make -s serve M="$M" HW="$KIND" || exit 1
for r in $(seq "$REPS"); do
  for arm in ${ARMS:-codelab fixed sourced}; do
    case $arm in
      codelab) set -- LOOP_MAX=3 LOOP_CRITIQUE=judge LOOP_STOP=judge BUILDER_CONTEXT=full ;;
      fixed[0-9]*) set -- LOOP_MAX="${arm#fixed}" LOOP_CRITIQUE=fixed LOOP_STOP=never BUILDER_CONTEXT=drafts ;;
      *) set -- LOOP_MAX=2 LOOP_CRITIQUE=$arm LOOP_STOP=never BUILDER_CONTEXT=drafts ;;
    esac
    echo "=== $(date +%T) $arm, repeat $r"
    scripts/stack.sh GEMMA_MODEL="gemma-4-$M" LOOP_BUDGET_S=0 LOOP_ONLY=0 "$@" || break 2
    SMOKE_ARM=$arm SMOKE_REPS=$r SMOKE_SCORED=1 python3 scripts/smoke.py
  done
done
make -s stop
