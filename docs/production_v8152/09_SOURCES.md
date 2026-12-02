# Sources et portée des preuves

Sources locales consultées le 1er décembre 2026 (session de conception) : snapshot du dépôt, notices et manifestes des overlays, code de campagne, NOISE et Mesh, SDK et accueil de bibliothèque. Les SHA ci-dessous identifient les archives effectivement disponibles ; ils ne prouvent pas leur installation sur Windows.

| Archive | SHA-256 |
|---|---|
| `znapshot_EncyKlopedia_12011915.zip` | `cfccd8f8e67b63daed1d3e6f968c3ebaddca2e6bdbc52f8b8eec2e97b7f7f790` |
| `ENCYK_V89_RESILIENCE.zip` | `8129167ca79dfe51e6ca8b1b8b47fd7474685e397485b0f1e7525c257d59221c` |
| `ENCYK_V812_BIBLIOTHEQUE.zip` | `d0e17c7846ea58c0c969c717e588658265f13f95a5f8db138714e0d022537b03` |
| `ENCYK_V8131_STABILITE.zip` | `ded2ed89a6e10213dd28315621230756447b6612713a65285f61f8bd7fdf2002` |
| `ENCYK_V814_EMPREINTE_DOCUMENTAIRE.zip` | `add346c3940116304d0c8e3008532df02dd3739a48dbd97e196a12c2c33139fb` |
| `ENCYK_V815_HUMAN_MESH_DISTRIBUE.zip` | `1981bfa86d1998c5e8b004eaf8f2f63810d8167db73e1ac09a27d2f28a443128` |
| `ENCYK_V8151_CAMPAGNE_UNESCO.zip` | `ff1f02ad3c340dfff34b29bfcaf153e17ac76617bcc9e9ee06be21ecce3d950b` |
| `ENCYK_V8152_NOISE_MULTIBRANCHE.zip` | `b4d9b707d9ae8c374f6077d93d88faa01e8c51ba90f70b040ea9cd2bd7a4d581` |
| `ENCYK_V8152_CUMULATIF_UNESCO_NOISE.zip` | `54fb4053c0533feeb6fecc788c5d36da8006e5924e8b704af9615139fd51309c` |

## Repères vérifiables

- Snapshot : `README.md`, `AGENTS.md`, `MISE_A_JOUR_V32_2.md`, `docs/ARCHITECTURE.md`. Le dépôt décrit le noyau V32.2 et non la distribution autonome V8.15.2.
- V8.9 et V8.13.1 : notices de résilience et de stabilité ; les limites de la file et la distinction C:/D: restent applicables.
- V8.14 : `LISEZ_MOI.md`, SDK_README et contrat compact ; V8.15 : `human_mesh_v815.py`, `SDK_README.md`, `distribution_v815.py` et notice.
- V8.15.1 : `campaign_scope_v8151.py` et notice ; V8.15.2 : `noise_campaign_v8152.py`, `noise_campaign_v8152.js` et notice ; cumulatif : manifeste et installateur.

## Historique des validations déclarées par les livraisons

| Livraison | Tests rapportés par la notice | Limites |
|---|---|---|
| V8.14 | 57 ciblés, rejeu de 30 missions historiques et 12 710 faits | Suite élargie non achevée, fixture absente |
| V8.15 | 119 ciblés | Données fictives, pas de registre réel Windows |
| V8.15.1 | 139 exécutés sans échec d’assertion (9 nouveaux inclus) | Deux classes d’intégration non démarrées |
| V8.15.2 | 131 exécutions ciblées (9 nouveaux scénarios) | Pas de test sur les dix corpus Windows |
| Cumulatif | Prévol, installation, restauration, réinstallation | Pas de rejeu complet des suites fonctionnelles |

Ces chiffres historiques sont ceux des notices : ils ne sont pas additionnables, ni présentés comme des tests rejoués pour cette mise à jour documentaire. Le registre réel, la version installée, les performances et la disponibilité des projections n’ont pas été vérifiés ici. La présente livraison ne contient aucun moteur, aucune donnée documentaire de production et aucun nouveau contrat natif.
