# Soutenance — aide orale

1. SmartTransit analyse la fréquentation journalière des lignes. Je précise le réseau réellement utilisé : celui affiché dans SOURCE EFFECTIVE.
2. Requests récupère le CSV officiel. STAR : M-2 ; si indisponible, CTA Chicago 2024 par mois, sans mélange des sources.
3. MongoDB Atlas stocke les données brutes ; Compass permet de les consulter. La collection source_manifest conserve la provenance.
4. PySpark local sur la VM Colab normalise et agrège par ligne/jour. Atlas reçoit les données propres.
5. Plotly lit les résultats agrégés et les affiche.
6. K-means regroupe les lignes selon leurs profils. Random Forest estime la fréquentation sur des dates historiques tenues à l’écart de l’entraînement.
7. Montrer les volumes et métriques réellement calculés, sans inventer de chiffres.
8. Limites : cluster Spark local, capacité MongoDB Free, absence de météo et de streaming. Le nombre de nœuds Atlas est à confirmer.
