# Rapport de TP – CI/CD M1

Nom(s) : PAGEOT Nicolas
Dépôt : https://github.com/skyx95100-pixel/vincitasks
Groupe 3 : Nicolas P; Nicolas C; Antoine

## Jour 1 – Contrôle des changements et premier pipeline
- Règles de protection choisies et justification :
  - Restrict deletions et Block force pushes : Car on ne veux pas pouvoir modifier la branche 'main' directement, on doist faire ceci par pull request (merge request sur gitlab)
  - Require a pull request before merging : 1 approbation : je l'ai laisser a 0 pour cette matinée car étant solo, je pourrais pas auto-approuver mon propre code, en équipe il est important de mettre au moin un approval.
  - Dismiss stale pull request approvals when new commits are pushed : #afaire
  - Require review from Code Owners : comme dis plus haut, pas activer sur cette exercice car TP1A effectuer en solo. donc pas de review
  - Require conversation resolution before merging : #afaire
  - Liste de contournement (bypass list) : on dois laisser sa vide, car meme le propriétaire du répo par sécuriter ne dois pas pouvoir bypasser les rules
  - .github/CODEOWNERS : permet de 
  - .github/pull_request_template.md
- Preuve du refus de push direct (capture) :
  - Voir l'image dans ../preuves/tp1a-refus-de-push-direct-sur-main.png ![tp1a-refus-de-push-direct-sur-main]("..\preuves\tp1a-refus-de-push-direct-sur-main.png")
- Durée du pipeline avant / après cache : 
    - Durée totale de la pipeline : 11s
    - Durée d'installation de pip install : 3s
- Difficultés rencontrées : j'ai mis du temps avant de tilter qu'il fallais activer le "Enforcement status"

## Jour 2 – Build, versionnement et déploiement continu

### TP 2A – Construire et publier l'image

**Étape 1 – Le Dockerfile** (fichier `Dockerfile` + `.dockerignore`)
- Multi-stage : une 1re étape `build` installe les dépendances dans `/install`, l'image finale ne copie que ce dossier. On n'embarque pas les outils d'installation, donc l'image est plus légère.
- Image de base `python:3.12-slim` (la version allégée de Python).
- L'application tourne avec un utilisateur non root (UID 10001) : si quelqu'un exploite une faille, il n'a pas les droits root dans le conteneur.
- Serveur `gunicorn` sur le port 8000.
- `APP_VERSION` est un argument de build recopié dans une variable d'environnement du même nom (c'est ce que `/health` renvoie).
- La base SQLite est écrite dans `/tmp` (`VINCITASKS_DB=/tmp/vincitasks.db`), car l'utilisateur non root ne peut pas écrire partout.
- Un `HEALTHCHECK` appelle `/health`.
- Dans le Dockerfile, `requirements.txt` est copié et installé **avant** le code : si on change juste le code, Docker réutilise les couches en cache.
- `.dockerignore` exclut `.git`, `.venv`, `tests`, `*.db` (et d'autres fichiers inutiles dans l'image).

**Étape 2 – Test en local**
- Build avec `--build-arg APP_VERSION=0.0.1-local`, puis `docker run` et `curl http://localhost:8000/health`.
- Résultat obtenu : `{"status":"ok","version":"0.0.1-local"}` (la version du build est bien renvoyée).
- Capture : ![tp2a-etape2-healthcheck](preuves/tp2a-etape2-healthcheck.png)
- Comparaison des tailles (`docker images`) :

| Image de base | Taille |
|---|---|
| `python:3.12-slim` (multi-stage) | **194 MB** |
| `python:3.12` (image complète) | **1,62 GB** |

  L'image slim est environ 8 fois plus petite : elle se télécharge plus vite, se déploie plus vite et contient moins de choses attaquables.

**Étape 3 – Publier l'image depuis le pipeline** (`.github/workflows/cd.yml`)
- Se déclenche sur un push dans `main` et sur les tags `v*.*.*`.
- Le job `image` a seulement les permissions `contents: read` et `packages: write` (le minimum).
- Étapes : Buildx, connexion à `ghcr.io` avec le `GITHUB_TOKEN` (aucun secret à écrire en clair), calcul des tags avec `docker/metadata-action` (`sha` + `semver`), puis build et push avec `docker/build-push-action`, en passant `APP_VERSION`.
- Le cache de build est activé (`cache-from: type=gha` et `cache-to: type=gha,mode=max`).
- Fusion faite via une PR (la CI est passée).

