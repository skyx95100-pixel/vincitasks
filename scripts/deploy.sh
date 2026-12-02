#!/usr/bin/env bash
set -euo pipefail
ENV_NAME="$1"; IMAGE="$2"
echo "Déploiement de ${IMAGE} sur ${ENV_NAME}"
docker rm -f "vincitasks-${ENV_NAME}" >/dev/null 2>&1 || true
# Les secrets sont passés au conteneur par leur NOM seulement (-e NOM, sans =valeur) :
# Docker reprend la valeur depuis l'environnement du job (bloc env: du workflow),
# donc elle n'apparaît ni dans la commande ni dans les logs.
docker run -d --name "vincitasks-${ENV_NAME}" -p 8000:8000 \
  -e SECRET_KEY \
  -e STORAGE_ACCESS_KEY_ID \
  -e STORAGE_SECRET_ACCESS_KEY \
  "${IMAGE}"
