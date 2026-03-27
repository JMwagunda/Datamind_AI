#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────
# DataMind AI — Production Deploy Script
# Deploys to Kubernetes via Helm. Runs a pre-flight checklist
# before touching any resources.
# Usage: ./scripts/deploy-prod.sh [--dry-run] [--values my-values.yml]
# ─────────────────────────────────────────────────────────────────
set -euo pipefail

RELEASE="datamind"
NAMESPACE="datamind"
CHART_DIR="./helm"
VALUES_FILE="./helm/values.yaml"
DRY_RUN=false

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'

ok()   { echo -e "${GREEN}✓${NC} $*"; }
warn() { echo -e "${YELLOW}⚠${NC} $*"; }
fail() { echo -e "${RED}✗${NC} $*"; exit 1; }
info() { echo -e "  $*"; }

# Parse args
while [[ $# -gt 0 ]]; do
  case $1 in
    --dry-run) DRY_RUN=true ;;
    --values)  VALUES_FILE="$2"; shift ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
  shift
done

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  DataMind AI — Production Deploy"
echo "  Release:   $RELEASE"
echo "  Namespace: $NAMESPACE"
echo "  Chart:     $CHART_DIR"
echo "  Dry-run:   $DRY_RUN"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# ── Pre-flight checks ─────────────────────────────────────────────
echo "▸ Running pre-flight checks..."

# kubectl available
command -v kubectl &>/dev/null || fail "kubectl not found in PATH"
ok "kubectl available"

# Helm available
command -v helm &>/dev/null || fail "helm not found in PATH"
ok "helm available ($(helm version --short 2>/dev/null | head -1))"

# Cluster reachable
kubectl cluster-info &>/dev/null || fail "Cannot reach Kubernetes cluster — check your kubeconfig"
CLUSTER=$(kubectl config current-context)
ok "Cluster reachable: $CLUSTER"

# Confirm production deploy
if [[ "$DRY_RUN" == "false" ]]; then
  echo ""
  warn "You are about to deploy to PRODUCTION cluster: $CLUSTER"
  read -rp "  Type 'deploy' to confirm: " CONFIRM
  [[ "$CONFIRM" == "deploy" ]] || fail "Deploy cancelled"
  echo ""
fi

# Secrets exist
kubectl get secret datamind-secrets -n "$NAMESPACE" &>/dev/null || {
  warn "Secret 'datamind-secrets' not found. Creating from required env vars..."
  echo "  Required: JWT_SECRET_KEY, DB_PASSWORD, MINIO_SECRET_KEY, DATABASE_URL"
  echo ""
  echo "  Create with:"
  echo "  kubectl create secret generic datamind-secrets \\"
  echo "    --from-literal=JWT_SECRET_KEY=\$(openssl rand -hex 32) \\"
  echo "    --from-literal=DB_PASSWORD=\$(openssl rand -base64 24) \\"
  echo "    --from-literal=MINIO_SECRET_KEY=\$(openssl rand -base64 24) \\"
  echo "    --from-literal=DATABASE_URL='postgresql+asyncpg://datamind:PASSWORD@datamind-postgresql:5432/datamind' \\"
  echo "    -n $NAMESPACE"
  fail "Create the secret first, then re-run this script"
}
ok "Secret 'datamind-secrets' found"

# Values file exists
[[ -f "$VALUES_FILE" ]] || fail "Values file not found: $VALUES_FILE"
ok "Values file found"

# Grafana password set
GRAFANA_PW=$(helm show values "$CHART_DIR" | grep 'adminPassword' | head -1 | awk '{print $2}')
[[ -n "$GRAFANA_PW" ]] || warn "Grafana adminPassword not set in values — set with --set monitoring.grafana.adminPassword=..."

# Namespace
kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f - &>/dev/null
ok "Namespace '$NAMESPACE' ready"

# ── Helm lint ─────────────────────────────────────────────────────
echo ""
echo "▸ Linting Helm chart..."
helm lint "$CHART_DIR" -f "$VALUES_FILE" || fail "Helm lint failed"
ok "Helm chart valid"

# ── Diff (if helm-diff plugin installed) ─────────────────────────
if helm plugin list 2>/dev/null | grep -q diff; then
  echo ""
  echo "▸ Showing diff vs current release..."
  helm diff upgrade "$RELEASE" "$CHART_DIR" \
    --namespace "$NAMESPACE" \
    -f "$VALUES_FILE" \
    2>/dev/null || true
fi

# ── Deploy ────────────────────────────────────────────────────────
echo ""
echo "▸ Deploying..."

HELM_ARGS=(
  upgrade --install "$RELEASE" "$CHART_DIR"
  --namespace "$NAMESPACE"
  --create-namespace
  -f "$VALUES_FILE"
  --atomic                   # Roll back automatically on failure
  --timeout 10m
  --history-max 5
  --wait
)

if [[ "$DRY_RUN" == "true" ]]; then
  HELM_ARGS+=(--dry-run)
  warn "DRY RUN — no changes will be applied"
fi

helm "${HELM_ARGS[@]}"

# ── Post-deploy verification ──────────────────────────────────────
if [[ "$DRY_RUN" == "false" ]]; then
  echo ""
  echo "▸ Verifying rollout..."

  kubectl rollout status deployment/"$RELEASE-datamind-ai-backend" -n "$NAMESPACE" --timeout=5m
  ok "Backend deployment healthy"

  kubectl rollout status deployment/"$RELEASE-datamind-ai-frontend" -n "$NAMESPACE" --timeout=2m
  ok "Frontend deployment healthy"

  echo ""
  echo "▸ Health check..."
  BACKEND_POD=$(kubectl get pod -n "$NAMESPACE" -l app.kubernetes.io/component=backend -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
  if [[ -n "$BACKEND_POD" ]]; then
    HEALTH=$(kubectl exec -n "$NAMESPACE" "$BACKEND_POD" -- curl -sf http://localhost:8000/healthz 2>/dev/null || echo '{"status":"unknown"}')
    STATUS=$(echo "$HEALTH" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('status','unknown'))" 2>/dev/null || echo "unknown")
    if [[ "$STATUS" == "ok" ]]; then
      ok "Backend health: OK"
    else
      warn "Backend health: $STATUS"
    fi
  fi

  echo ""
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
  echo -e "  ${GREEN}Deploy successful!${NC}"
  echo "  Pods:"
  kubectl get pods -n "$NAMESPACE" --no-headers | awk '{printf "    %-50s %s\n", $1, $3}'
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
fi
