# EncyKlopedia V10 — DEV.2 : ossature et raccordement à la production

Livraison de code fondée sur `znapshot_EncyKlopedia_12042155.zip`. Le système cible dans `SYSTEME_CIBLE.md` demeure la spécification. Cette livraison n'est pas la réalisation complète de cette cible.

## Disponible

- 4 500 dossiers documentaires stables (`mesh/dossiers/concept…/reference.json`) et manifeste d'intégrité : 7 domaines, 88 branches, 4 289 concepts avec mapping candidat, 211 sans mapping. Alias, appartenance, relations UNESCO et références aux plans scientifiques préservés. Aucun QID, Arketype ou fait inventé.
- Définitions individuelles révisables et historisées par SHA-256. Les dossiers sont distincts des Kristals natifs. Le statut `REVIEWED_FOR_PRIVATE_ACQUISITION` est déclaré par l'auteur de la définition, pas une qualification par KristalDiag. L'identifiant de modèle et les paramètres de production restent à vérifier avec le vrai catalogue Arketype et `kt.read_plan`.
- Export de travaux par branche (maximum 100 dossiers) et import d'un tableau JSON de définitions, validation avant écriture. Un dossier dont le mapping est incertain peut rester en attente sans bloquer les autres.
- MASSIVE : `--dossier` répété pour consommer des définitions révisées, plans figés, copie de définition dans le lot, identifiant logique stable du dossier et reçu reliant lot/définition. Un QID peut appartenir à plusieurs dossiers ; déduplication des nouvelles sélections par sujet logique. Les slugs physiques de construction restent propres aux lots pour ne pas modifier les identités natives du producteur. Il ne s'agit pas encore d'une fusion native des versions ou d'un cache physique global.
- `--plan` et `--reuse-campaign` restent des modes explicites de production privée, distincts du suivi MESH. Pas de plan implicite par défaut. Le passage MASSIVE par dossier ne dépend plus d'un lot MESH arbitraire ; un dossier doit être défini et son plan doit passer le parseur externe. Les lots historiques ne sont pas réécrits.
- FOUNDATION peut compléter les candidats historiques à partir de l'index P31=Q5, ou fonctionner sans base V9. `legacy_db` devient facultatif. Les contrôles de source et de reçu sont conservés. Les lots sans page Wikipédia conservent les lacunes documentaires au lieu de bloquer une acquisition Wikidata utilisable.
- ENR conserve le SDK et le validateur V9 ; les missions contiennent les définitions figées lorsqu'elles existent ; les déclarations de couverture contradictoires sont enregistrées comme anomalies. La validation native doit couvrir toutes les cases et réussir avant le reçu.

## Utilisation locale (PowerShell 7)

Se placer à la racine du véritable dépôt. Définir `$collection` sur la collection V10 privée existante (ou un répertoire privé neuf), distincte des dépôts, dumps et espaces natifs. Ne pas utiliser un chemin arbitraire sur la collection historique.

```powershell
python ENCYK_V10.py --collection $collection mesh-init
python ENCYK_V10.py --collection $collection mesh-status
python ENCYK_V10.py --collection $collection mesh-work --branch unesco.mt2.70 --limit 20 --output "$HOME\Downloads\mesh-biologie.json"
```

Le paquet de travail contient les références réelles et des brouillons vides à compléter après examen d'Arketype et des anciennes définitions GEN. Retour : tableau JSON des objets `definition` complétés, sans enveloppe. `mesh-import` contrôle toutes les définitions avant écriture ; les révisions sont enregistrées dossier par dossier, donc un échec de stockage peut laisser un import partiel, réexécutable. Pour un dossier isolé :

```powershell
python ENCYK_V10.py --collection $collection mesh-show concept10
python ENCYK_V10.py --collection $collection mesh-draft concept10 --output "$HOME\Downloads\concept10-draft.json"
python ENCYK_V10.py --collection $collection mesh-define concept10 --file "$HOME\Downloads\concept10-reviewed.json"
python ENCYK_V10.py --collection $collection mesh-import --file "$HOME\Downloads\mesh-reviewed.json"
```

Une définition doit comporter une intention, une nature, un périmètre, des dimensions propres au sujet, une référence et justification Arketype, la preuve de chaque ancre retenue, le plan `topic` existant de Kristalizer avec budget, et le statut de revue explicite. Les brouillons ne sont pas admissibles en production. Les commandes ne garantissent pas la justesse intellectuelle des décisions. Un dossier sans QID demeure référencé ; la production Wikidata exige des ancres réelles. L'acquisition purement documentaire de tels dossiers reste à raccorder.

Après définition, utiliser le fichier de configuration V10 réellement employé (`$config`), puis :

```powershell
python ENCYK_V10.py --collection $collection run --config $config --phase MASSIVE --batch-id pilot-001 --dossier concept10 --limit 20
```

Exemple de syntaxe uniquement : ne pas fabriquer de définition ou d'ancre pour concept10. Un batch ID doit être neuf, ou identique avec les mêmes paramètres et le même plan figé. Si la définition change après un lot, utiliser un nouvel ID. Pas de publication automatique.

## Vérification

```powershell
python -m unittest discover -s tests -p 'test_v10*.py' -v
```

Résultats du conteneur : 9 nouveaux tests réussis ; test externe de bout en bout dev.1 ignoré (cinq dépôts externes absents). Le snapshot de départ et la première révision du code ont donné le même bilan de la suite historique (138 tests : 40 réussis, 2 échecs, 95 erreurs, 1 ignoré), principalement faute de `references/bibliotheque_native.zip`, absente de l'archive ; cette suite n'est pas qualifiée. Les tests ciblés utilisent le vrai catalogue et des fixtures synthétiques pour la sélection, sans prétendre reproduire les vrais dumps. Pas de qualification Windows ni de publication.

## Restant pour le système cible

- Définir intellectuellement les dossiers à partir des véritables modèles Arketype et des acquis GEN ; vérifier les huit plans scientifiques et les modèles réellement utilisés.
- Étendre MESH sémantique par réemploi des routes V9 entrantes et sortantes et des index Skope. Le lot de voisinage dev.1 conserve son modèle de transport historique ; il ne remplace pas les définitions individuelles.
- Mutualiser physiquement les sources entre lots, consolider les versions natives sans inventer de contrat de fusion, étendre les acquisitions documentaires et traiter les dossiers sans ancre Wikidata.
- Capitaliser NOISE, SEL, ENR avancé, correction et contre-analyse, bibliothèque, Station, orchestration, six axes de maturation, SmartAudit, sauvegarde et robustesse. Ne pas modifier les modules V9 simplement pour les transférer. Leur réutilisation reste conditionnée par les contrats effectifs des composants partenaires et la présence des ressources locales.
- Tester sur les véritables dépôts, sous Windows et sur une branche complète. Aucun développement de ces composants externes, aucune migration et aucun déploiement inclus dans cette livraison.
