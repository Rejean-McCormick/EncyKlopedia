# V10 — DEV.3 cumulatif (DEV.2 inclus)

## Livraison et limites

Base exacte : `znapshot_EncyKlopedia_12042155.zip`. Les modules V9, le catalogue UNESCO et les plans scientifiques existants sont conservés. Cette livraison ne modifie ni les producteurs partenaires, ni les données de production. Elle ne prétend pas être le système cible final. La référence normative reste le Framework, Arketype et les contrats partenaires en vigueur ; le registre MESH est un registre éditorial local, pas un deuxième format natif.

## Installer une fois, localement

Décompresser l'overlay, puis exécuter `INSTALLER_V10_CUMULATIF.ps1` dans PowerShell 7. L'installateur détecte le dépôt par ses fichiers V10 et le catalogue (pas par Git), ou accepte `-Repo <chemin>`. Il vérifie l'ensemble des empreintes avant écriture, accepte la base DEV.1 ou les empreintes de DEV.2, sauvegarde les fichiers remplacés et restaure les changements en cas d'erreur pendant l'installation. Ne pas exécuter les anciennes versions de V10 sur la même collection en parallèle. Aucun démarrage automatique d'acquisition, aucun commit, aucun push, aucune publication. Les tests locaux sont à lancer depuis le dépôt :

```powershell
python -B -m unittest discover -s tests -p 'test_v10*.py' -v
```

Le test d'intégration historique nécessite les variables SKOPE_TEST_REPO, KRISTALIZER_TEST_REPO, ARKETYPE_TEST_REPO, KIT_TEST_REPO et FRAMEWORK_TEST_REPO, pointant vers les dépôts réels. Ne pas substituer des fixtures aux preuves de compatibilité sur ces dépôts.

## Utilisation séquentielle (un opérateur)

Les chemins ci-dessous sont des exemples à remplacer par les chemins locaux désignés. `$C` représente une collection privée distincte du workspace natif et des dépôts ; `$CFG` désigne la configuration V10 existante, voir `REFERENCE_DEV1.md`. Toutes les opérations utilisent la CLI `python ENCYK_V10.py --collection $C <commande>`.

### MESH

- `mesh-init` crée les 4 500 dossiers à partir du catalogue local, sans doublons ; ne modifie pas les références déjà initialisées.
- `mesh-status` et `mesh-show concept10` rendent les états et références accessibles.
- `mesh-work --branch unesco.mt2.70 --limit 30 --output travail.json` prépare les dossiers non définis et les anciens plans scientifiques concernés, épinglés au catalogue. Examiner les véritables ressources Arketype et GEN avant de produire des définitions. L'absence de ces ressources dans le snapshot interdit une attribution intellectuelle générale automatique.
- `mesh-import --file definitions.json` importe un tableau de définitions revues. Le contenu est validé avant la première écriture ; chaque révision est immuable et adressée par son empreinte. La référence documentaire UNESCO ne constitue pas une identité native.
- `REVIEWED_SCOPE_ONLY` : intent, nature, scope et dimensions sont définis, mais les prérequis à l'acquisition manquent. Fournir une `acquisition_reserve` explicite ; ne pas inventer de QID ou de modèle. Le dossier reste visible. `mesh-work --stage resolve ...` prépare la résolution de ces réserves.
- `REVIEWED_FOR_PRIVATE_ACQUISITION` : exige modèle Arketype déclaré avec référence et justification, QID explicites avec preuves, limites et plan au format existant. La revue est éditoriale ; le producteur externe devra encore valider le contrat Arketype et ses identités. Ce n'est pas une qualification indépendante.
- `mesh-neighbours --index <index> --anchor Q42 --direction in --limit 100 --output voisins.json` explore un voisinage indexé, sur les routes entrantes/sortantes héritées de V9. `--cursor voisins.json` reprend à la fenêtre suivante si l'index n'a pas changé. Ce sont des candidats de découverte, pas des connaissances admises. Cette commande est un outil d'exploration ; l'intégration automatique de ces fenêtres dans le scheduler MESH reste à faire.

### Production privée

- `run --config $CFG --phase FOUNDATION --batch-id foundation-01` et `run --config $CFG --phase MESH --batch-id mesh-01` gardent leur contrat antérieur.
- `run --config $CFG --phase MASSIVE --batch-id massive-01 --dossier concept10` acquiert un dossier prêt ; plusieurs options `--dossier` sont possibles. Des acquisitions antérieures n'excluent pas un sujet de plusieurs dossiers. Une nouvelle définition peut demander une nouvelle projection des mêmes sources. Les sorties natives sont des candidats segmentés par lot, reliés au dossier logique stable ; **aucune fusion canonique de ces segments n'est effectuée**.
- `branch-queue --branch unesco.mt2.70 --output file.json` prépare une file des dossiers prêts dont la définition actuelle n'a pas encore de lot. `--include-acquired` inclut les dossiers prêts qui ont déjà été traités, pour une nouvelle campagne d'enrichissement. La présence d'un lot ne signifie pas que le dossier est complet.
- `run-queue --config $CFG --queue file.json --campaign-id bio01 --limit 600 --take 10` traite séquentiellement au plus dix dossiers de cette file. Une erreur ou un épuisement des candidats interrompt l'invocation (les lots terminés restent préservés). Relancer avec la même file et le même identifiant pour reprendre ; les définitions sont vérifiées avant production, et une nouvelle file est nécessaire si elles changent.

