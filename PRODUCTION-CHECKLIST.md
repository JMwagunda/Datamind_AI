# DataMind AI — Production Hardening Checklist

Work through this before going live. Check each item (`[x]`) as you complete it.

---

## 🔑 Secrets & Credentials

- [ ] **Change default admin password** — `admin@datamind.local / Admin1234!` is the default. Log in and change it immediately.
- [ ] **Rotate JWT secret** — generate a fresh 256-bit key: `openssl rand -hex 32`
- [ ] **Rotate MinIO credentials** — replace default `minioadmin`
- [ ] **Rotate database password** — update both the DB and `DATABASE_URL`
- [ ] **Store secrets in a vault** — use HashiCorp Vault, AWS Secrets Manager, or k8s Secrets (encrypted at rest)
- [ ] **Never commit `.env` to git** — `.env` is in `.gitignore`; verify with `git check-ignore .env`
- [ ] **Set Grafana admin password** — change default `changeme` in `docker-compose.monitoring.yml` or Helm values

---

## 🌐 Network & TLS

- [ ] **TLS on all endpoints** — nginx is configured for HTTPS; verify cert renewal (Let's Encrypt / internal CA)
- [ ] **HSTS header** — `Strict-Transport-Security` is set in `nginx.conf`
- [ ] **Restrict /metrics** — Prometheus scrape endpoint should not be internet-accessible; use firewall rules or nginx `allow/deny` by IP
- [ ] **Restrict MinIO console** — port 9001 should not be exposed publicly; admin-only internal access
- [ ] **Restrict Ollama** — port 11434 should not be exposed publicly; backend-only access
- [ ] **Review CORS origins** — set `ALLOWED_ORIGINS` to your exact frontend domain, not `*`
- [ ] **Firewall rules** — only ports 80 and 443 should be exposed; all others firewalled

---

## 🔐 Authentication & Authorization

- [ ] **Disable registration if not needed** — or add email domain allowlist
- [ ] **Review role assignments** — ensure no analyst/viewer accounts have admin role
- [ ] **JWT expiry** — default is 60 minutes access / 7 days refresh; adjust to your policy
- [ ] **Brute force protection** — rate limiter is configured (10 attempts / 60s per IP on `/auth/login`)
- [ ] **Monitor failed logins** — set up alert on `datamind_auth_attempts_total{outcome="failure"}` > threshold

---

## 📊 Observability

- [ ] **Prometheus scraping** — verify `datamind_http_requests_total` metric appears in Prometheus UI
- [ ] **Grafana dashboards** — import `monitoring/grafana/dashboards/datamind-overview.json`
- [ ] **Alert rules** — review `monitoring/prometheus/rules/alerts.yml` and connect an Alertmanager
- [ ] **Log aggregation** — ship structured JSON logs to Loki / Elasticsearch / CloudWatch
- [ ] **Uptime monitoring** — external ping on `/healthz` every 1 minute
- [ ] **Error tracking** — consider Sentry for capturing unhandled exceptions

---

## 🐳 Container Security

- [ ] **Non-root user** — backend Dockerfile runs as uid 1000 (verify: `docker run ... id`)
- [ ] **Read-only root filesystem** — enabled in Helm values for frontend
- [ ] **No privileged containers** — verify: `kubectl get pods -o json | jq '.items[].spec.containers[].securityContext.privileged'`
- [ ] **Image scanning** — Trivy scan runs in CI; review the report
- [ ] **Minimal base images** — backend uses `python:3.11-slim`; no unnecessary tools
- [ ] **Pin image tags** — avoid `latest` in production; use `sha256:...` digests or version tags

---

## 💾 Data & Backups

- [ ] **PostgreSQL backups** — configure daily `pg_dump` with 30-day retention
- [ ] **MinIO backups** — replicate to a second bucket or off-site storage
- [ ] **Backup restore drill** — test restoring from backup at least quarterly
- [ ] **Dataset retention policy** — configure auto-deletion of old datasets (if needed for privacy)
- [ ] **Encryption at rest** — enable disk encryption on the host or use encrypted PVCs

---

## ⚡ Performance

- [ ] **Database indexes** — run `ANALYZE` after initial data load; review slow query log
- [ ] **Connection pooling** — SQLAlchemy pool is configured; tune `pool_size` and `max_overflow` for your load
- [ ] **MinIO storage class** — use SSD-backed storage for low-latency dataset access
- [ ] **Ollama GPU** — enable GPU in Helm values (`ollama.gpu.enabled: true`) if GPU nodes available; 4-10x speedup
- [ ] **Backend workers** — set `WORKERS` env var to match CPU count (`nproc`)
- [ ] **Frontend caching** — static assets have `Cache-Control: immutable, max-age=1y` headers via nginx

---

## 🔄 Operations

- [ ] **Helm values in git** — store your production `values-prod.yml` in a private repo
- [ ] **CI/CD secrets** — add `GITHUB_TOKEN` and registry credentials to GitHub Actions secrets
- [ ] **Rollback plan** — `helm rollback datamind 1` will roll back to previous release
- [ ] **Ollama model warm-up** — pre-pull models before first request: `make pull-models`
- [ ] **Log rotation** — configure Docker log driver with max size/files to prevent disk fill
- [ ] **Disk space monitoring** — alert when disk usage > 80% (models + datasets can be large)
- [ ] **Secret rotation schedule** — rotate JWT and MinIO secrets every 90 days: `./scripts/rotate-secrets.sh`

---

## ✅ Go-Live Validation

Run through this sequence the day of launch:

```bash
# 1. Health check all services
./scripts/health-check.sh

# 2. Verify metrics are flowing
curl -s http://localhost/metrics | grep datamind_http_requests

# 3. Test login flow
curl -X POST https://your-domain.com/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@datamind.local","password":"<your_new_password>"}'

# 4. Upload a test dataset
# (Use the UI at https://your-domain.com)

# 5. Run a test analysis end-to-end
# (Use the UI)

# 6. Verify report generated and downloadable

# 7. Check audit log captured all actions
# Admin panel → Audit Logs

# 8. Verify Grafana dashboard shows live data
# http://localhost:3001 → DataMind AI → Overview

# 9. Trigger a test alert (temporarily lower threshold in rules/alerts.yml)

# 10. Sign off
echo "DataMind AI is live ✓"
```

---

*Last updated: Phase 4 production hardening*
