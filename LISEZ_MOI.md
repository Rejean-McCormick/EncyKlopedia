# EncyKlopedia V9 — développement natif, livraison 7

Documentation de référence dans `docs/v9/`. Le code étend le premier noyau jusqu'aux workflows de qualité, de réparation et de découverte humaine. **Ce n'est pas une déclaration de conformité totale à la documentation.** Lire `COUVERTURE_IMPLEMENTATION.md` et `TODO_V9.csv` avant toute production.

## Vérifier en laboratoire

Python 3.12+ recommandé (tests locaux Python 3.13). Aucune dépendance pip obligatoire pour le moteur. La notice Wikidata brute facultative utilise un interpréteur isolé possédant `indexed_bzip2` et les sidecars locaux de confiance. Les essais Windows restent ouverts.

```powershell
py -3 VERIFIER_LIVRAISON.py
py -3 -m unittest discover -s tests -v
```

Les tests automatisés ont été exécutés sur des répertoires temporaires Linux, sans écriture sur les données opérateur. La syntaxe JS est vérifiée séparément. Le scénario Playwright/Chromium a été bloqué par la politique locale (accès loopback), et reste non qualifié. Playwright et jsonschema sont facultatifs pour la recette, pas des dépendances du moteur. `tools/benchmark.py` construit des bases synthétiques temporaires : `py -3 tools/benchmark.py --sizes 10000 100000 --out benchmark.json`. Éviter les gros volumes sans vérifier l'espace et le temps disponibles.

## Installation isolée (pilote uniquement)

Extraire dans un répertoire neuf (par exemple `D:\ENCYK_V9_NATIVE_DEV7`). L'installateur vérifie le manifeste, les ressources, initialise une nouvelle génération et amorce exclusivement les clés humaines vérifiées. Il refuse un registre déjà présent. Choisir une destination distincte telle que `C:\EncyKlopedia_Registry_V9_DEV7\mesh.sqlite`. Ne pas modifier l'ancien lanceur. En option `-HumanSource` désigne l'archive source des seules clés humaines, ou `-Qids` une liste explicite. `-Config` désigne une configuration locale, si les chemins des index diffèrent.

```powershell
& .\INSTALLER_V9.ps1 -Db 'C:\EncyKlopedia_Registry_V9_DEV7\mesh.sqlite'
py -3 -u .\ENCYK_V9.py --db 'C:\EncyKlopedia_Registry_V9_DEV7\mesh.sqlite' serve
```

La production démarre en pause. Ne pas activer une campagne massive avant recette réelle. Pour un test isolé, choisir l'Éducation et un seul poste, les autres non affectés. Aucune migration de données antérieures ni effacement n'est effectué.

## Suivi des exigences

- `TODO_V9.csv` : les 76 scénarios du contrat, statut, tests exécutés et reste à faire.
- `QUALIFICATION.txt` : journal d'exécution des tests.
- `BENCHMARK_SYNTHETIQUE.json` : mesures réelles 10k et 100k (DEV.2), 400k (DEV.3) sur Linux; mesures historiques de qualification synthétique.
- `BENCHMARK_COMBINE_DEV5.json` : charge combinée 400k + dix retours, audit concurrent, plans et mémoire; Linux synthétique.
- `COUVERTURE_IMPLEMENTATION.md` : les 16 familles de fonctions.
- `MANIFEST_LIVRAISON.json` : empreinte de chaque fichier de livraison.

La CLI `operation <commande> --data <json>` appelle le même service que la Station ; `read <lecture> --data <json>` consulte les données sans mutation. `projection` exporte des données privées génériques ; `federation` inspecte des bases explicitement indiquées en lecture seule. Le SDK inclus dans chaque pack utilise le même validateur que le serveur. Les réparations ciblées s'importent dans la même zone de dépôt que les retours ordinaires.

## Administration

