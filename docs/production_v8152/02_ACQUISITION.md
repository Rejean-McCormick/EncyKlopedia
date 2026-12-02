# Acquisition massive et empreinte documentaire

## Alignement, plutôt que prescription

L'IA s'imprègne de l'ensemble du corpus, comprend les référents, propriétés, mécanismes, relations, conditions et nuances, puis produit une empreinte documentaire Kristal riche et fidèle. Le temps humain est rare : maximiser les connaissances utiles nouvelles par manipulation, sans quota de faits ni durée imposée. Ne pas imposer de cycles, de second parcours, de motif d'arrêt ni d'audit rituel de chaque section. Les référentiels et le SDK sont des ressources à consulter selon les besoins.

Le premier jet est privé. On ne renonce ni à la fidélité ni à la provenance, mais on diffère l'arbitrage scientifique et la réécriture des acquis. Les contrôles de format et de provenance restent aux frontières du système. L'IA conserve sa liberté de méthode. La bibliothèque n'est pas un programme de lecture obligatoire. Les agents de production suivent le prompt réellement livré par leur mission ; cette documentation de maintenance n'est pas un nouveau prompt à coller à chaque retour.

## Contrats en production

| Étape | Contrat |
|---|---|
| SEL | 300 candidats cible en mode intensif, décisions SELECT/REJECT/HOLD et `reason_code` ; formats historiques compatibles |
| ENR | 70 000 mots cible, débordement final jusqu'à 80 500, 60 articles maximum ; très grand article isolé ; modes et disponibilité peuvent limiter le lot |
| Retour ENR | ZIP contenant `kristal_delta.json`, format `encyk.enrichment-delta.v32/2`, job réel, `canonical_admissions: 0`, `publication_authorized: false` |
| Faits | Sujet autorisé par source, prédicat de travail, objet typé, énoncé autonome, concept(s) pertinents du pack, citation exacte et contiguë de la bonne révision |
| Couverture compacte | Une déclaration honnête par article ; `coverage_basis_v814: page` et note dans le retour direct. Détails de section facultatifs. |

Le SDK `tools/encyk_tools.py` peut assister l'IA : `inventory`, `read`, `locate`, `entities`, `init`, `add`, `cover`, `validate`, `repair`, `build`. Consulter `--help` et le SDK_README de la mission pour les signatures exactes. Exemple : `python tools/encyk_tools.py build draft.json ENR_XXXXXX_RETURN.zip --compact`. Les localisateurs non ambigus peuvent être réparés mécaniquement. En cas de citation ambiguë, préciser la section ; aucune citation inventée. Les plafonds de transport (25 000 faits, 100 Mio décompressés) ne sont pas des objectifs intellectuels. Le retour doit rester celui de la mission, sans admission canonique.

`processed` en mode compact signifie exploitation pertinente pour ce premier jet déclarée par l'IA ; ce n'est pas une certification d'exhaustivité. Une page sans bilan reste incomplète. Une citation localisée n'atteste pas une section complète. `no_relevant_claim`, `incomplete`, `blocked` ont des significations distinctes ; ne pas masquer une lacune connue.

## Collision : conserver le premier acquis

| Situation | Politique effective / frontière |
|---|---|
| Même identité documentaire | Garder la ligne existante ; ajouter les occurrences, citations et associations recevables |
| Retour ZIP identique | Idempotence selon le contrat d'import |
| Nouveau fait distinct | Ajouter sans remplacer l'ancien |
| Formulation différente / source différente | Peut produire un nouvel ID ; pas de déduplication sémantique globale en V8.15.2 |
| Divergence | Préserver les observations et leurs sources ; pas d'arbitrage automatique |
| Homonymie ou alignement incertain | Ne pas fusionner par nom |
| Correction explicite | Processus séparé et historisé ; pas de `supersedes` en acquisition ordinaire |

La première assertion importée n'est pas réputée vraie par priorité temporelle. Elle reste la référence de travail pour une identité exacte. Le regroupement de certains résultats en lecture dans le voisinage humain ne supprime aucune proposition. Une collision ne doit pas provoquer automatiquement une nouvelle mission de correction.

## Rétroaction

Apprentissage SEL cumulatif, règles NOISE exactes et typées, provenance, densité, contre-analyse indépendante, jauges de maturité et connaissances antérieures. Les PARTIAL restent une réserve ; le mode distribué ne les réarme pas automatiquement. Les anciens outils de complément explicite restent disponibles. Les indicateurs de rendement à privilégier sont les propositions distinctes nouvelles par manipulation, diversité de concepts, identités et relations effectivement acquises. Les compteurs ne certifient pas la vérité scientifique. Mesurer les taux de recouvrement plutôt que présumer que la diversification les élimine.
