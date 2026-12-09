#!/usr/bin/env bash
# Quick smoke tests with curl. Usage: ./examples/curl.sh
# The endpoint is open; if VLLM_API_KEY is set (env or ../.env), it is sent.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && { set -a; . ./.env; set +a; }
BASE=${KIMI_BASE_URL:-https://kimi-linear.numerata.lupine.page/v1}
AUTH=(-H "Content-Type: application/json")
[ -n "${VLLM_API_KEY:-}" ] && AUTH+=(-H "Authorization: Bearer $VLLM_API_KEY")

echo "== 1. List models"
curl -s "$BASE/models" "${AUTH[@]}"; echo

echo "== 2. Chat completion"
curl -s "$BASE/chat/completions" "${AUTH[@]}" -d '{
  "model": "kimi-linear",
  "messages": [
    {"role": "system", "content": "You are a concise assistant."},
    {"role": "user", "content": "Explain linear attention in two sentences."}
  ],
  "max_tokens": 200
}'; echo

echo "== 3. Streaming (tokens arrive as server-sent events)"
curl -sN "$BASE/chat/completions" "${AUTH[@]}" -d '{
  "model": "kimi-linear",
  "messages": [{"role": "user", "content": "Count from 1 to 10, one number per line."}],
  "stream": true,
  "max_tokens": 100
}'; echo

echo "== 4. Tool calling"
curl -s "$BASE/chat/completions" "${AUTH[@]}" -d '{
  "model": "kimi-linear",
  "messages": [{"role": "user", "content": "What is the weather in Paris and in Tokyo?"}],
  "tools": [{"type": "function", "function": {
    "name": "get_weather",
    "description": "Current weather for a city",
    "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}
  }}],
  "max_tokens": 200
}'; echo