La réutilisation Wikidata exploite le transport JSONL déjà prévu par Kristalizer. Elle vérifie les empreintes et la génération des sources. Si tous les QID sélectionnés sont disponibles, elle peut réutiliser le cache exact (maximum 128 Mio en mémoire de records ; sinon retour au dump original). Une couverture partielle revient à la lecture originale : ce n'est pas encore un cache global complet. Wikipédia réutilise les révisions exactes des lots de même génération ; les textes restent copiés dans le lot pour la traçabilité. Les routes QID ne sont pas supprimées lorsque le texte est réutilisé. Aucun dédoublonnage sémantique implicite.

### SEL, NOISE, ENR et réparations

1. `select-documents --batch-id massive-01 --offset 0 --limit 300` exporte une mission SEL avec titres, extraits et routes attestées, plus les définitions de dossiers disponibles. Cette sélection porte sur des documents déjà découverts/acquis par le lot ; elle ne remplace pas encore le moteur de découverte V9 complet.
2. Utiliser le SDK V9 : `python -m encyk_v9.sdk build <SEL-mission.zip> --data decisions.json --out retour.zip`. `import-sel --mission <mission.zip> --return-file retour.zip` enregistre les décisions. Les routes non décidées restent HOLD. Une source avec au moins une route SELECT est sélectionnée, même si une autre est REJECT. Aucun rejet global permanent.
3. `noise-preview --batch-id massive-01 --index <index> --rules regles.json --output preview.json` simule des règles contextuelles. Chaque règle est un objet avec `batch_id`, `anchor` (QID de la route page-QID), `p31` (liste de QID), `reason`, `witnesses` (au moins trois source_id distincts du lot) et `include_subclasses` (facultatif). Réutilise le matcher V9 P31/P279. `select-documents` accepte `--index ... --noise-rules ...` et joint les suggestions ; aucune exclusion automatique, aucun changement du registre V9. Le moteur de calibration et d'activation durable des règles V9 n'est pas migré intégralement.
4. `mission --config $CFG --batch-id massive-01 --selection SEL-<id> --offset 0 --limit 60` construit une mission ENR limitée à la sélection. Sans `--selection`, le comportement précédent reste disponible. Cible 70 000 mots, débordement 80 500, 60 articles au plus ; premier document exceptionnellement volumineux possible dans les limites du transport. Utiliser le `next_offset` du manifeste pour poursuivre. Le paquet contient les définitions pertinentes et, lorsque disponible, le contexte des candidats documentaires antérieurs avec citations vérifiées (borné et non qualifié).
5. `import-enr --config $CFG --mission <mission.zip> --return-file <retour.zip>` conserve le validateur exact et la projection native par Kristalizer, puis le contrôle Framework. Les assertions non représentables sont à conserver en réserve, pas à simplifier. Les états de couverture contradictoires ou hors périmètre sont signalés.
6. `audit-enr --mission-id ENR-<id> --output audit.json` indique les sections avec et sans citations validées, les réserves, et les déclarations de couverture. Réutilise la segmentation V9. Ce n'est pas un score de vérité ni une mesure complète de maturité.
7. `repair-enr --mission-id ENR-<id> --ordinal 0` exporte une réparation ciblée d'un incident doté d'une source valide. Utiliser le SDK V9 pour construire un retour de type réparation (champ `corrections`), puis `import-repair --config $CFG --mission <repair.zip> --return-file <repair-return.zip>`. Les corrections deviennent un candidat ENR enfant lié au résultat parent, sans écraser l'historique. La couverture demeure partielle. Pas de fusion ou résolution canonique automatique.

### Exploitation et administration

`inventory --output inventaire.json` contrôle les reçus natifs et documentaires, affiche dossiers, versions, branches, lots, sources uniques, occurrences d'assertions, missions et dossiers en attente. `inventory --format csv --output inventaire.csv` exporte les dossiers ; `inventory --format html --output station.html` crée une vue locale consultable dans le navigateur avec filtre, sans serveur ni mutation. Cette vue n'est pas la Station V9 complète (pas de pilotage des dix postes, d'import groupé ou de suivi live).

Le verrou écrivain OS réutilise V9, avec libération au départ du processus ; le petit fichier `writer.lock` peut rester présent (contenu `0`). Une trace d'ancien verrou DEV.1/DEV.2 (PID) est refusée : confirmer l'arrêt de l'ancien processus avant de déplacer ce fichier. Ne jamais supprimer un verrou actif. Les lots terminés restent immuables ; les écritures JSON et les copies documentaires passent par des opérations atomiques. La lecture des reçus reste volontairement intégrale et peut être coûteuse à grande échelle.

## Reste à terminer

- Définition intellectuelle réelle des 4 500 dossiers et sélection vérifiée des Arketypes à partir des ressources GEN/Arketype ; acquisition des dossiers sans QID selon les contrats documentaires existants.
- Intégration et qualification sur les cinq dépôts partenaires, véritables index et corpus Windows ; pas de certification indépendante v11 ici.
- FOUNDATION et MESH sémantique : exploitation industrielle du Human Mesh et intégration des routes entrantes/sortantes, DIRECT/TITLE/GRAPH/HUMAN/LINK et curseurs V9 dans les campagnes ; critères de couverture.
- MASSIVE : consolidation native versionnée des candidats segmentés via les mécanismes autorisés (Framework/Kristal Manager), cache global partiel et indexation à l'échelle, reprise et performances sur vraies données.
- SEL/NOISE/ENR : découverte préalable et sélection plus fine, calibration durable des règles, contre-analyse et orchestration complète de la maturation ; capitalisation des bibliothèques V9 et des ressources partenaires.
- Station opérationnelle V10 complète, import groupé, transferts presse-papiers/ZIP, postes facultatifs, SmartAudit et les six axes de maturité ; réutiliser les modules V9 plutôt qu'en recréer les équivalents.
- Intégration des consommateurs, sauvegardes/restaurations sur le patrimoine réel et publication seulement après autorisation explicite.
