# Data Entropy Engine (DEE)

<p align="center">
  <img src="https://via.placeholder.com/200x60?text=DEE" alt="DEE Logo" />
</p>

> *"From Chaos to Intelligence — Continuously"*

**Data Entropy Engine (DEE)** is an AI data infrastructure platform that transforms unstructured data into intelligent, continuously updating knowledge graphs for RAG systems.

## ✨ Features

- **Multi-Format Parsing** - PDF, DOCX, Excel, Email, HTML, Markdown
- **Semantic Chunking** - Intelligent document splitting with context preservation
- **Vector Search** - Qdrant-powered semantic search with hybrid (dense + sparse) indexing
- **Knowledge Graph** - Neo4j-powered entity relationships and reasoning
- **Temporal Freshness** - Automatic data aging detection with decay scoring
- **Contradiction Detection** - AI-powered conflict detection across documents
- **MCP Server** - One-click integration with Claude/Cursor
- **Real-time Sync** - Continuous data source synchronization
- **Enterprise Ready** - RBAC, SSO, SOC2 compliant architecture

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      CLIENT LAYER                          │
│   Web UI (Next.js)  │  SDKs (Python/TS)  │  API          │
└────────────────────────────┬────────────────────────────────┘
                            │
                    ┌───────▼────────┐
                    │  Kong Gateway  │
                    │ (Rate Limit,  │
                    │  Auth, Cache)  │
                    └───────┬────────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
   ┌────▼────┐        ┌────▼────┐        ┌────▼────┐
   │ Ingest  │        │  Query  │        │  Admin  │
   │ Service │        │ Service │        │ Service │
   └────┬────┘        └────┬────┘        └────┬────┘
        │                   │                   │
        └───────────────────┬───────────────────┘
                            │
                    ┌───────▼────────┐
                    │  Kafka Event   │
                    │      Bus       │
                    └───────┬────────┘
                            │
    ┌────────────────────────┼────────────────────────┐
    │                        │                        │
┌───▼────┐            ┌─────▼─────┐            ┌────▼─────┐
│Parser  │            │Enrichment │            │  Graph   │
│Workers │            │  Engine   │            │ Builder  │
└────────┘            └───────────┘            └──────────┘
                            │
    ┌────────────────────────┼────────────────────────┐
    │                        │                        │
┌───▼────┐            ┌─────▼─────┐            ┌────▼─────┐
│Qdrant  │            │ PostgreSQL │            │  Neo4j   │
│Vectors │            │  Metadata  │            │  Graph   │
└────────┘            └───────────┘            └──────────┘
```

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.12+
- Node.js 20+
- PostgreSQL, Redis, Qdrant, Neo4j (provided via Docker)

### Local Development

1. **Clone and start infrastructure:**
```bash
git clone https://github.com/yourorg/data-entropy-engine.git
cd data-entropy-engine
docker compose -f infrastructure/docker/docker-compose.yml up -d
```

2. **Start the API:**
```bash
cd apps/api
cp .env.example .env
# Edit .env with your settings
pip install -e .
uvicorn dee.main:app --reload
```

3. **Start the Worker:**
```bash
cd apps/worker
pip install -e .
celery -A dee.tasks.celery_app worker --loglevel=info
```

4. **Start the Web UI:**
```bash
cd apps/web
npm install
npm run dev
```

5. **Access:**
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Web UI: http://localhost:3000

### Production Deployment

#### Docker Compose

```bash
docker compose -f infrastructure/docker/docker-compose.prod.yml up -d
```

#### Kubernetes

```bash
kubectl apply -f infrastructure/kubernetes/
```

## 📖 Documentation

- [API Reference](docs/api/)
- [Architecture](docs/architecture/)
- [Deployment Guide](docs/deployment/)
- [Security](docs/security/)

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | Required |
| `QDRANT_URL` | Qdrant vector DB URL | http://localhost:6333 |
| `NEO4J_URL` | Neo4j graph DB URL | bolt://localhost:7687 |
| `REDIS_URL` | Redis URL | redis://localhost:6379 |
| `OPENAI_API_KEY` | OpenAI API key | Required for embeddings |
| `JWT_SECRET` | JWT signing secret | Required |
| `ENVIRONMENT` | Environment (dev/staging/production) | development |

## 🛡️ Security

- **Authentication**: JWT tokens + API keys
- **Authorization**: Role-based access control (RBAC)
- **Encryption**: TLS 1.3, encrypted secrets
- **Rate Limiting**: Per-endpoint limits
- **Audit Logging**: Full request logging
- **Security Scanning**: Automated vulnerability scanning

## 📊 Monitoring

- **Metrics**: Prometheus + Grafana
- **Logs**: Loki + Grafana
- **Traces**: OpenTelemetry
- **Alerting**: PagerDuty, Slack

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests: `pytest`
5. Submit a pull request

## 📝 License

MIT License - see [LICENSE](LICENSE) for details.

## 🙏 Acknowledgments

- [Qdrant](https://qdrant.tech/) - Vector database
- [Neo4j](https://neo4j.com/) - Graph database
- [LlamaIndex](https://www.llamaindex.ai/) - RAG framework
- [FastAPI](https://fastapi.tiangolo.com/) - Web framework
- [Next.js](https://nextjs.org/) - React framework
