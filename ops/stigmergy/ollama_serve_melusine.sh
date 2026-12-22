#!/usr/bin/env bash
set -euo pipefail
export OLLAMA_VULKAN=1
export OLLAMA_IGPU_ENABLE=1
export OLLAMA_CONTEXT_LENGTH=16384
export OLLAMA_FLASH_ATTENTION=1
export OLLAMA_KV_CACHE_TYPE=q8_0
exec /usr/local/bin/ollama serve
