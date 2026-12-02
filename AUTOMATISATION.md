# Automatisation SmartTransit

Le workflow GitHub Actions déclenche un contrôle mensuel (le 1er à 07:17 UTC), ou sur demande via Run workflow. Il lit le lot historique 044b6b5c53af4edd dans smarttransit_chicago, vérifie les volumes, récupère les métriques et génère deux graphiques et un rapport téléchargeable. Il ne modifie aucune donnée, ne télécharge pas de nouvelles observations et ne réentraîne pas les modèles. L'écart brut connu est signalé sans masquer les autres contrôles.

## Installation
Copier `automatisation.py` et le dossier `.github` à la racine du dépôt. Dans MongoDB Atlas, créer un utilisateur avec le rôle read sur la seule base smarttransit_chicago. Dans GitHub : Settings → Secrets and variables → Actions → New repository secret, nom MONGODB_URI, valeur URI de cet utilisateur. Ne jamais committer cette URI. Le runner GitHub doit être autorisé à joindre Atlas ; préférer un runner avec IP fixe autorisée. Pour une démonstration temporaire, une règle réseau ouverte est moins sûre et doit être retirée ensuite. Ne pas utiliser un compte administrateur.

Commit et push : `git add automatisation.py .github/workflows/smarttransit.yml AUTOMATISATION.md`, `git commit -m "Automatisation des rapports"`, `git push origin main`. Puis Actions → SmartTransit - Rapport automatique → Run workflow. Les résultats se trouvent dans Summary et Artifacts. Le workflow planifié doit être sur la branche par défaut et la planification peut être retardée par GitHub.

## À dire à l'oral
Nous avons ajouté un workflow GitHub Actions pour automatiser la supervision de notre pipeline. Chaque mois, un serveur GitHub lance un script Python qui vérifie les documents dans MongoDB, récupère les métriques de Machine Learning et génère un rapport. L'intérêt est de détecter les écarts et de produire les graphiques sans ouvrir Colab. Le prochain objectif serait d'automatiser aussi l'ingestion des nouveaux mois et le réentraînement. Le workflow doit être exécuté et validé avant de le présenter comme opérationnel.
