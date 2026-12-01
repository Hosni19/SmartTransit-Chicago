# SmartTransit V2 — Big Data et IA dans le cloud

## Objectif
Analyser la fréquentation journalière des lignes de transport, regrouper les profils et estimer les montées/validations à partir du calendrier et des lignes. Prototype batch, sans streaming. Aucun résultat synthétique.

## Lancer dans Colab
Importer `SmartTransit_V2_Colab.ipynb`, activer le secret `MONGODB_URI` (mot de passe renouvelé), puis Exécution > Tout exécuter. Ne pas publier le secret. Autoriser la VM Colab dans Atlas, puis retirer l’autorisation temporaire après la soutenance. La base `smarttransit_v2` est créée automatiquement : ne pas confondre avec l’ancienne `smarttransit`.

## Sources et provenance
- STAR Rennes, [fréquentation agrégée](https://www.data.gouv.fr/datasets/donnees-de-frequentation-agregees-du-reseau-star-au-format-tableau), ODbL. Par ligne et jour, publication avec décalage M-2. Les cinq décimales sont prévues par le diffuseur.
- Secours explicite : [Chicago Transit Authority, City of Chicago](https://data.cityofchicago.org/Transportation/CTA-Ridership-Bus-Routes-Daily-Totals-by-Route/jyb9-n7fm), montées quotidiennes par ligne de bus. Année 2024, export par mois. Ne jamais présenter ces données comme celles de Rennes. Conditions de réutilisation : https://www.chicago.gov/city/en/narr/foia/data_disclaimer.html
- Le notebook essaie STAR, puis CTA en cas d'échec. `SOURCE="STAR Rennes"` interdit le secours. `SOURCE="CTA Chicago"` utilise directement Chicago. CSV local possible, provenance à confirmer par l'utilisateur.
- `source_manifest` enregistre source, URL(s), empreintes SHA256 et identifiant de lot.

## Architecture
Open Data → Python Requests → MongoDB Atlas (raw_frequentation) → normalisation → PySpark local → MongoDB Atlas (processed_frequentation) → Plotly, K-means et Random Forest → MongoDB Atlas (ml_clusters, ml_predictions, ml_metrics). Source manifest séparé. Compass : consulter les collections, filtrer par run_id. Atlas Free : nombre de nœuds à confirmer dans la console (configuration attendue 3). Spark local[2] signifie deux threads de calcul, pas deux serveurs.

## Modèles
K-means : moyenne, variabilité et ratio week-end/semaine standardisés ; silhouette si calculable. Les numéros de clusters sont arbitraires. Random Forest : séparation chronologique 80/20 ; MAE, RMSE, R² et baseline moyenne historique par ligne. Le test porte sur dates historiques non utilisées à l'entraînement, pas une preuve de performance en production. La fréquence de mise à jour du pipeline est batch manuel ; une automatisation mensuelle serait une extension.

## Limites
MongoDB Free est limité à 512 Mo. Les exports journaliers évitent de charger inutilement des millions de documents détaillés. Le prototype n'est pas un cluster Spark distribué. Les données brutes ne sont pas incluses : téléchargement au lancement, aucun accès réseau au moment de la préparation du ZIP. En cas d'échec des deux fournisseurs, le notebook s'arrête explicitement. Les performances réelles et le volume exact ne seront connus qu'après exécution. Le code a été contrôlé localement sans accès Atlas ni Internet ; il reste à valider dans Colab.

## Livrables
Notebook autonome, pipeline.py, présentation sans chiffres inventés. Après exécution : télécharger le ZIP de résultats généré, faire les captures Compass et Colab, publier sur GitHub sans secret ni données sous licence non vérifiée. Le README et les slides doivent mentionner la source effectivement utilisée.
