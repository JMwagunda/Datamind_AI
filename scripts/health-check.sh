#!/bin/bash
# Quick health check for all DataMind AI services
BASE=${1:-"http://localhost:8000"}

echo "=== DataMind AI Health Check ==="
echo ""

check() {
    STATUS=$(curl -s -o /dev/null -w "%{http_code}" "$1" 2>/dev/null)
    if [ "$STATUS" = "$2" ]; then
        echo "✓ $3 [$STATUS]"
    else
        echo "✗ $3 [expected $2, got $STATUS]"
    fi
}

check "$BASE/api/admin/health"  "200" "API Health Endpoint"
check "$BASE/"                  "200" "API Root"
check "http://localhost:9001"   "200" "MinIO Console"
check "http://localhost:11434"  "200" "Ollama"

echo ""
echo "Full health details:"
curl -s "$BASE/api/admin/health" | python3 -m json.tool 2>/dev/null || echo "(API not reachable)"
