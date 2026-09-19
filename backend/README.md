# Backend — AI Concierge

FastAPI service. Scaffold created in Phase 2.

Planned layout:
```
backend/
├── app/
│   ├── main.py             FastAPI entry
│   ├── config.py           pydantic-settings
│   ├── db/                 SQLAlchemy models + session
│   ├── api/v1/             Route modules
│   ├── services/
│   │   ├── chat.py         Conversation orchestration
│   │   ├── rag.py          Retrieval pipeline
│   │   ├── recommendations.py
│   │   ├── properties.py
│   │   └── llm/
│   │       ├── provider.py     LLMProvider interface
│   │       ├── anthropic.py
│   │       └── openai.py
│   ├── middleware/         Auth, tenant, rate limit
│   ├── worker.py           Celery app
│   ├── tasks/              Celery tasks (embed_document, summarise_conversation)
│   └── prompts/            Versioned system prompts
├── alembic/                Migrations
├── tests/
├── pyproject.toml
└── Dockerfile
```

See [`../docs/architecture.md`](../docs/architecture.md) and [`../docs/database-design.md`](../docs/database-design.md).
