@echo off
REM DEE One-Command Startup Script for Windows

echo.
echo ========================================
echo   Data Entropy Engine - Quick Start
echo ========================================
echo.

cd /d "%~dp0"

echo [1/3] Starting infrastructure services...
docker compose -f infrastructure\docker\docker-compose.yml up -d

echo.
echo [2/3] Waiting for services...
timeout /t 15 /nobreak >nul

echo.
echo [3/3] Checking services...
curl -s http://localhost:6333/health >nul 2>&1 && echo    [OK] Qdrant: http://localhost:6333
curl -s http://localhost:5432 >nul 2>&1 && echo    [OK] PostgreSQL: localhost:5432
curl -s http://localhost:7474 >nul 2>&1 && echo    [OK] Neo4j: http://localhost:7474
curl -s http://localhost:6379 >nul 2>&1 && echo    [OK] Redis: localhost:6379

echo.
echo ========================================
echo   All services started!
echo ========================================
echo.
echo   API:        http://localhost:8000
echo   API Docs:   http://localhost:8000/docs
echo   Qdrant:     http://localhost:6333/dashboard
echo   Neo4j:      http://localhost:7474
echo   MinIO:      http://localhost:9000
echo.
echo ========================================
echo   Next Steps:
echo ========================================
echo.
echo   1. Open new terminal
echo   2. Run: cd apps\api
echo   3. Run: pip install -e .
echo   4. Run: uvicorn dee.main:app --reload
echo.
echo   OR use Docker only:
echo   docker compose -f infrastructure\docker\docker-compose.prod.yml up -d
echo.
pause
