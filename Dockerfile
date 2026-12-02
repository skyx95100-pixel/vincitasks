# Étape 1 : build
# On installe les dépendances dans /install (pas dans le système)
# Step 1, on utilise l'image python:3.12-slim pour du build. Step 2, on copie le requirement. Step 3, on installe les dépendances 
FROM python:3.12-slim AS build
COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

# Étape 2 : image finale
# on utilise juste une même image python
FROM python:3.12-slim

# Argument de build, recopié dans une variable d'environnement du même nom
# Step 1) on définis pour le moment a la mano l'app verison. 
# Step 2) on le set en variable d'env
# Step 3) on set ou ce trouve la db temporaire à des fin de test (pour db.py)
# Step 4) on désactive le bytecode Python : PYTHONDONTWRITEBYTECODE=1 empêche Python
#         de générer les fichiers .pyc / dossiers __pycache__ au lancement. Ils sont
#         inutiles dans un conteneur (éphémère, jetable) et alourdissent l'image
# Step 5) on désactive le buffer de sortie : PYTHONUNBUFFERED=1 envoie les print/logs
#         directement sur stdout/stderr, donc visibles tout de suite dans `docker logs`
ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION \
    VINCITASKS_DB=/tmp/vincitasks.db \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# On ne récupère que les dépendances installées à l'étape 1
COPY --from=build /install /usr/local

# Mises à jour de sécurité des paquets Debian de l'image de base.
# L'image python:3.12-slim n'est pas reconstruite à chaque correctif Debian :
# sans cette ligne, on livrerait des paquets vulnérables déjà corrigés
# (ex : libzstd1, CVE-2026-124851, trouvée par Trivy au TP3B).
# On supprime ensuite les listes apt pour ne pas alourdir l'image.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Utilisateur non root avec l'UID 10001
# Setp 1, on ajoute l'user. Step 2, on ce met en tant que appuser avec son uid ou nom
RUN useradd --uid 10001 --no-create-home appuser
USER 10001

# Le code de l'application
# Step 1) ajout du directory ou va fonctionner l'app
# Step 2) copie du contenu de l'app dans le working drectory
# Step 3) on copie le point d'entrée qu'est wsgi.py mais pas dans app directory
# Step 4) on expose sont port (8000)
WORKDIR /app
COPY app ./app
COPY wsgi.py .

EXPOSE 8000

# on execute aussi gunicorn pour ouvrir le serveur web avec un healthcheck
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["gunicorn", "-b", "0.0.0.0:8000", "wsgi:app"]
