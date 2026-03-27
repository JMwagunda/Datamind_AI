#!/bin/bash
# setup-dev.sh — One-shot dev environment setup for local machine
set -e

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; NC='\033[0m'
info()    { echo -e "${BLUE}[INFO]${NC} $1"; }
success() { echo -e "${GREEN}[OK]${NC} $1"; }
warn()    { echo -e "${YELLOW}[WARN]${NC} $1"; }
error()   { echo -e "${RED}[ERROR]${NC} $1"; exit 1; }

echo ""
echo -e "${BLUE}╔══════════════════════════════════════╗${NC}"
echo -e "${BLUE}║     DataMind AI — Dev Setup          ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════╝${NC}"
echo ""

# ── Prerequisites check
info "Checking prerequisites..."
command -v docker >/dev/null 2>&1 || error "Docker is required. Install from https://docs.docker.com/get-docker/"
command -v docker compose >/dev/null 2>&1 || error "Docker Compose v2 required"
success "Docker $(docker --version | cut -d' ' -f3 | tr -d ',')"

# ── Secrets
if [ -f .env ]; then
    warn ".env already exists — skipping secret generation"
else
    info "Generating secrets..."
    cp .env.example .env
    DB_PASS=$(openssl rand -hex 24)
    MINIO_PASS=$(openssl rand -hex 24)
    JWT_SECRET=$(openssl rand -hex 64)
    sed -i.bak "s|DB_PASSWORD=change_me_in_production|DB_PASSWORD=$DB_PASS|" .env
    sed -i.bak "s|MINIO_SECRET_KEY=change_me_in_production|MINIO_SECRET_KEY=$MINIO_PASS|" .env
    sed -i.bak "s|SECRET_KEY=change_me_in_production.*|SECRET_KEY=$JWT_SECRET|" .env
    rm -f .env.bak
    success "Secrets generated"
fi

# ── TLS Certificates (self-signed for dev)
if [ ! -f nginx/certs/cert.pem ]; then
    info "Generating self-signed TLS certificate..."
    mkdir -p nginx/certs
    openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
        -keyout nginx/certs/key.pem \
        -out nginx/certs/cert.pem \
        -subj "/CN=localhost/O=DataMind Dev/C=US" 2>/dev/null
    success "TLS certificate created (valid 365 days)"
fi

# ── Logs directory
mkdir -p logs
success "Logs directory ready"

# ── Build and start
info "Building Docker images (first run may take 3-5 minutes)..."
docker compose build --parallel
success "Images built"

info "Starting services..."
docker compose up -d
success "Services started"

# ── Wait for health
info "Waiting for services to be healthy..."
for i in $(seq 1 30); do
    if docker compose exec -T postgres pg_isready -U datamind -q 2>/dev/null; then
        success "PostgreSQL ready"
        break
    fi
    if [ $i -eq 30 ]; then error "PostgreSQL failed to start in 60s"; fi
    sleep 2
done

# ── Pull Ollama model
info "Pulling Ollama model (llama3.1:8b ~4.7GB — this may take a while on first run)..."
sleep 5
docker compose exec ollama ollama pull llama3.1:8b && success "llama3.1:8b downloaded" || warn "Model download failed — retry with: docker compose exec ollama ollama pull llama3.1:8b"

# ── Summary
echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║          DataMind AI is ready!                        ║${NC}"
echo -e "${GREEN}╠══════════════════════════════════════════════════════╣${NC}"
echo -e "${GREEN}║  App:       https://localhost                         ║${NC}"
echo -e "${GREEN}║  API Docs:  https://localhost/docs                    ║${NC}"
echo -e "${GREEN}║  MinIO UI:  http://localhost:9001                     ║${NC}"
echo -e "${GREEN}║  Admin:     admin@datamind.local / Admin1234!         ║${NC}"
echo -e "${GREEN}║                                                        ║${NC}"
echo -e "${GREEN}║  ⚠️  CHANGE THE DEFAULT ADMIN PASSWORD                ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════════════╝${NC}"
echo ""
echo "Useful commands:"
echo "  docker compose logs -f backend   # Watch backend logs"
echo "  docker compose logs -f ollama    # Watch Ollama logs"
echo "  docker compose down              # Stop everything"
echo "  docker compose ps                # Service status"
