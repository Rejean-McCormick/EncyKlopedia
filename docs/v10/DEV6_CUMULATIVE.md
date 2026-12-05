# EncyKlopedia V10 — DEV.6 cumulative

Version 10.0.0-dev.6 — développement local privé, sans modification des modules V9 ni des dépôts partenaires. Cette livraison inclut DEV.2 à DEV.5. La spécification `SYSTEME_CIBLE.md` demeure la cible, et non une certification du logiciel actuel.

## Acquis nouveaux

- `discovery.py` : découverte par dossier à partir des références UNESCO et des seeds déjà revues. Routes DIRECT (QID → pages), TITLE (titre et alias anglais exacts), GRAPH (relations entrantes P31/P279/P361) et HUMAN (P106/P101, avec contrôle P31=Q5). Les routes historiques sont adaptées au registre V10 sans reprendre le registre V9. Chaque fenêtre parcourt une route et au plus la limite demandée (+ une ligne pour déterminer la suite). Les index sont ouverts en lecture seule ; les plans de requête doivent indiquer les accès indexés nécessaires. Le curseur lie le dossier, la définition, les routes et les signatures de fichiers des deux index. Les signatures sont des marqueurs locaux de chemin/taille/date hérités de V9, pas des empreintes cryptographiques du contenu. Utiliser des index stables, non modifiés par un producteur concurrent. Une absence de candidats ne signifie pas la fin d'une route. Les coordonnées obtenues ne sont ni des équivalences ni des assertions admises. Le résultat n'est pas automatiquement injecté dans MASSIVE.
- `mesh.py` : les lots de définition incluent les labels français/anglais de voisins documentaires existants (30 par type de relation, au plus), avec leur appartenance. Ces relations ne sont pas converties en relations natives. L'import peut maintenant exiger le lot d'origine : seuls les dossiers de ce lot sont autorisés, et la base de chaque définition est comparée à la tête actuelle. Une réimportation identique est acceptée ; un retour périmé différent est refusé. Les lots anciens et le mode d'import explicite demeurent utilisables. Ce contrôle n'est pas une certification d'Arketype ou une signature du retour par une autorité externe. Conserver le lot original intact.
- `dossier_progress.py` : état opérationnel d'un dossier sur la définition actuelle, avec séparation des lots historiques et multi-dossiers non attribués. Identification des pages/révisions acquises, missions ENR en attente, sources retournées, occurrences à citation validée, sources non encore traitées par ENR et lacunes d'acquisition. Contrôle des empreintes des documents et du rattachement des missions. Les dimensions intellectuelles sont explicitement à revoir : aucune note de couverture sémantique inventée. Les actions proposées sont des indications de travail, pas un déclenchement automatique. Les décisions SEL de rejet/réserve doivent être consultées avant toute acquisition complémentaire.
- `campaign.py` : possibilité de joindre les règles NOISE existantes au parcours SEL–ENR. Les règles sont copiées dans le dossier de campagne et leur empreinte ainsi que la signature de l'index sont épinglées. Chaque mission SEL reçoit la simulation ; aucune exclusion automatique. Une modification des règles épinglées ou de l'index impose une nouvelle campagne explicite. Les campagnes DEV.5 sans NOISE restent compatibles.
- `station.py`, `station.html`, `production.py` : nouvelles commandes et formulaires locaux pour la découverte, le rapport de progression et l'import avec lot d'origine. Le paramétrage NOISE de campagne reste disponible en CLI. La Station utilise toujours les opérations CLI et leurs verrous.

## Commandes

Exemples PS7, à exécuter depuis la racine du véritable dépôt avec Python compatible. `$Collection`, `$Config`, `$Wiki`, `$Index`, `$Rules`, `$Out` sont des chemins locaux réels à fournir. Ne pas présumer des emplacements. Les fichiers de sortie ne doivent pas déjà exister.

