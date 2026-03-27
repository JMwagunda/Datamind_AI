#!/bin/bash
# ============================================================
#  DataMind AI — One-Shot Setup Script
#  Run this once on a fresh server to get everything running
# ============================================================

set -euo pipefail

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; NC='\033[0m'

step() { echo -e "\n${BLUE}[$(date +%H:%M:%S)]${NC} ${GREEN}$1${NC}"; }
warn() { echo -e "${YELLOW}⚠  $1${NC}"; }
err()  { echo -e "${RED}✗  $1${NC}"; exit 1; }

echo -e "${BLUE}"
echo "  ██████╗  █████╗ ████████╗ █████╗     ███╗   ███╗██╗███╗   ██╗██████╗ "
echo "  ██╔══██╗██╔══██╗╚══██╔══╝██╔══██╗    ████╗ ████║██║████╗  ██║██╔══██╗"
echo "  ██║  ██║███████║   ██║   ███████║    ██╔████╔██║██║██╔██╗ ██║██║  ██║"
echo "  ██║  ██║██╔══██║   ██║   ██╔══██║    ██║╚██╔╝██║██║██║╚██╗██║██║  ██║"
echo "  ██████╔╝██║  ██║   ██║   ██║  ██║    ██║ ╚═╝ ██║██║██║ ╚████║██████╔╝"
echo -e "${NC}"
echo "  Local AI Data Analyst Platform — Setup v1.0"
echo "  ================================================"

# ── Prerequisites check ──────────────────────────────────────
step "[1/7] Checking prerequisites..."
command -v docker >/dev/null 2>&1 || err "Docker not found. Install at https://docs.docker.com/get-docker/"
command -v docker compose >/dev/null 2>&1 || err "Docker Compose v2 not found"
command -v openssl >/dev/null 2>&1 || err "openssl not found"

DOCKER_VERSION=$(docker --version | grep -oP '\d+\.\d+' | head -1)
echo "  ✓ Docker $DOCKER_VERSION"
echo "  ✓ Docker Compose"

# ── Environment Setup ─────────────────────────────────────────
step "[2/7] Setting up environment..."
if [ ! -f .env ]; then
    echo "  Generating .env from template..."
    cp .env.example .env

    # Generate cryptographically strong secrets
    JWT_SECRET=$(openssl rand -hex 64)
    DB_PASS=$(openssl rand -hex 32)
    MINIO_PASS=$(openssl rand -hex 32)

    # Replace placeholders
    sed -i "s/CHANGE_ME_generate_with_openssl_rand_hex_64/$JWT_SECRET/" .env
    sed -i "s/CHANGE_ME_generate_with_openssl_rand_hex_32/$DB_PASS/g" .env
    MINIO_KEY=$(openssl rand -hex 16)
    sed -i "s/MINIO_ACCESS_KEY=datamind-admin/MINIO_ACCESS_KEY=datamind-$MINIO_KEY/" .env

    echo "  ✓ .env created with secure random secrets"
else
    warn ".env already exists — skipping generation"
fi

# ── TLS Certificate ───────────────────────────────────────────
step "[3/7] Generating TLS certificate..."
mkdir -p nginx/certs

if [ ! -f nginx/certs/cert.pem ]; then
    openssl req -x509 -nodes -days 365 -newkey rsa:4096 \
        -keyout nginx/certs/key.pem \
        -out nginx/certs/cert.pem \
        -subj "/CN=datamind.local/O=DataMind AI/C=US" \
        -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" 2>/dev/null
    echo "  ✓ Self-signed TLS certificate created (valid 1 year)"
    warn "  For production: replace with Let's Encrypt or your org's certificate"
else
    warn "TLS certificate already exists — skipping"
fi

# ── Create scratch directories ────────────────────────────────
step "[4/7] Creating required directories..."
mkdir -p logs
sudo mkdir -p /tmp/datamind-scratch 2>/dev/null || mkdir -p /tmp/datamind-scratch
chmod 777 /tmp/datamind-scratch
echo "  ✓ Directories ready"

