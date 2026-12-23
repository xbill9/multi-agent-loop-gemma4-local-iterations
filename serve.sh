#!/bin/bash
# Serve one Gemma 4 size with llama.cpp on :8080.
#   ./serve.sh <e2b|e4b|12b> <3050|cpu>
# Paths, KV type and draft length come from the matching gemma4-dev rig's tpu.env.
# CTX is per slot; SLOTS>1 is for quality runs only (it changes per-request speed).
set -eu
cd "$(dirname "$0")"
M=${1:-e2b}; HW=${2:-3050}
case $M in e2b) S=2b ;; e4b) S=4b ;; 12b) S=12b ;; *) echo "unknown model $M"; exit 2 ;; esac
case $HW in 3050) H=3050oem ;; cpu) H=cpu ;; *) echo "unknown hardware $HW"; exit 2 ;; esac
ENV=$HOME/gemma4-dev/local-llamacpp-$H-$S-q4_0/tpu.env
get() { grep "^$1=" "$ENV" | cut -d= -f2- | tr -d '"'; }
curl -s localhost:8080/health >/dev/null && { echo "something already answers on :8080"; exit 1; }
CTX=${CTX:-32768}; SLOTS=${SLOTS:-1}; BIN=${LLAMA_SERVER:-$(get LLAMA_SERVER_BIN)}
ARGS=(-m "$(get MODEL_PATH)" --alias "gemma-4-$M" --host 127.0.0.1 --port 8080
  -c $((CTX * SLOTS)) --parallel "$SLOTS" -fa 1 -t "${THREADS:-$(get THREADS)}" -tb "${THREADS_BATCH:-$(get THREADS_BATCH)}"
  -ctk "$(get KV_CACHE_TYPE)" -ctv "$(get KV_CACHE_TYPE)"
  --jinja --reasoning off --metrics --temp 1.0 --top-k 64 --top-p 0.95)
if [ "$HW" = cpu ]; then
  export CUDA_VISIBLE_DEVICES=
else
  ARGS+=(-ngl 99 -md "$(get SPEC_DRAFT_MODEL)" --spec-type draft-mtp -ngld all --spec-draft-n-max "$(get SPEC_DRAFT_N_MAX)")
  OT=$(get OVERRIDE_TENSORS || true); [ -n "$OT" ] && ARGS+=(-ot "$OT")
fi
mkdir -p logs; echo $$ > logs/server.pid
exec "$BIN" "${ARGS[@]}"
