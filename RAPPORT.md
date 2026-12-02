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
  - Voir l'image dans ../preuves/tp1a-refus-de-push-direct-sur-main.png ![tp1a-refus-de-push-direct-sur-main](preuves\tp1a-refus-de-push-direct-sur-main.png)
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


| Image de base                    | Taille      |
| -------------------------------- | ----------- |
| `python:3.12-slim` (multi-stage) | **194 MB**  |
| `python:3.12` (image complète)  | **1,62 GB** |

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


| Environnement | Protection                                                                        | Branches / tags autorisés |
| ------------- | --------------------------------------------------------------------------------- | -------------------------- |
| `recette`     | aucune                                                                            | `main` et tags `v*`        |
| `production`  | reviewer obligatoire :`atu0601` (mon binôme) + « Prevent self-review » activé | `main` et tags `v*`        |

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

> Légende : X = action à faire à la main - O = déjà fait

**Étape 8 – Release automatique**

L'idée : quand je pousse un tag `vX.Y.Z`, le pipeline construit l'image, la déploie en recette puis en production (après approbation), et **à la fin** il crée tout seul une release GitHub avec les notes de version. Plus besoin de rédiger la release à la main.

Ce que j'ai ajouté dans `cd.yml` (job `release`) :
- O `needs: deploy-production` : pas de release si la production a échoué. On ne publie que ce qui tourne vraiment.
- O `if: startsWith(github.ref, 'refs/tags/v')` : sur un simple push dans `main`, le job est ignoré. Il ne tourne que pour un tag de version.
- O `permissions: contents: write` : c'est le **seul** job qui a le droit d'écrire dans le dépôt (pour créer la release). Les autres restent en lecture.
- O `gh release create "$GITHUB_REF_NAME" --generate-notes --verify-tag` :
  - `--generate-notes` : GitHub écrit les notes à partir des PR fusionnées depuis la version précédente ;
  - `--verify-tag` : refuse de créer la release si le tag n'existe pas (évite une release « fantôme »).
- O PR #13 ouverte avec ce job.

Sous-étapes pour publier v1.1.0 :
1. O Attendre que la CI de la PR #13 passe, puis la fusionner.
2. O Se mettre à jour : `git switch main && git pull`
3. O Créer et pousser le tag :
   ```bash
   git tag -a v1.1.0 -m "Ajout du champ priorité"
   git push origin v1.1.0
   ```
4. X Dans Actions, suivre le run CD du tag : `image` → `deploy-recette` → attente d'approbation → faire approuver par mon binôme → `deploy-production` → `release`.
5. X Vérifier dans **Releases** que `v1.1.0` existe avec ses notes générées, et dans **Packages** que l'image `1.1.0` est publiée. Capture : `preuves/tp2c-etape8-release-v1.1.0.png` #afaire

**Pourquoi c'est un incrément mineur (1.0.0 → 1.1.0) ?**
SemVer = `MAJEUR.MINEUR.CORRECTIF`. La v1.1.0 ajoute le **champ priorité** (fait au jour 1) : c'est une **nouvelle fonctionnalité**, mais elle ne casse rien. Une tâche créée sans priorité reçoit une valeur par défaut, donc les clients qui utilisaient la 1.0.0 continuent de fonctionner sans rien changer.
- Si on avait cassé l'API (champ supprimé, format changé), ce serait un **majeur** (2.0.0).
- Si on avait juste corrigé un bug, ce serait un **correctif** (1.0.1).

**Étape 9 – Workflow de retour arrière** (`.github/workflows/rollback.yml`)

L'idée : si une version pose problème en production, on doit pouvoir remettre une ancienne version **en quelques clics**, sans reconstruire quoi que ce soit, puisque l'ancienne image existe déjà sur GHCR.

Comment il marche, étape par étape :
1. O **Lancement manuel** (`workflow_dispatch`) avec une entrée obligatoire `version` (ex : `1.0.0`).
2. O **Environnement `production`** : le retour arrière attend l'approbation du binôme, comme un déploiement normal. Revenir en arrière modifie la production, donc ça doit aussi être validé.
3. O **Permissions en lecture seule** (`contents: read`, `packages: read`) : on ne fait que tirer une image existante.
4. O **Vérification de la saisie** : la version doit ressembler à `X.Y.Z`. La valeur passe par `env:` et n'est pas collée dans le script, pour éviter qu'une saisie piégée (ex : `1.0.0; rm -rf /`) soit exécutée. Testé en local : `1.0.0` passe, `1.0` et la saisie piégée sont refusés.
5. O **`docker pull ghcr.io/<depot>:<version>`** : si l'image n'existe pas, le job échoue avec un message clair (`L'image … n'existe pas : retour arrière impossible`) et on ne touche pas à ce qui tourne. Testé en local avec `9.9.9` : `not found`.
6. O **Déploiement** avec le même `scripts/deploy.sh` que le déploiement normal.
7. O **Test de fumée** avec la version demandée : `/health` doit renvoyer exactement `1.0.0`.
8. O **Résumé** dans la page du run : image, version restaurée, qui a déclenché.

