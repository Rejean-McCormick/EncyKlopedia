# EncyKlopedia — Référence de production V8.15.2

**Édition du 1er décembre 2026 · Acquisition privée · Campagne UNESCO**

Cette référence décrit la distribution autonome V8.15.2 et ses décisions de conception. Elle est installable dans le dépôt source et dans la Station. Elle ne signifie pas que le code V8.15.2 a été porté dans le dépôt V32.2, ni que l'overlay fonctionnel a déjà été appliqué sur Windows.

| Lire | Usage |
|---|---|
| [01 — Architecture et frontières](01_ARCHITECTURE.md) | Identités, composants, responsabilités |
| [02 — Acquisition et empreinte](02_ACQUISITION.md) | Alignement des IA, SEL/ENR, collisions, rétroaction |
| [03 — Human Mesh](03_HUMAN_MESH.md) | Voisinages, relations, limites de consolidation |
| [04 — Exploitation de la Station](04_STATION.md) | Lancement, bibliothèque, postes, campagnes |
| [05 — NOISE multibranche](05_NOISE.md) | Calibration, simulation, activation, reprise |
| [06 — Résilience et maintenance](06_RESILIENCE.md) | Registre, sauvegardes, incident, rétablissement |
| [07 — Démonstration UNESCO](07_UNESCO.md) | Les dix branches et parcours cibles |
| [08 — Passation IA et feuille de route](08_PASSATION_IA.md) | Décisions stables et chantiers restant à faire |
| [09 — Sources et preuves](09_SOURCES.md) | Overlays, snapshot et portée des vérifications |

**Priorité de lecture :** ce guide prévaut sur les anciennes instructions opérationnelles V8 pour la Station V8.15.2. Le code et les contrats propriétaires effectivement installés prévalent sur toute description. L'architecture multilingue du dépôt et les contrats des autres composants restent des références distinctes ; les documents historiques ne sont pas supprimés.

Ne jamais utiliser l'ancien `OUVRIR_ENCYK_V8.cmd` comme commande de reprise d'une production existante. Le lanceur de reprise est `D:\EncyKlopedia_Launcher\Launch_EncyKlopedia.cmd`.
