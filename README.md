# SmartTransit Chicago

**Projet M2 IA & Big Data — Sup de Vinci | Hosni Hamdi**

Analyse de la fréquentation quotidienne des lignes de bus de Chicago à partir de données publiques réelles, avec stockage cloud, traitement PySpark, visualisation et deux modèles de machine learning.

## Résultats de l'exécution

| Indicateur | Valeur |
|---|---:|
| Période | 01/01/2015 – 31/12/2024 |
| Observations extraites et traitées | 419 890 |
| Documents bruts effectivement stockés | 292 000 |
| Documents traités stockés et relus | 419 890 |
| Lignes analysées par K-means | 139 |
| Groupes | 3 |
| Observations de test Random Forest | 83 630 |
| MAE | 985,06 trajets par ligne et jour |
| RMSE | 1 574,30 |
| R² | 0,8244 |
| MAE de référence | 1 135,27 |
| Silhouette | 0,5295 |

Random Forest réduit la MAE de référence d'environ 13,23 %. Le modèle surestime toutefois régulièrement la fréquentation agrégée sur la période de test. R² n'est pas un taux de prédictions exactes.

## Source et extraction

[City of Chicago / CTA — Bus Routes Daily Totals by Route](https://data.cityofchicago.org/Transportation/CTA-Ridership-Bus-Routes-Daily-Totals-by-Route/jyb9-n7fm). API CSV : `https://data.cityofchicago.org/resource/jyb9-n7fm.csv`.

Le réseau STAR de Rennes a été abandonné suite aux erreurs HTTP 429. La source finale est exclusivement CTA Chicago, sans données synthétiques. Extraction batch manuelle par année et mois (120 exports mensuels), avec filtrage des dates, limite de 50 000 lignes par requête et contrôle du volume. Les URL et empreintes SHA-256 sont conservées dans `provenance.json`. La granularité est journalière ; aucun streaming ni planificateur automatique n'est déployé.

| Champ source | Signification |
|---|---|
| route | Identifiant de ligne de bus |
| date | Date de service |
| daytype | W : semaine ; A : samedi ; U : dimanche ou jour férié |
| rides | Nombre de trajets/montées, pas de personnes uniques |

## Architecture

```mermaid
flowchart TD
  A[API CTA Chicago] --> B[Python Requests / Colab]
  B --> C[(Atlas : raw_frequentation)]
  B --> D[Standardisation Pandas / Parquet]
  D --> E[PySpark local : nettoyage et agrégation]
  E --> F[(Atlas : processed_frequentation)]
  F --> G[Relecture PyMongo]
  G --> H[Plotly]
  G --> I[K-means et Random Forest]
  I --> J[(Atlas : résultats ML)]
  H --> K[HTML / CSV / JSON]
  I --> K
```

Lors de l'exécution observée, le stockage brut est partiel : le traitement a utilisé les 419 890 lignes en mémoire, et non une relecture brute complète. Les visualisations et modèles exploitent les données traitées relues depuis Atlas.

- **Cloud** : MongoDB Atlas Free, AWS Paris (eu-west-3), replica set de 3 nœuds, MongoDB 8.0.39 ; capacité affichée 512 Mo. Compass sert à consulter la base, pas à l'héberger.
- **Calcul** : Google Colab, PySpark en mode local (`local[2]` demandé), 8 partitions de redistribution ; Parquet évite la conversion Python ligne par ligne. Ce n'est pas un cluster Spark distribué.
- **Base** : `smarttransit_chicago`. Collections : `raw_frequentation` (292 000), `processed_frequentation` (419 890), `ml_clusters` (139 profils), `ml_predictions` (83 630), `ml_metrics` (1). Comptages filtrés par lot `run_id`. Les anciens essais ne sont pas utilisés.

## Traitement et analyse

Standardiser les champs en `date`, `line_id`, `line`, `type`, `ridership` ; écrire un fichier Parquet intermédiaire ; lire avec Spark, convertir les dates, retirer les valeurs manquantes sur les champs essentiels et les fréquentations négatives, puis agréger par date et ligne. Réinsérer les résultats dans Atlas et les relire. Aucun enregistrement n'a été perdu entre extraction et traitement dans cette exécution.

Plotly montre une baisse progressive avant 2020, une rupture brutale en 2020 (compatible avec la pandémie), puis une reprise jusqu'en 2024. La ligne 79 est en tête des trajets cumulés. Ces observations descriptives ne démontrent pas une causalité.

## Machine learning

**K-means** : standardisation des trois variables (moyenne quotidienne, écart-type, ratio week-end/semaine), 3 groupes, graine 42. Le graphique projette deux variables ; le ratio est également utilisé par le modèle. Le score silhouette de 0,5295 suggère une séparation modérée. Les identifiants de groupe ne sont pas des rangs.

**Random Forest Regressor** : 60 arbres, minimum 3 observations par feuille, graine 42 ; encodage one-hot de la ligne et du type, variables calendrier (jour de semaine, mois, week-end). Séparation chronologique par dates : apprentissage 2015–2022, test 2023–2024 (336 260 / 83 630 observations). Référence : moyenne historique par ligne calculée sur l'entraînement. Le test évalue des dates historiques réservées, pas une prévision opérationnelle future. Les jours fériés, la rupture COVID et les changements de service ne sont pas explicitement modélisés.

## Reproduire sur Google Colab

1. Importer le notebook final téléchargé après les corrections de la session (`SmartTransit_Chicago.ipynb`).
2. Créer un utilisateur Atlas limité à la base, configurer l'accès réseau et enregistrer l'URI dans le secret Colab `MONGODB_URI` (activer l'accès au notebook). Ne jamais mettre le secret dans le code ou GitHub.
3. Vérifier `SOURCE="CTA Chicago"`, `CLOUD=True`, `DB_NAME="smarttransit_chicago"` et la boucle `range(2015, 2025)`.
4. Exécuter dans l'ordre : dépendances, fonctions, extraction/stockage brut, traitement Parquet/Spark, stockage et relecture traités, visualisation, ML, exports.
5. Vérifier les comptages par `run_id` dans Atlas. Ne pas relancer l'extraction pendant une démonstration : préférer les sorties sauvegardées.

Les scripts de la V2 initiale ne reflètent pas forcément les corrections Colab ; le notebook final est la référence. Dépendances : pandas, requests, pymongo, pyspark 4.0, pyarrow, plotly, scikit-learn.

## Livrables attendus dans le dépôt

- `SmartTransit_Chicago.ipynb` : notebook final corrigé et sauvegardé.
- `README.md` : documentation.
- `Presentation_SmartTransit_Chicago.pptx` : soutenance.
- `outputs_reels/` : graphiques HTML et résultats JSON/CSV exportés (à copier depuis Colab).
- `docs/` : captures de la démonstration et architecture.

Ne pas commiter les identifiants, fichiers `.env` ou exports contenant des secrets. GitHub limite les fichiers individuels à 100 Mio ; vérifier les tailles et les [conditions de réutilisation des données](https://www.chicago.gov/city/en/narr/foia/data_disclaimer.html) avant publication.

## Limites et perspectives

- Stockage brut incomplet : 127 890 documents manquants dans Atlas ; les données traitées sont complètes. Reprise idempotente et contrôle de complétude à prévoir.
- Calcul Spark local : passage à un cluster distribué possible, non réalisé.
- Prédictions sensibles aux changements de fréquentation ; intégrer jours fériés, tendances récentes et variables exogènes, puis réévaluer chronologiquement.
- Automatiser les mises à jour mensuelles et contrôler les doublons, la qualité et les performances.
