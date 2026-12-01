#!/bin/bash
# Optional reproducible CPU evaluation with a pinned small open-weight model.
set -eu
cd "$(dirname "$0")/.."
test "$(uname -s)-$(uname -m)" = Linux-x86_64 || {
  echo "This pinned local runner targets Linux AMD64; use make ai-real with another compatible provider."
  exit 2
}
cache=.cache/ai
mkdir -p "$cache" artifacts
archive="$cache/llama-b12900.tar.gz"
weights="$cache/qwen2.5-0.5b-instruct-q4_k_m.gguf"
check() { printf '%s  %s\n' "$1" "$2" | sha256sum -c -; }
download() {
  if ! test -f "$2"; then
    curl -fsSL --retry 3 --max-time 600 "$1" -o "$2.part"
    check "$3" "$2.part"
    mv "$2.part" "$2"
  fi
  check "$3" "$2"
}
download "https://github.com/ggml-org/llama.cpp/releases/download/b12900/llama-b12900-bin-ubuntu-x64.tar.gz" \
  "$archive" a2030e4080284c345ff31209ca4db1221ff31c3e9fa418a326f5740682d73ed2
download "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/9217f5db79a29953eb74d5343926648285ec7e67/qwen2.5-0.5b-instruct-q4_k_m.gguf" \
  "$weights" 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db
tar xzf "$archive" -C "$cache"
port="${LAB_AI_PORT:-18089}"
export LAB_AI_API_BASE="http://127.0.0.1:$port/v1"
export LAB_AI_MODEL=qwen2.5-0.5b-instruct-q4_k_m
export LAB_AI_API_KEY="$(.venv/bin/python -c 'import secrets; print(secrets.token_hex(24))')"
export LAB_AI_INPUT_PRICE=0 LAB_AI_OUTPUT_PRICE=0
"$cache/llama-b12900/llama-server" --model "$weights" --alias "$LAB_AI_MODEL" \
  --host 127.0.0.1 --port "$port" --threads 4 --ctx-size 4096 --parallel 1 \
  --n-gpu-layers 0 --temp 0 --seed 7 --api-key "$LAB_AI_API_KEY" >artifacts/local-ai-server.log 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true; wait "$server_pid" 2>/dev/null || true' EXIT
for i in $(seq 1 60); do
  kill -0 "$server_pid"
  if curl -fsS "http://127.0.0.1:$port/health" >/dev/null 2>&1; then break; fi
  sleep 1
done
kill -0 "$server_pid"
export PYTHONPATH=src
LAB_AI_STRUCTURED_MODE=json .venv/bin/python -m lakehouse_lab.ai_provider --real
cp artifacts/ai-observed-evaluation.json artifacts/ai-real-v1.json
LAB_AI_STRUCTURED_MODE=schema .venv/bin/python -m lakehouse_lab.ai_provider --real --baseline artifacts/ai-real-v1.json
cp artifacts/ai-observed-evaluation.json artifacts/ai-real-v2.json
