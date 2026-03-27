.PHONY: help up down build logs shell-backend shell-db test lint pull-models setup

help:
	@echo ""
	@echo "DataMind AI — Dev Commands"
	@echo "─────────────────────────────────────────"
	@echo "  make setup        First-time setup (secrets + certs + pull models)"
	@echo "  make up           Start all services"
	@echo "  make down         Stop all services"
	@echo "  make build        Rebuild all images"
	@echo "  make logs         Tail all service logs"
	@echo "  make logs-be      Tail backend logs only"
	@echo "  make test         Run backend test suite"
	@echo "  make pull-models  Pull Ollama models"
	@echo "  make shell-be     Open shell in backend container"
	@echo "  make shell-db     Open psql in postgres container"
	@echo "  make health       Check service health"
	@echo ""

setup:
	@chmod +x scripts/setup-dev.sh && ./scripts/setup-dev.sh

up:
	docker compose up -d
	@echo "✓ Services running — open https://localhost"

down:
	docker compose down

build:
	docker compose build --parallel

logs:
	docker compose logs -f

logs-be:
	docker compose logs -f backend

logs-fe:
	docker compose logs -f frontend

test:
	docker compose exec backend pytest tests/ -v --tb=short

lint:
	docker compose exec backend ruff check .

pull-models:
	docker compose exec ollama ollama pull llama3.1:8b
	docker compose exec ollama ollama pull qwen2.5-coder:7b

shell-be:
	docker compose exec backend bash

shell-db:
	docker compose exec postgres psql -U datamind -d datamind

health:
	@./scripts/health-check.sh

reset-db:
	@echo "⚠️  This will delete all data. Press Ctrl+C to cancel, Enter to continue."
	@read confirm
	docker compose down -v
	docker compose up -d postgres
	@sleep 5
	docker compose up -d

# ── Phase 4: Monitoring ────────────────────────────────────────────
monitoring-up:
	docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up -d prometheus grafana
	@echo "✓ Monitoring at http://localhost:9090 (Prometheus) and http://localhost:3001 (Grafana)"

monitoring-down:
	docker compose -f docker-compose.yml -f docker-compose.monitoring.yml down prometheus grafana

# ── Phase 4: Kubernetes ───────────────────────────────────────────
k8s-deploy:
	./scripts/deploy-prod.sh

k8s-dry-run:
	./scripts/deploy-prod.sh --dry-run

k8s-status:
	kubectl get pods,svc,ing -n datamind

k8s-logs:
	kubectl logs -n datamind -l app.kubernetes.io/component=backend -f

helm-lint:
	helm lint helm/ -f helm/values.yaml

rotate-secrets:
	./scripts/rotate-secrets.sh
