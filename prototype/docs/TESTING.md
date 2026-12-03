# Testing

```bash
pip install -r requirements.txt
pytest
cd apps/web && npm test && npm run build
```

Unit tests cover passwords, leave days, skill merge, match scores, JD templates, chunking, migration versions, skill-gap ranks, and summary labeling.

Deterministic AI tests use `LLM_PROVIDER=mock`. Live Ollama tests are optional and skipped when the daemon is down.

Docker Compose health: `GET /health` on the gateway and nginx `/` on the web container.
