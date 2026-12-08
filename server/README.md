# Baitlock API

FastAPI backend with SQLAlchemy, Alembic, URL classification, rule-based transaction screening, and optional Ollama/Groq integration.

See the repository [setup, model assets, and deployment guide](../README.md). From this directory, copy `.env.example` to `.env`, configure private secrets, then run:

```bash
uv sync --frozen
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API reference is served at `http://localhost:8000/docs`. Run isolated checks with `uv run pytest -q tests`. Retain the shipped model, model card, reputation list, migrations, and dataset sample; production also requires a trusted model signature and `MODEL_HMAC_KEY`.
