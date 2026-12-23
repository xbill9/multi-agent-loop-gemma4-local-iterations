#!/bin/bash
# Start the four agents and the web app on this machine. Every LLM call goes to
# Gemma 4 on llama-server at $GEMMA_API (start it first: make serve).
cd "$(dirname "$0")"
LOGS=$PWD/logs; mkdir -p "$LOGS"
for p in 8000 8001 8002 8003 8004; do
  (exec 3<>"/dev/tcp/127.0.0.1/$p") 2>/dev/null && { echo "port $p is in use; run make stop first"; exit 1; }
done
echo $$ > "$LOGS/stack.pid"

export GEMMA_MODEL=${GEMMA_MODEL:-gemma-4-e2b}
export GEMMA_API=${GEMMA_API:-http://127.0.0.1:8080/v1}
unset GOOGLE_CLOUD_PROJECT  # no Cloud Trace export from the web app
curl -sf "${GEMMA_API%/v1}/health" >/dev/null || { echo "llama-server not answering at $GEMMA_API; run make serve"; exit 1; }

start() {  # name dir port [--a2a]
  (cd "agents/$2" && exec python3 adk_app.py --host 127.0.0.1 --port "$3" $4 . > "$LOGS/$1.log" 2>&1) &
  PIDS+=($!)
}
PIDS=()
stop() {  # a service still answering a request gets 3 s, then SIGKILL
  kill "${PIDS[@]}" 2>/dev/null
  for _ in 1 2 3 4 5 6; do kill -0 "${PIDS[@]}" 2>/dev/null || break; sleep 0.5; done
  kill -9 "${PIDS[@]}" 2>/dev/null; wait; rm -f "$LOGS/stack.pid"; exit
}
trap stop INT TERM
start researcher researcher 8001 --a2a
start judge judge 8002 --a2a
start content_builder content_builder 8003 --a2a

export RESEARCHER_AGENT_CARD_URL=http://localhost:8001/a2a/agent/.well-known/agent-card.json
export JUDGE_AGENT_CARD_URL=http://localhost:8002/a2a/agent/.well-known/agent-card.json
export CONTENT_BUILDER_AGENT_CARD_URL=http://localhost:8003/a2a/agent/.well-known/agent-card.json
for u in $RESEARCHER_AGENT_CARD_URL $JUDGE_AGENT_CARD_URL $CONTENT_BUILDER_AGENT_CARD_URL; do
  for i in $(seq 60); do curl -sf "$u" >/dev/null && break; sleep 1; done
done
start orchestrator orchestrator 8004
for i in $(seq 60); do curl -sf localhost:8004/list-apps >/dev/null && break; sleep 1; done

(cd app && AGENT_SERVER_URL=http://localhost:8004 exec python3 -m uvicorn main:app --host 127.0.0.1 --port 8000 > "$LOGS/app.log" 2>&1) &
PIDS+=($!)
for i in $(seq 60); do curl -sf localhost:8000/ >/dev/null && break; sleep 1; done

echo "Researcher :8001  Judge :8002  Content builder :8003  Orchestrator :8004"
echo "Web app: http://localhost:8000   (model $GEMMA_MODEL at $GEMMA_API, logs in logs/)"

wait
