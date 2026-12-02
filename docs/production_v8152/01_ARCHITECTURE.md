# Architecture et frontières d'autorité

EncyKlopedia constitue un patrimoine documentaire universel à partir de sources locales, structuré par les 88 branches du thésaurus UNESCO. La branche virtuelle 89 est un maillage humain transversal, non une branche UNESCO officielle. Le premier chantier est une acquisition massive, fidèle et additive ; la maturation est un chantier distinct.

## Deux distributions distinctes

| Emplacement | Rôle |
|---|---|
| `C:\mycode\EncyKlopedia\EncyKlopedia` | Dépôt source V32.2, historique, outils et documentation d'architecture. Snapshot du 1er décembre 19 h 15. |
| `D:\ENCYK_V8_88_BRANCHES` | Station autonome dérivée, moteur `code_v8/encyk_v32`, interface `station/`. Overlays V8 successifs. |
| `C:\EncyKlopedia_Registry\encyk_v32.sqlite` | Registre privé actif depuis V8.9. |
| `D:\EncyKlopedia\30_working\encyk_v8_NEUF_88\etat_v32` | Workspace : missions, pilotage, règles, temporaires et historiques. |
| `D:\EncyKlopedia\30_working\wikidata\wikidata.compact.sqlite` | Index local Wikidata, référence externe. |

Le dépôt ne doit pas être lancé contre le registre actif sans qualification de compatibilité. Les overlays autonomes ne doivent pas être appliqués au dépôt source. Une mise à jour documentaire ne synchronise pas le code des deux distributions.

## Flux de connaissance

```text
Sources / index locaux / Skope
        -> découverte et SEL
        -> ENR : imprégnation, empreinte sémantique, citations
        -> registre privé (propositions, occurrences, associations)
        -> consultation Human Mesh et rétroaction vers les prochains lots
        [chantier ultérieur : consolidation et qualification]
        -> admission explicite via Kristal Framework / Authoring Kit
        -> projections qualifiées et autorisées
```

Les QID/PID Wikidata sont des références externes. Les identités KQ/KP, assertions KA, sources KS et espaces de noms relèvent des contrats natifs Kristal. Ni un QID, ni un prédicat de travail, ni une similarité lexicale n'autorise à créer un identifiant canonique. Les `PROP2_...` sont des identités de propositions documentaires privées, non des KA. Les concepts UNESCO servent de points d'association, pas d'autorité sur la vérité d'une assertion. Relations N:N entre sujets, concepts, branches et assertions ; ne pas générer un Kristal par QID.

## Écosystème : responsabilités et état

| Composant | Responsabilité | État dans ce chantier |
|---|---|---|
| Skope / Médiathèque kOA | Recherche, sources et autorité documentaire durable | Frontière de conception ; ne pas modifier les dépendances |
| Kristal Framework, Authoring Kit, Kristalizer | Identités stables, qualification, admission | Références natives ; admission fermée |
| -Kristal-Kollection | États et patrimoine Kristal | Référence, non destination d'écriture ENR |
| diK / GF Wordbench | Lexicalisation par sens, grammaires | Références ; pas de fusion lexicale automatique |
| SemantiK / Runtime Orchestrator | Réalisation sémantique et linguistique | Consommateur futur de données qualifiées |
| Spek | Planification rhétorique et réalisation de contenus | Références de modèles et recettes ; pas de runtime ENR |
| Arketype | Structures et parcours pédagogiques | Références candidates, non obligations d'extraction |
| Konstellation / Koreograph | Exploration et parcours animés | Consommateurs futurs de projections qualifiées |
| UCKK-Moodle / UCKK_Assets | Univers-Cités, ressources et parcours d'apprentissage | Contrats de projection documentés, intégration de production à réaliser |

Le langage des assertions n'est pas leur identité. Les citations, les labels et les lexicalisations peuvent être multilingues ; la réalisation n'accorde aucune autorité sémantique. Respecter les contrats propriétaires et l'architecture multilingue du dépôt. Le pilote privé Agriculture Spek FR/EN et la projection Univers-Cité Math constituent des références de conception, non des preuves que toutes les branches EncyK sont projetables aujourd'hui.