```powershell
python ENCYK_V10.py --collection $Collection dossier-discover --dossier concept10 --config $Config --limit 100 --output "$Out\discovery-01.json"
python ENCYK_V10.py --collection $Collection dossier-discover --dossier concept10 --config $Config --limit 100 --cursor "$Out\discovery-01.json" --output "$Out\discovery-02.json"
python ENCYK_V10.py --collection $Collection dossier-progress --dossier concept10 --output "$Out\progress-concept10.json"
python ENCYK_V10.py --collection $Collection mesh-work --branch unesco.mt2.70 --limit 30 --output "$Out\mesh-work.json"
python ENCYK_V10.py --collection $Collection mesh-import --file "$Out\reviewed-definitions.json" --work-packet "$Out\mesh-work.json"
python ENCYK_V10.py --collection $Collection campaign-create --campaign-id screened-01 --batch-id actual-batch --noise-index $Index --noise-rules $Rules
python ENCYK_V10.py --collection $Collection campaign-next --campaign-id screened-01 --config $Config
```

`dossier-discover` peut utiliser `--wiki $Wiki --index $Index` sans les cinq dépôts partenaires. Les sorties de découverte servent de références de travail pour une revue des seeds ; elles ne sont pas des définitions approuvées. Pour reprendre, utiliser le rapport précédent en argument `--cursor` jusqu'à `complete: true`. Toute modification de la définition ou de l'index invalide le curseur. Pour une ancienne campagne créée sans NOISE, conserver ses paramètres ; créer un autre identifiant pour la campagne filtrée.

## Tests

43 tests locaux V10 réussis sur 43 en plusieurs exécutions, dont 7 nouveaux DEV.6. Un test d'intégration `test_all_phases_and_enr` est ignoré faute des cinq dépôts partenaires. La première suite globale a atteint 18 tests réussis et le test ignoré, puis a été interrompue par la limite d'exécution. Les 25 tests restants ont été exécutés séparément avec succès. Les 7 tests DEV.6 ont été réexécutés après le dernier renforcement du contrôle des sources. Le contrôle syntaxique JavaScript réussit. Voir `TESTS_V10.txt` dans l'archive pour les journaux. Les tests de découverte utilisent des index SQLite synthétiques, et non les dumps de production. Aucune qualification Windows ou visuelle supplémentaire n'a été effectuée. Aucun nouveau test de la suite entière V9 ; ses fichiers demeurent identiques au snapshot original.

## Limites et prochain travail

Les 4 500 dossiers peuvent être générés, mais leurs véritables définitions et sélections Arketype ne sont pas réalisées. Le catalogue Arketype et les anciennes définitions GEN demeurent nécessaires. La découverte DIRECT/TITLE/GRAPH/HUMAN ne remplace pas l'acquisition native ni les capacités LINK et Human Mesh historiques : l'orchestration continue de ces routes par branche, la pagination globale des sources et la mesure de couverture FOUNDATION restent à approfondir. Les suggestions de lacunes ne constituent pas des campagnes complémentaires automatiquement produites ; elles doivent être examinées. Les fonctions de consolidation native, qualification indépendante v11, charge réelle, déploiement et publication restent non certifiées ou hors périmètre. Aucun changement des contrats partenaires ni des connaissances privées. Ne pas créer de nouveau moteur Arketype, de standard ou de registre concurrent.

## Installation cumulative

Fermer les processus EncyKlopedia avant installation. Extraire l'archive dans un dossier temporaire puis lancer `INSTALLER_V10_CUMULATIF.ps1` avec `-Repo` si la recherche locale n'identifie pas un dépôt unique. Le manifeste accepte les empreintes de DEV.1 à DEV.5 ainsi que la version cible. Une modification locale non prévue provoque un refus avant écriture. L'installateur sauvegarde les fichiers remplacés et vérifie le résultat. Aucun Git, aucune installation intermédiaire, aucun lancement de production. L'installateur n'a pas été exécuté sous Windows ici.
