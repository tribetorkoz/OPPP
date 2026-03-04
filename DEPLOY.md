# 🚀 DEE - Quick Deploy Guide

## Option 1: Deploy to Railway (Free - Recommended)

### Steps:

1. **Create Railway Account:**
   - Go to: https://railway.app
   - Sign up with GitHub

2. **Deploy in 30 seconds:**
   - Click "New Project"
   - Select "Deploy from GitHub repo"
   - Or use this button:
   
   [![Deploy on Railway](https://railway.app/button.svg)](https://railway.app/new/template?template=https://github.com/yourrepo/data-entropy-engine)

3. **Add Environment Variables:**
   ```
   DATABASE_URL=postgresql://user:pass@host:5432/dee
   QDRANT_URL=http://qdrant:6333
   REDIS_URL=redis://redis:6379
   OPENAI_API_KEY=sk-xxx
   JWT_SECRET=your-secret-key
   ```

4. **Your URL will be:** `https://your-project-name.railway.app`

---

## Option 2: Deploy to Render (Free)

1. Go to: https://render.com
2. Connect GitHub repository
3. Create "Web Service" for API
4. Add env vars
5. Get your URL

---

## Option 3: Local with ngrok (Quick Test)

```bash
# Install ngrok
winget install ngrok

# Start services
docker compose -f infrastructure/docker/docker-compose.yml up -d

# Expose API
ngrok http 8000

# Share the URL with others!
```

---

## Option 4: Use Cloud Databases + Railway (Easiest!)

### Step 1: Get Free Cloud Databases
- **PostgreSQL**: https://neon.tech (free)
- **Qdrant**: https://qdrant.cloud (free tier)
- **Redis**: https://upstash.com (free)

### Step 2: Deploy API Only to Railway

Create `railway.json`:
```json
{
  "$schema": "https://railway.app/railway.schema.json",
  "build": {
    "builder": "DOCKERFILE",
    "dockerfilePath": "apps/api/Dockerfile"
  },
  "deploy": {
    "numReplicas": 1,
    "restartPolicyType": "ON_FAILURE",
    "restartPolicyMaxRetries": 10
  }
}
```

### Step 3: Add Env Vars in Railway Dashboard:
```
DATABASE_URL=postgresql://... (from Neon)
QDRANT_URL=https://xxx.qdrant.cloud (from Qdrant Cloud)
REDIS_URL=redis://xxx.upstash.io (from Upstash)
OPENAI_API_KEY=sk-xxx
JWT_SECRET=generate-random-string
```

---

## 🎯 Quickest: Use This Template

I've prepared everything. Just:

1. Push code to GitHub
2. Deploy to Railway
3. Share URL!

---

## 📋 What Users Will See:

When they visit your URL, they'll get:
- ✅ Web Dashboard at `/`
- ✅ API Docs at `/docs`
- ✅ Register/Login
- ✅ Upload Documents
- ✅ Query with AI
- ✅ Knowledge Graph Visualization