Sous-étapes à faire :
1. O Committer et pousser `rollback.yml` (il doit être sur `main` pour apparaître dans Actions, car un `workflow_dispatch` n'est visible que s'il est sur la branche par défaut) :
   ```bash
   git switch main && git pull
   git switch -c feat/rollback
   git add .github/workflows/rollback.yml
   git commit -m "feat: workflow de retour arrière"
   git push -u origin feat/rollback
   ```
   puis ouvrir la PR et la fusionner.
2. X Vérifier que **Actions › Rollback production** apparaît avec le bouton « Run workflow ».

**Étape 10 – Exercice d'incident**

Scénario : le support déclare la 1.1.0 défectueuse, il faut revenir à la 1.0.0 le plus vite possible.

Sous-étapes :
1. X Noter l'heure de la décision → **heure de décision : #afaire (hh:mm:ss)**
2. X Actions › **Rollback production** › **Run workflow** › `version` = `1.0.0` › Run.
3. X Faire approuver le run par mon binôme (environnement `production`). Capture de l'attente d'approbation : `preuves/tp2c-etape10-rollback-approbation.png` #afaire
4. X Attendre que le test de fumée passe (log : `Test de fumée OK (version 1.0.0)`) et noter l'heure → **heure du test réussi : #afaire (hh:mm:ss)**
5. X Capture du résumé « Retour arrière en production » : `preuves/tp2c-etape10-rollback-resume.png` #afaire

Résultat :

| Moment | Heure |
|---|---|
| Décision de revenir à la 1.0.0 | #afaire |
| Lancement du workflow | #afaire |
| Approbation | #afaire |
| Test de fumée réussi | #afaire |
| **Temps de restauration total** | **#afaire** |

Analyse (à ajuster avec mes vrais chiffres) : le rollback lui-même est rapide (tirer l'image, lancer le conteneur, tester : quelques secondes), parce que l'image 1.0.0 existe déjà et qu'on ne reconstruit rien. Ce qui prend le plus de temps, c'est **l'attente humaine** : trouver le binôme et qu'il approuve.

Deux idées pour réduire ce temps :
1. **Accélérer l'approbation** : mettre plusieurs reviewers possibles sur l'environnement `production` (une équipe d'astreinte plutôt qu'une seule personne) et les prévenir automatiquement (notification Slack/Teams quand un rollback attend). Le premier disponible valide.
2. **Retour arrière automatique** : si le test de fumée échoue juste après un déploiement en production, le pipeline redéploie tout seul la version précédente (qu'on connaît déjà par son digest). Plus besoin qu'un humain détecte le problème et lance le workflow.

Autres pistes possibles : garder l'image précédente déjà téléchargée sur le serveur (pas de `docker pull` à attendre), ou utiliser un déploiement *blue/green* où l'ancienne version tourne encore à côté et où revenir en arrière consiste juste à rebasculer le trafic.

### Difficultés rencontrées (Jour 2)

- **Message d'erreur `curl: (56) Connection reset by peer` dans le test de fumée.** Au début j'ai cru que le test avait échoué, alors que le run était vert. En fait, juste après `docker run`, l'application n'a pas fini de démarrer : le 1er `curl` échoue, puis le script réessaie 2 secondes plus tard et ça passe. Ce message faisait peur pour rien.
  - Correction dans `scripts/smoke-test.sh` : on cache l'erreur brute de `curl` (`-fs` au lieu de `-fsS`) et on affiche à la place `Tentative N/20 : l'application démarre, nouvel essai dans 2 s...`.
  - Le script affiche aussi la réponse de `/health` (`{"status":"ok","version":"..."}`) et échoue si le statut n'est pas `ok` ou si la version n'est pas la bonne. Avant, on ne voyait pas le « ok » dans les logs, donc on ne pouvait pas être sûr que le test avait vraiment vérifié quelque chose.
- **Pas de vrai serveur de recette / production.** Le déploiement se fait sur le runner GitHub et le conteneur disparaît à la fin du job : on teste que l'image démarre bien, pas un vrai environnement (voir l'étape 7).
- **Attente d'approbation de la production.** Le run est resté « Waiting » environ 25 minutes, le temps que mon binôme approuve. Ce n'est pas une panne, c'est le but de l'environnement protégé, mais ça rallonge le temps de livraison si le reviewer n'est pas disponible.
- **Captures d'écran pas renommées.** Plusieurs captures avaient un nom automatique (`Capture d'écran du …`). Je les ai renommées (`tp2b-…`) pour les retrouver facilement dans le rapport.

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
