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