# ── Build & Start Services ────────────────────────────────────
step "[5/7] Building and starting services..."
docker compose pull --ignore-pull-failures 2>/dev/null || true
docker compose build --parallel
docker compose up -d

echo "  Waiting for services to become healthy..."
sleep 20

# Check health
HEALTHY=true
for service in postgres minio; do
    STATUS=$(docker compose ps --format json 2>/dev/null | python3 -c "
import json, sys
for line in sys.stdin:
    try:
        d = json.loads(line)
        if d.get('Service') == '$service':
            print(d.get('Health', 'unknown'))
    except: pass
" 2>/dev/null || echo "unknown")
    echo "  $service: $STATUS"
done

# ── Pull Ollama Models ─────────────────────────────────────────
step "[6/7] Pulling AI models (may take 10-20 minutes on first run)..."
echo "  Note: Models are ~4-8GB each. Progress shown below."

OLLAMA_HEALTHY=false
for i in $(seq 1 30); do
    if docker compose exec -T ollama curl -sf http://localhost:11434/api/tags >/dev/null 2>&1; then
        OLLAMA_HEALTHY=true
        break
    fi
    echo -n "."
    sleep 3
done
echo ""

if [ "$OLLAMA_HEALTHY" = true ]; then
    # Source .env to get model preferences
    source .env 2>/dev/null || true
    PRIMARY=${OLLAMA_PRIMARY_MODEL:-llama3.1:8b}
    CODE=${OLLAMA_CODE_MODEL:-qwen2.5-coder:7b}

    echo "  Pulling primary model: $PRIMARY"
    docker compose exec -T ollama ollama pull $PRIMARY

    echo "  Pulling code model: $CODE"
    docker compose exec -T ollama ollama pull $CODE

    echo "  ✓ Models downloaded"
else
    warn "Ollama not ready yet. Run manually: docker compose exec ollama ollama pull llama3.1:8b"
fi

# ── Initialize Database ───────────────────────────────────────
step "[7/7] Initializing database..."
sleep 5  # Extra wait for backend to be fully up

DB_READY=false
for i in $(seq 1 20); do
    if docker compose exec -T backend curl -sf http://localhost:8000/health >/dev/null 2>&1; then
        DB_READY=true
        break
    fi
    sleep 3
done

if [ "$DB_READY" = true ]; then
    # Create initial admin user
    ADMIN_PASS=$(openssl rand -hex 12)
    docker compose exec -T backend python3 -c "
import asyncio
from core.database import init_db, AsyncSessionLocal
from core.security import hash_password
from models.user import User

async def create_admin():
    await init_db()
    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        result = await db.execute(select(User).where(User.email == 'admin@datamind.local'))
        if not result.scalar_one_or_none():
            admin = User(
                email='admin@datamind.local',
                full_name='DataMind Admin',
                hashed_password=hash_password('$ADMIN_PASS'),
                role='admin',
            )
            db.add(admin)
            await db.commit()
            print('Admin created')
        else:
            print('Admin already exists')

asyncio.run(create_admin())
" 2>/dev/null

    echo "  ✓ Database initialized"
    echo ""
    echo -e "${GREEN}=====================================================${NC}"
    echo -e "${GREEN}  ✓  DataMind AI is running!${NC}"
    echo -e "${GREEN}=====================================================${NC}"
    echo ""
    echo "  🌐  URL:      https://localhost"
    echo "  👤  Admin:    admin@datamind.local"
    echo "  🔑  Password: $ADMIN_PASS"
    echo ""
    echo "  ⚠  Save the admin password above — it won't be shown again!"
    echo ""
    echo "  Useful commands:"
    echo "    docker compose logs -f backend    # Backend logs"
    echo "    docker compose logs -f ollama     # AI model logs"
    echo "    docker compose down               # Stop all services"
    echo "    docker compose up -d              # Start all services"
    echo ""
else
    warn "Backend not fully ready. Check logs: docker compose logs backend"
    echo ""
    echo -e "${YELLOW}Services are starting. Check status with:${NC}"
    echo "    docker compose ps"
fi
