# Node E — Native macOS Ollama Setup (Apple M4, 16GB Unified Memory)

Running Ollama **natively on macOS** (rather than inside a Linux container) allows full Apple Silicon Metal GPU acceleration, while `9router` and `hermes-keuangan` run inside OrbStack / Docker Desktop and connect via `host.docker.internal:11434`.

## Installation & Binding to Tailscale/Docker Bridge
```bash
# 1. Install dependencies
brew install orbstack tailscale ollama

# 2. Allow containers and Tailscale peers (9Router, Node A n8n, Node D failover) to reach Ollama
launchctl setenv OLLAMA_HOST "0.0.0.0:11434"
launchctl setenv OLLAMA_KEEP_ALIVE "15m"

# 3. Start Ollama (or restart the Ollama desktop app so launchctl env vars take effect)
OLLAMA_HOST=0.0.0.0:11434 ollama serve &

# 4. Pull recommended models for 16GB unified memory
./node-e/ollama/pull-models.sh
```

## Memory Sizing Notes (16GB Unified Memory)
- `qwen2.5:14b` (~9 GB quantized) leaves sufficient headroom for macOS, OrbStack (`waqf-9router` + `waqf-keuangan-agent`), and Node A PostgreSQL backup files.
- Keep `OLLAMA_MAX_LOADED_MODELS=1` if you also run heavy local analytics tools simultaneously.
