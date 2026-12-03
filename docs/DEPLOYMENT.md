# Deployment

Local:

```bash
copy .env.example .env
docker compose --profile hiring up --build -d
python database/seed/seed_demo.py
```

App http://localhost:5173 — gateway http://localhost:8080.

`LLM_PROVIDER=mock` is labeled templates. Pull Gemma/nomic yourself; Compose does not download models at startup.

Helm: `infrastructure/helm/peoplepulse`. Create secret `peoplepulse-secrets`. Chart has no production passwords.

See `docs/deployment/local.md`.
