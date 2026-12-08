# INDUSTRIEL-9 — Présentation ENR

Prérequis : INDUSTRIEL-8 installé. Aucun changement aux partenaires, bases, missions ou retours existants.

L'archive terrain confirme les interfaces déjà utilisées de Skope et Kristalizer. Aucune interface de rendu général Wikipédia n'a été identifiée dans les 35 fichiers Python. Les fichiers de configuration et les ressources non Python ne sont pas couverts.

Le SDK des nouveaux ENR contient `reading_view.py`. Lire la vue préparée : `python -m encyk_v9.sdk read-prepared MISSION.zip --source SOURCE_ID`. Les marqueurs ⟦ENR-n⟧ désignent des références/commentaires préservés dans l'annexe calculée à partir de l'original. `read-annex MISSION.zip --source SOURCE_ID --annex-id n` restitue exactement le bloc, ses positions originales et celles de la vue. Sans --annex-id, restitue toutes les annexes. `locate-prepared MISSION.zip --source SOURCE_ID --quote CITATION` mappe une citation inchangée unique à son offset original ; --start indique un offset dans la vue. Les citations traversant un marqueur doivent être recherchées dans le texte original (`read`, `read-span`). Aucune modification du contrat de retour ENR/2. Les preuves restent les seuls extraits originaux. L'IA doit consulter les annexes pertinentes et déclarer les lacunes.

Vue conservatrice, pas un parseur complet : balisage ambigu détecté => original ; blocs littéraux reconnus protégés ; modèle de lecture optionnel et réversible. Le gain de volume de première lecture est mesuré sur les articles cycle 002. Il ne garantit pas une réduction des tokens ni une couverture complète. Le ZIP conserve l'intégralité des documents, sans seconde copie textuelle. La préparation est calculée localement ou par le SDK hors réseau.

Tests ciblés Linux : 64. Windows et qualification native de nouveaux faits locaux non encore établies.