**Étape 4 – Première version**
- Tag Git `v1.0.0` poussé. Dans GitHub › Packages › `vincitasks`, on voit les tags `1.0.0`, `sha-531eff7` et `latest`. Le package est en **public**.
- Capture : ![tp2a-etapelast-tag](preuves/tp2a-etapelast-tag.png)
- Digest de l'image 1.0.0 :
  `sha256:ff31968c05b2c545684d5470f5384db674a3fe81c238d77995f910f16cd93c80`
- **Tag vs digest** : un tag (`1.0.0`, `latest`) est une étiquette qu'on peut déplacer : quelqu'un peut repousser une autre image avec le même tag. Un digest est l'empreinte (sha256) du contenu exact de l'image : si le contenu change, le digest change, donc il désigne toujours la même image.

### TP 2B – Déploiement continu en recette et en production

**Étape 5 – Les environnements** (Settings › Environments)

| Environnement | Protection | Branches / tags autorisés |
|---|---|---|
| `recette` | aucune | `main` et tags `v*` |
| `production` | reviewer obligatoire : `atu0601` (mon binôme) + « Prevent self-review » activé | `main` et tags `v*` |

- « Prevent self-review » : celui qui lance le déploiement ne peut pas l'approuver lui-même, il faut une 2e personne.
- Capture : ![tp2b-etape5-environnements](preuves/tp2b-etape5-environnements.png)

**Étape 6 – Les jobs de déploiement**
- `.gitattributes` avec `*.sh text eol=lf` : sans ça, sous Windows les scripts passent en CRLF et plantent sur le runner Linux.
- `scripts/deploy.sh` : supprime l'ancien conteneur puis lance le nouveau (`docker run`) sur le port 8000.
- `scripts/smoke-test.sh` : appelle `/health` jusqu'à 20 fois (toutes les 2 s) et vérifie que la **version** renvoyée est celle attendue.
- Le job `image` expose 2 sorties : la `version` et la référence immuable `ghcr.io/<depot>@<digest>`.
- `deploy-recette` (`needs: image`, `environment: recette`, `packages: read`) : connexion à GHCR, déploiement **par digest**, test de fumée.
- `deploy-production` (`needs: [image, deploy-recette]`, `environment: production`) : pareil, puis écrit un résumé (image, version, commit, auteur) dans `$GITHUB_STEP_SUMMARY`.
- Le déploiement se fait sur le runner GitHub (pas de vrai serveur dans ce TP).

**Étape 7 – Dérouler le processus complet** (PR #10 fusionnée, run CD n°3)
- `image` (30 s) → `deploy-recette` (18 s, automatique) → `deploy-production` **en attente d'approbation**.
- Le run est resté « Waiting » environ 25 minutes : c'est le temps d'attendre l'approbation, pas un déploiement lent.
- `atu0601` a approuvé, puis `deploy-production` s'est exécuté en 11 s (test de fumée réussi).
- **Limite du TP : pas de vrai serveur.** Les « environnements » recette et production sont simulés : le conteneur est lancé sur le runner GitHub, puis il disparaît à la fin du job. Le test de fumée vérifie donc que l'image démarre et répond avec la bonne version, mais il ne teste pas un vrai serveur de recette ou de production (réseau, données, configuration réels).
- **Le 1er `curl` échoue, puis le test réussit.** Dans les logs on voit `curl: (56) Recv failure: Connection reset by peer` : le conteneur vient d'être lancé et gunicorn n'écoute pas encore. Le script réessaie 2 secondes plus tard (jusqu'à 20 fois) et `/health` renvoie la bonne version (`sha-f9cf3a1`). Le test de fumée est donc bien passé.
- Capture de l'attente d'approbation : ![tp2b-etape7-attente-approbation](preuves/tp2b-etape7-attente-approbation.png)
- Capture juste après l'approbation (production en cours) : ![tp2b-etape7-production-en-cours](preuves/tp2b-etape7-production-en-cours.png)
- Capture du résumé de déploiement : #afaire (ouvrir le run terminé et capturer l'encart « Déploiement en production »).

### TP 2C – Release versionnée et retour arrière
- Étape 8 (release automatique + v1.1.0 et justification du mineur) : #afaire
- Étape 9 (workflow `rollback.yml`) : #afaire
- Étape 10 (exercice d'incident, temps de restauration et 2 idées pour le réduire) : #afaire

### Difficultés rencontrées (Jour 2)
- #à compléter



## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
