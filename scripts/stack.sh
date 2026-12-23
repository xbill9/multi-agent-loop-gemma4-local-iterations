#!/bin/bash
# Restart the five services in the background with the environment given: scripts/stack.sh VAR=x ...
cd "$(dirname "$0")/.."; mkdir -p logs results
if [ -f logs/stack.pid ]; then
  kill "$(cat logs/stack.pid)" 2>/dev/null
  for _ in $(seq 40); do [ -f logs/stack.pid ] || break; sleep 0.5; done
fi
env WIKI_CORPUS="$PWD/data/articles.json" "$@" setsid nohup ./run_local.sh > logs/stack.out 2>&1 < /dev/null &
sleep 2
for _ in $(seq 60); do grep -q '^Web app' logs/stack.out && exit 0; grep -q 'in use\|not answering' logs/stack.out && break; sleep 1; done
cat logs/stack.out; exit 1
