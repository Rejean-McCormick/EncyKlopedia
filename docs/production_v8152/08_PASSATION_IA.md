# Passation à une IA de développement

Lire d'abord l'[index](00_INDEX.md), puis les sections adaptées à la tâche. Cette page sert à la maintenance et à la conception, pas à ajouter des contraintes aux dix IA productrices.

## Décisions stables

- 88 branches UNESCO + Human Mesh transversal ; acquisition distribuée, campagne UNESCO de dix branches, NOISE indépendant.
- Premier chantier : acquisition riche, sourcée, additive. La connaissance existante n'est pas réécrite lors d'une collision certaine. Les conflits et ambiguïtés sont conservés pour une maturation distincte.
- Autonomie V8.14, charge cible 70 000 mots, mesures calculées localement, pas de quotas ni de durée imposée.
- Registre privé C: ; admission canonique, écriture dans les Kristals UNESCO et publication fermées. Les contrats propriétaires prévalent.
- Pas de nouvelle sollicitation humaine pour les contrôles mécaniques. Ne pas convertir chaque problème observé en une nouvelle prescription de prompt. Mesurer le rendement réel et tirer parti des rétroactions existantes.
- Les agents de maintenance doivent inspecter le code de la Station réellement installé ou reconstruire à partir des overlays et vérifier les SHA ; le snapshot du dépôt V32.2 n'est pas celui de la Station.

## Carte des modules de la Station

| Fonction | Fichiers principaux |
|---|---|
| Préparation/import | `code_v8/encyk_v32/pipeline.py`, `validation_v85.py`, `sql.py` |
| Prompt et SDK | `prompt_v83.py`, `encyk_tools.py`, `SDK_README.md` dans le même répertoire |
| Densité, capacité, stabilité | `density_v82.py`, `capacity_v84.py`, `performance_v8131.py`, `resilience_v89.py` |
| Mesh | `human_mesh_v815.py`, `semantic_v813.py`, `noise_v86.py` |
| Station | `station/station_v32_adaptateur.py`, `poste_v30_adapte_v32.html`, `station_v30_adaptee_v32.js` |
| Distribution et campagne | `station/distribution_v815.py`, `campaign_scope_v8151.py`, `identification_retours_v8.py` |
| NOISE multibranche | `station/noise_campaign_v8152.py`, `noise_campaign_v8152.js`, `noise_station_v86.py` |
| Bibliothèque | `station/bibliotheque_v812/` et le compilateur de contexte |

Les noms courts après la première entrée d'une ligne se rapportent au même répertoire ; vérifier les signatures effectives avant modification. Ne pas faire de scan du dump complet pour une recherche indexable.

## Feuille de route, non implémentée par cette documentation

| Chantier | Intention |
|---|---|
| Observation V8.15.2 | Rendement par manipulation, diversité, recouvrement interlots, temps local, relations Mesh ; données Windows à mesurer |
| Mémoire documentaire | Améliorer le voisinage pertinent et les index reconstructibles sans enrichissement arbitraire |
| Découverte inverse Mesh | Explorer contributions/œuvres ; préserver la sélection thématique et les routes alternatives |
| Maturation différée | Rapprochement intersources, identités et ambiguïtés, contradictions, qualification et provenance |
| Admission | Vérifier les contrats natifs et la procédure de promotion via les outils propriétaires ; aucun déblocage implicite |
| Projections | Choisir et qualifier les parcours UNESCO, réaliser les contenus via Spek/SemantiK et les interfaces UCKK/Konstellation |
| Synchronisation du dépôt | Portage et qualification explicites de la distribution autonome ; la présente livraison ne porte pas le code |

Pour tout overlay : prévol avant écriture, sauvegarde réversible, vérifications ciblées, rapport honnête des cas non testés ; privilégier les ZIP différentiels et les commandes PowerShell 7. Ne pas modifier Skope, Kristalizer ou les canons d'autres dépôts par effet indirect. Ne pas proposer de réinitialisation sans demande explicite.