`health` consulte le verrou d'écriture local, même si le registre ne peut pas être ouvert. `unlock --generation <UUID>` est exclusivement une opération CLI sous verrou OS, Station fermée, après traitement de la cause; elle effectue un audit approfondi et refuse les anomalies. Elle remet la production en pause. En aucun cas elle ne reconstruit une base perdue. `verify-backup --dest <répertoire>` vérifie les empreintes, l'intégrité SQLite, les packs des missions ouvertes et les retours nécessaires à la reprise.

Compilation de références modifiées : préparer un dossier contenant `catalogue.json` identique à celui de la génération et `REFERENCE_INPUTS.json` au format `encyk.v9.reference-inputs/1`, avec `files` (chemins sous `REFERENCES_NATIVES/` ou `REFERENTIELS/` et SHA-256). Exécuter `compile-library --source-dir <dossier>` Station fermée. Ce mode superpose les références explicitement qualifiées au bundle natif. L'ancienne bibliothèque reste active si la compilation échoue. Recherche plein texte FTS5 à termes littéraux; index SQLite inclus dans la bibliothèque qualifiée. Python doit fournir SQLite FTS5 et serialize/deserialize.

La Station accepte les rapports indépendants de contre-analyse en JSON via « Importer revue JSON » (format et champs dans INSTRUCTIONS.md du contre-pack). Ils ne deviennent jamais des retours ENR. Les objectifs sont facultatifs, jamais une condition d'admissibilité ni d'arrêt automatique.

**DEV.5 utilise le schéma natif /3.** Créer un nouveau registre pilote isolé. Aucun convertisseur des registres DEV antérieurs n’est livré; aucun écrasement ni migration.


## Nouveautés DEV.4

Réemploi explicite avec preuve et justification; rendement par sections et citations antérieures épinglées; signaux documentaires de maturité séparés des avis; export SmartAudit étendu avec redaction et limites; descripteur durable de dépôt groupé et reprise transactionnelle; arrêt coopératif entre fenêtres de découverte; fermeture refusée si une écriture directe est en cours. La projection privée Konstellation inclut un artefact traceability 1.0 validé contre son schéma épinglé; aucune exécution partenaire revendiquée. Les autres adaptateurs restent ouverts.

## Nouveautés DEV.5

Découverte Mesh par curseur durable, libellés multilingues vérifiés et comptage externe explicite; clipboard Win32 natif pour texte et fichier, transfert borné à un pack qualifié; bibliothèque initiale manifestée et compilation CLI corrigée; lecteur brut isolé testé sur JSON non compressé; SmartAudit instrumenté. Les essais réels Windows, BZIP2, navigateur et partenaires restent ouverts.

Charge combinée temporaire reproductible (espace libre conséquent nécessaire) : `py -3 tools/benchmark_combined.py --assertions 400000 --facts-per-return 1000 --out benchmark_combine.json`. Ne cible aucun registre opérateur.

## Nouveautés DEV.6

SmartAudit : stock réellement admissible avant matérialisation et rafraîchissement NOISE, exclusions disjointes, taux des faits invalides avec dénominateur, observations de ressources et contrôle de bibliothèque, manifeste avec état et limites. Actualisation UI sérialisée et états moteur/file distincts. Prévol terrain autonome et isolé, sans démarrer de production : `& .\QUALIFIER_TERRAIN.ps1`. Voir `RECETTE_TERRAIN.md`. Le schéma reste /3.

## Nouveautés DEV.7

Reprise des lots non scellés depuis la Station : positions manquantes, complément dans le même lot, clôture partielle uniquement confirmée. Un lot scellé autorise un import unique même si le même hash figure dans un autre lot encore ouvert. Les retours indépendants apparaissent aussi dans SmartAudit; latences mesurées par hash de dépôt, sans double comptage des doublons. L’altération du staging déclenche le verrou et laisse le retour récupérable. Le registre conserve le schéma /3. Les options `-Browser`, `-Load`, `-Clipboard` du prévol sont indépendantes et facultatives; elles n’installent rien et ne modifient pas le patrimoine. Voir `RECETTE_TERRAIN.md`. Le navigateur et le collage ChatGPT demeurent non qualifiés ici.
