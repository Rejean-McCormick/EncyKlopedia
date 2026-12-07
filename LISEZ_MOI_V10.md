# EncyKlopedia V10 RC4 — dépôt complet

Assemblage du snapshot `znapshot_EncyKlopedia_12042155.zip` et de l’overlay RC4 (75 fichiers vérifiés). Aucun module V9 ni catalogue UNESCO modifié. Le fichier SNAPSHOT_INDEX.txt et le manifeste V9 restent historiques.

- Point d’entrée : `ENCYK_V10.py`.
- Station : `DEMARRER_ENCYK_V10.ps1 -Collection <chemin> -Config <config V10>`.
- Qualification : `QUALIFIER_ENCYK_V10.ps1 -Collection <chemin> -Config <config V10>`.
- Exemple de configuration : `docs/v10/config.v10.example.json`.
- Documentation : `docs/v10/SYSTEME_CIBLE.md`, `docs/v10/RC4_CUMULATIVE.md`, `docs/v10/QUALIFICATION_TERRAIN_V10.md`.

Ce dépôt contient le code, les tests, les références et les documents du snapshot. Il ne contient pas les dumps, les index, la collection privée, les dépôts partenaires ni les configurations locales absentes du snapshot. Conserver le dépôt précédent et ses données en sauvegarde. Ne pas exécuter les anciens installateurs V9 ni GitSink.bat pour installer V10. La qualification Windows reste à réaliser.


## Centre de production documentaire (RC4-POSTES-1)

Voir [la recette des dix postes et du mode bimodal](docs/v10/MISE_A_JOUR_POSTES_V1.md). Le contexte permanent RC4-CONTEXTE-1 reste requis pour les postes IA.
