# EncyKlopedia V10 — RC4 : capitalisation des fonctions opérationnelles V9

Version logicielle : `10.0.0-rc.4`. Livraison cumulative depuis le snapshot `znapshot_EncyKlopedia_12042155.zip` et les overlays DEV.2–RC3. Aucun changement des sources V9, du catalogue UNESCO, des données locales ou des contrats partenaires.

## Changements

| Capacité | Mise en œuvre RC4 | Limite |
|---|---|---|
| SDK autonome | Copie byte pour byte des quatre modules V9 dans chaque nouvelle mission SEL, ENR, correction ; empreintes incluses | Le SDK ne remplace pas les contrôles natifs de l'import V10. Les anciennes missions restent immuables. |
| Human Mesh | `human_mesh.json` dans les nouveaux ENR : relations indexées vers/depuis les personnes des lots FOUNDATION achevés, signature d'index, bornes et troncature explicites | Contexte de référence seulement ; n'étend jamais les identités autorisées, ne prouve aucune assertion. Pas de reconstitution exhaustive de V9. |
| NOISE | Calibration persistante, simulation et témoins, activation explicite après revalidation, désactivation et historique ; les nouvelles campagnes utilisent le profil actif du lot | Suggestions contextualisées, pas d'exclusion automatique ; règles non généralisées automatiquement aux autres lots ou Kristals. |
| Réapprovisionnement | `refill-review` expose les pistes non acquises, les QID déjà acquis et les pistes non résolues ; le run MASSIVE utilise un plan épinglé dérivé de la définition et des QID explicitement retenus | Pas de boucle d'acquisition autonome ni d'acceptation d'équivalence ; le sélecteur partenaire doit correspondre exactement aux QID choisis. Les nouvelles révisions de QID déjà acquis restent à traiter séparément. |
| Protection des compléments | Deux compléments successifs terminés, mêmes réserves et aucun nouveau couple proposition/preuve exact : demande d'une dérogation motivée pour créer un troisième complément | Ce contrôle opérationnel ne mesure pas la qualité intellectuelle et n'affirme pas que le sujet est épuisé. Les nouveaux contextes et preuves sont préservés. |
| SmartAudit | Métriques par action, durée médiane et P95, attente mesurée, erreurs, travaux sans reçu final, causes ENR, occurrences de sources réutilisées, archive JSON avec manifeste SHA-256 | Les travaux historiques sans mesures sont exclus des statistiques de temps ; un reçu absent peut correspondre à un travail en cours. L'archive ne contient ni corpus ni logs bruts. |
| Station | Formulaires de calibration, de réapprovisionnement, de dérogation et export SmartAudit | Mono-opérateur, sans nouvelle base de données. |

## Utilisation

La Station locale expose les fonctions dans PRODUIRE et QUALITÉ. Le processus ordinaire ne nécessite pas de nouvelle opération manuelle. Le SDK est fourni dans chaque nouveau ZIP : après extraction dans un dossier isolé, `python -m encyk_v9.sdk inspect <mission.zip>` ou `python -m encyk_v9.sdk build <mission.zip> --data data.json --out retour.zip`. Pour une réparation, choisir explicitement le nom du fichier de sortie. Le manifeste est vérifié avant construction du retour.

Exemples de commandes (remplacer les chemins et identifiants par les ressources effectives, conserver les quotes sous PS7) :

```powershell
python ENCYK_V10.py --collection $collection noise-calibrate --batch-id $lot --index $index --rules $regles
python ENCYK_V10.py --collection $collection noise-activate --batch-id $lot --calibration $sha256 --reason "Calibration examinée"
python ENCYK_V10.py --collection $collection noise-status --batch-id $lot
python ENCYK_V10.py --collection $collection noise-deactivate --batch-id $lot --reason "Revoir les règles"
python ENCYK_V10.py --collection $collection refill-review --campaign-id $campagne --output $rapport
# Après examen : QID retenus explicitement, exemple générique non préapprouvé.
python ENCYK_V10.py --collection $collection run --config $config --phase MASSIVE --batch-id $nouveauLot --refill-campaign $campagne --refill-qid $qidRetenu --limit 1
python ENCYK_V10.py --collection $collection smartaudit-export --deep --output $archive
```

Les règles NOISE utilisent la forme existante `noise-preview` (lot, ancre QID, P31, motif, au moins trois témoins distincts effectivement associés aux routes ; `include_subclasses` facultatif). Le profil actif ne s'applique qu'aux nouvelles campagnes de ce lot. Rejouer une campagne conserve ses règles d'origine. Une calibration devenue périmée doit être désactivée ou renouvelée ; rien ne modifie les sources existantes.

Pour un complément bloqué par le garde de répétition, examiner d'abord les réserves ; s'il existe une véritable nouvelle méthode de recherche, fournir `--override-reason` au `campaign-create --followup ...`. La justification est conservée dans le manifeste. Les anciens lots et missions restent utilisables.

## Ce qui reste à vérifier ou intégrer

- V8 : ni code ni documentation complète dans les archives disponibles. Aucune prétention de récupération exhaustive de V8.
- V9 : le filtrage actif de stock et le réapprovisionnement autonome n'ont pas été portés à l'identique, volontairement. Les profils et pistes restent sous contrôle de l'opérateur. La gestion avancée des exceptions, parcage des postes, objectifs de production et dix postes distribués ne sont pas intégralement réintégrés ; les mécanismes existants de report/reprise et d'import groupé restent conservés. SmartAudit n'a pas une équivalence démontrée de tous les indicateurs V9. La navigation détaillée spatiotemporelle relève de Konstellation, et les anciennes notices spécialisées restent disponibles dans V9.
- Projections documentaires natives avec nombres, dates et qualifications, consolidation native et sauvegarde/restauration patrimoniale : utiliser les contrats réels des partenaires, sans inventer de schéma. Les propositions non projetables restent en réserve. Le code V9 est préservé, mais sa seule présence ne constitue pas une intégration V10.
- Qualification Windows, partenaires, dumps, véritables Arketypes, premières productions et performances industrielles : à effectuer sur le poste local. Aucun accès distant, Git ou publication.

## Installation

Extraire l'overlay et exécuter `INSTALLER_V10_CUMULATIF.ps1` sous PS7, Station arrêtée. L'installateur accepte la référence initiale et les livraisons intermédiaires reconnues, vérifie le catalogue, sauvegarde les fichiers remplacés et refuse les modifications locales imprévues. Le dépôt n'a pas besoin de Git. Lancer ensuite `QUALIFIER_ENCYK_V10.ps1` avec la configuration réelle. Aucun code partenaire ni données de production ne sont modifiés par l'installation.

## Tests

126 tests V10 collectés : 125 réussites distinctes et un test partenaire ignoré, sans échec observé sur la révision finale du code fonctionnel. La première exécution longue a été interrompue après 51 réussites et un test ignoré ; les deux groupes complémentaires ont donné 50 et 24 réussites. Les neuf nouveaux tests RC4 couvrent le SDK extrait et exécuté dans un dossier isolé, les observations Human Mesh et l'export ENR, la calibration NOISE et sa péremption, la garde de complément, la préparation du plan de réapprovisionnement (avec simulation des contrats partenaires), l'export d'audit et la correspondance des commandes Station. La première exécution ciblée a révélé un artefact de cache SQLite dans un test de suppression d'index ; le test utilise désormais une connexion sans cache d'instructions et réussit. Le test d'intégration externe, les scripts PS7 sous Windows, le navigateur et les volumes réels restent à qualifier.
