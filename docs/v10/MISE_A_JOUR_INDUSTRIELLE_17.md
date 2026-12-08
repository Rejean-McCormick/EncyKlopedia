# RC4-INDUSTRIEL-17

Correctif de pertinence du contexte compact. Installer sur 16 uniquement.
Ne pas interrompre INDUSTRIEL-14 ni modifier ses partenaires. L'activation
reste explicite par ENCYK_HUMAN_COMPACT_CONTEXT=1 pour les nouvelles missions.
Ne pas régénérer les missions historiques : utiliser --mission en lecture seule.

ENR : seuls les sujets attestés sont utilisés en production. L'aperçu historique
utilise preparation.json, et ne devine pas les sujets manquants. Un ancien paquet
peut donc ne fournir aucune relation. MESH et ENR répartissent les relations
par tours et peuvent lire 12 partitions au maximum. Les limites peuvent encore
tronquer des groupes. Pas de classement sémantique complet ni de labels MESH.
Le contexte est de navigation, non une preuve indépendante.

Commande : python -B -m encyk_v10.human_compact_context --collection COLLECTION
--mission MISSION.zip --output NOUVEAU_JSON_HORS_COLLECTION

Tests : python -B -m unittest discover -s tests -p test_v10_industrial17.py -v
avec ENCYK_TEST_PARTNERS pointant vers les partenaires réels.
