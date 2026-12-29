#!/usr/bin/env bash
# Downloads llama.cpp and a small open model (about 1.1 GB) once, then serves it on 127.0.0.1:8555. Linux x64.
set -euo pipefail
dir="${AGENT_MODEL_DIR:-$HOME/.cache/edit-desk-agent}"
build=b13793
model=qwen2.5-1.5b-instruct-q4_k_m.gguf
mkdir -p "$dir"
cd "$dir"
if [ ! -x "llama-$build/llama-server" ]; then
  curl -fL --retry 3 -o llama.tgz "https://github.com/ggml-org/llama.cpp/releases/download/$build/llama-$build-bin-ubuntu-x64.tar.gz"
  tar xzf llama.tgz && rm llama.tgz
fi
if [ ! -f "$model" ]; then
  curl -fL --retry 3 -o "$model.part" "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/$model"
  mv "$model.part" "$model"
fi
export LD_LIBRARY_PATH="$PWD/llama-$build:${LD_LIBRARY_PATH:-}"
exec "llama-$build/llama-server" -m "$model" --jinja -c 4096 --host 127.0.0.1 --port "${PORT:-8555}"
