#!/usr/bin/env bash
set -euo pipefail
EXPECTED="$1"
for i in $(seq 1 20); do
  if BODY=$(curl -fsS http://localhost:8000/health); then
    echo "Réponse de /health : $BODY"
    echo "$BODY" | grep -q "\"status\":\"ok\"" || { echo "Statut /health différent de ok"; exit 1; }
    echo "$BODY" | grep -q "\"version\":\"${EXPECTED}\"" && { echo "Test de fumée OK (version ${EXPECTED})"; exit 0; }
    echo "Version inattendue (attendue : ${EXPECTED})"; exit 1
  fi
  sleep 2
done
echo "L'application ne répond pas"; exit 1
