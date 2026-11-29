# Optional AI Provider

## Default behavior

AION runs with the AI provider disabled by default. Numeric answers, KPIs, and insights are calculated by fixed, parameterized SQL. The application does not call a paid API and does not send data to an external model.

## Optional local Ollama adapter

If a local Ollama installation is available, set these environment variables before starting the application:

**PowerShell**
```powershell
$env:AION_LLM_PROVIDER = "ollama"
$env:AION_OLLAMA_BASE_URL = "http://127.0.0.1:11434"
$env:AION_OLLAMA_MODEL = "qwen2.5:3b"
python -m uvicorn app.main:app --reload
```

The configured endpoint is restricted in code to loopback hosts (`localhost`, `127.0.0.1`, or `::1`). The provider receives only the question, deterministic SQL answer, and evidence object. It is an explanation layer and cannot change the numeric result. If the local model is unavailable, the deterministic answer still returns.

The model must be downloaded separately in Ollama. This is optional and may require disk space and RAM; the MVP works without it.

## Safety boundary

- No cloud model provider is configured.
- No API key is required.
- The model is not allowed to issue SQL or tools.
- SQL remains parameterized and read-only.
- User question text and database-derived evidence are treated as untrusted prompt content.
- Never connect real organizational data until data-egress, access-control, retention, and approval policies are reviewed.


## Local tool-using agent

The `POST /api/agent/ask` endpoint adds a constrained local-agent flow:

1. The user question is treated as untrusted input.
2. With Ollama enabled, the local model may select one tool from the six-item allowlist; it cannot provide SQL or arbitrary function names.
3. The server validates the selected tool against the registry and supplies the date range from the request.
4. Fixed parameterized SQL runs against a read-only SQLite connection.
5. The deterministic SQL result and evidence are returned. The local model may explain the result but cannot change its numeric facts.
6. If local tool selection fails or returns an unknown tool, AION falls back to deterministic keyword routing. Unsupported questions receive no numeric answer.

Example request:

```json
{
  "question": "کدام منطقه بیشترین فروش را داشته؟",
  "start_date": "2026-01-01",
  "end_date": "2026-01-30"
}
```

The endpoint returns the selected tool, selection mode, deterministic data, evidence, and optional Persian explanation. It never accepts model-generated SQL, and it does not permit the model to write business data.

## Important limits

- The model is optional; the endpoint works with deterministic routing when disabled.
- The model runs only on the local loopback Ollama endpoint.
- No cloud API or paid inference service is used.
- This is a constrained tool-using assistant, not an autonomous production agent. Human approval and separate write controls are still required for future actions.
