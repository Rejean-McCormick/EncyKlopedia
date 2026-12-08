# INDUSTRIEL-5

Prérequis : INDUSTRIEL-4 installé, Station arrêtée. Installer `python -B apply_update.py --repo <repo>`. Aucune écriture dans la collection ni chez les partenaires lors de l’installation.

Nouvelles fenêtres ENR seulement : remplissage contigu jusqu’à 80 500 mots si la source suivante tient dans le budget ; cap d’articles épinglé conservé, cap corpus 100 Mio, article surdimensionné isolé. Le contexte et les fichiers additionnels restent soumis au contrôle ZIP de 128 Mio. Aucun texte supprimé.

`ENCYK_V10.py --collection <collection> enr-workload --mission-id <ENR-ID> [--mission-id <ENR-ID>] [--historical-article-cap 10] --output <nouveau fichier>` : audit des paquets existants. L’option historique est une hypothèse explicite de simulation, pas un changement de campagne. Les fenêtres discontinues et manuelles ne sont pas regroupées. Le rapport ne mesure pas les tokens ni la qualité d’extraction.

Tests : `python -B -m unittest discover -s tests -p "test_v10_industrial*.py" -v`. Voir registre et résultats.
