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

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
