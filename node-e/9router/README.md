# Node E — 9Router LLM Gateway (`node-e/9router`)

**9Router** (`decolua/9router`) provides a single OpenAI-compatible API endpoint (`http://macbook-pro:20128/v1`) for the WAQF cluster, multiplexing local Ollama instances and optional cloud fallbacks.

## Priority Failover Chain
See [`routes.example.json`](./routes.example.json) for the full schema:
1. **`ollama-node-e-m4`** (`http://host.docker.internal:11434/v1`) — Primary native macOS Ollama on Apple M4 (`qwen2.5:14b`, `llama3.1:8b`).
2. **`ollama-node-d-zenbook`** (`http://zenbook:11434/v1`) — Secondary Ollama on Node D (`phi4`, `qwen2.5:7b`).
3. **`ollama-node-b-rog`** (`http://rog:11434/v1`) — Light Ollama on Node B (`qwen2.5:7b`, `phi4-mini`).
4. **`openrouter-fallback`** (`https://openrouter.ai/api/v1`) — Optional cloud fallback if `OPENROUTER_API_KEY` is configured in `.env`.

## Setup Steps
1. Ensure native Ollama on Node E is listening on `0.0.0.0:11434` (see `../ollama/README.md`).
2. Start Node E stack:
   ```bash
   docker compose -f node-e/docker-compose.yml up -d --build
   ```
3. Open the 9Router dashboard at `http://macbook-pro:20128` (or `http://localhost:20128` locally on MacBook Pro M4).
4. Add the upstream providers listed in `routes.example.json`, generate a router API key, and store it in `.env` as `ROUTER_API_KEY`.
5. Verify health & models:
   ```bash
   curl -s http://macbook-pro:20128/api/health
   curl -s http://macbook-pro:20128/v1/models
   ```
