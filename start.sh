#!/bin/bash
# DEE One-Command Startup Script

set -e

echo "🚀 Starting Data Entropy Engine..."

# Navigate to project directory
cd "$(dirname "$0")"

# Start infrastructure
echo "📦 Starting infrastructure (PostgreSQL, Redis, Qdrant, Neo4j, Kafka, MinIO)..."
docker compose -f infrastructure/docker/docker-compose.yml up -d

# Wait for services
echo "⏳ Waiting for services to be ready..."
sleep 10

# Check services
echo "✅ Checking services..."
curl -s http://localhost:6333/health > /dev/null && echo "✓ Qdrant ready" || echo "✗ Qdrant not ready"
curl -s http://localhost:5432 > /dev/null && echo "✓ PostgreSQL ready" || echo "✗ PostgreSQL not ready"

echo ""
echo "🎉 DEE is starting!"
echo ""
echo "📱 Access points:"
echo "   API:        http://localhost:8000"
echo "   API Docs:   http://localhost:8000/docs"
echo "   Qdrant:    http://localhost:6333/dashboard"
echo "   Neo4j:     http://localhost:7474"
echo "   MinIO:     http://localhost:9000"
echo ""
echo "⚠️  Next steps:"
echo "   1. Install dependencies: pip install -r apps/api/pyproject.toml"
echo "   2. Run API: cd apps/api && uvicorn dee.main:app --reload"
echo "   3. Run Worker: cd apps/worker && celery -A dee.tasks.celery_app worker"
echo "   4. Run Web: cd apps/web && npm install && npm run dev"
