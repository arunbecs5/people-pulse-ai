# Local deployment

1. Copy `.env.example` to `.env` and replace the secrets if the machine is shared.
2. Start the stack. Core always starts platform-service and people-service (so attendance and leave are available). Add a profile for hiring or delivery:

```bash
docker compose --profile hiring up --build
```

Other groups: `--profile other`, or `--profile all`.

3. Open `http://localhost:5173`. The API gateway is `http://localhost:8080`.
4. Load demo people and module records, then sign in:

```bash
python database/seed/seed_demo.py
```

The bootstrap admin is `admin@peoplepulse.local` / `ChangeMeNow!123`. Additional role logins are listed in the root README. All demo accounts use that same password. The identity service creates the bootstrap super admin on startup when `ADMIN_PASSWORD` is set.
5. Pull local models before expecting live LLM output:

```bash
docker compose exec ollama ollama pull gemma3:4b
docker compose exec ollama ollama pull nomic-embed-text
```

Until those models exist, set `LLM_PROVIDER=mock` to receive labeled templates. The API reports Ollama reachability at `GET /api/v1/ai/provider`. Mock mode does not claim a model wrote the text.

Optional fictional rows are in `database/seed/demo.sql`. Apply them only in a local database:

```bash
docker compose exec -T postgres psql -U peoplepulse -d peoplepulse < database/seed/demo.sql
```

Frontend hot reload without the web container:

```bash
cd apps/web
npm install
npm run dev
```

The Vite server proxies `/api` to `http://localhost:8080`.

## Kubernetes

`infrastructure/helm/peoplepulse` creates a Deployment and Service per process, an ingress, and an autoscaler for the gateway. Create the secret `peoplepulse-secrets` with `database-url` and `jwt-secret` before installing. The chart does not contain those values.

```bash
helm upgrade --install peoplepulse infrastructure/helm/peoplepulse
```

Images must be published to the registry in `values.yaml`. Probes use `/health` and `/ready`.

## What is not bundled

- ClamAV runs only when `CLAMAV_HOST` is set. Otherwise uploads are stored with `scan_status=skipped`.
- OCR needs `pytesseract` and Pillow, which are optional and not installed in the default image. Sparse PDFs record that OCR was unavailable.
- Email, calendar, payroll, and biometric vendors are configuration rows. Attendance import is the supported inbound API. There is no live SMTP sender.
- Embeddings are stored when Ollama returns 768-dimension vectors. Otherwise knowledge search uses full text and says so.
