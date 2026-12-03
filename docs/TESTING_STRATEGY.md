# Testing strategy

```bash
pip install -r requirements.txt
pytest
cd apps/web && npm test && npm run build
```

Unit tests cover passwords, leave days, skill merge, match scores, JD templates, chunking, agent routing, leave/regularization plans, and Qdrant unconfigured status.

Authorization is enforced in FastAPI `require()` and `principal.has()`. Domain APIs must be tested with more than one role before a workflow is marked complete.

End-to-end Docker checks: gateway `/health`, login, `POST /api/v1/agents/execute`, leave request, interview schedule, offer create, knowledge query.
