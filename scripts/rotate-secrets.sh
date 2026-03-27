#!/usr/bin/env bash
# DataMind AI — Secret Rotation Script
# Generates new secrets and updates the Kubernetes secret without downtime.
# Pods are rolling-restarted after the secret is updated.
set -euo pipefail

NAMESPACE="${NAMESPACE:-datamind}"
SECRET_NAME="datamind-secrets"

echo "▸ Rotating DataMind secrets in namespace: $NAMESPACE"

NEW_JWT=$(openssl rand -hex 32)
NEW_MINIO=$(openssl rand -base64 32 | tr -d '=+/' | head -c 32)

kubectl create secret generic "$SECRET_NAME" \
  --from-literal=JWT_SECRET_KEY="$NEW_JWT" \
  --from-literal=MINIO_SECRET_KEY="$NEW_MINIO" \
  --namespace="$NAMESPACE" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "✓ Secrets updated"

# Rolling restart backend pods to pick up new secrets
kubectl rollout restart deployment/datamind-datamind-ai-backend -n "$NAMESPACE"
echo "✓ Backend rolling restart triggered"

echo ""
echo "⚠  Note: Active sessions using the old JWT will be invalidated."
echo "   Users will need to log in again after the restart completes."
