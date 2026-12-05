# EncyKlopedia V10 — DEV.4 cumulatif

**Version 10.0.0-dev.4.** Livraison cumulative de DEV.2 et DEV.3, plus la Station locale, la bibliothèque de ressources, la maturation et SmartAudit. Le système cible reste `SYSTEME_CIBLE.md` ; ce rapport décrit les capacités effectives de cette livraison, pas une certification finale.

## 1. Capitalisation et périmètre

- Les modules V9, le catalogue UNESCO, les anciens plans scientifiques, les tests historiques et les contrats natifs restent inchangés.
- Les 4 500 dossiers MESH, le stockage versionné de leurs définitions, les files d'acquisition, la réutilisation des sources, SEL, la simulation NOISE, ENR et les corrections de DEV.2/3 restent disponibles.
- L'opérateur unique est le mode de travail principal. La Station V10 réutilise les commandes existantes et leurs verrous V9/V10 ; elle ne lance pas de conversation IA automatiquement, ne crée pas de registre sémantique parallèle et ne publie rien.

## 2. Station interactive locale

Quatre espaces : Produire, Explorer, Qualité, Administration. Recherche et filtre des dossiers, lecture des références, relations et définitions, préparation de lots de définitions IA, import JSON, préparation et exécution des files privées, export SEL/ENR/correction, import de retours, console de progression des processus locaux, export JSON d'audit, recherche dans la bibliothèque.

Depuis la racine du dépôt, avec Python 3.11+ (FTS5 et `sqlite3.deserialize` disponibles) :

```powershell
python ENCYK_V10.py --collection "CHEMIN_COLLECTION_PRIVEE" station
# Pour les opérations dépendant des outils partenaires :
python ENCYK_V10.py --collection "CHEMIN_COLLECTION_PRIVEE" station --config "CHEMIN_CONFIG_V10.json"
```

Ouvrir `http://127.0.0.1:8765/` (autre port via `--port`). Les chemins en majuscules sont des paramètres à remplacer par les chemins réels ; ne pas les créer arbitrairement. Aucun serveur distant. Boucle locale IPv4 uniquement, contrôle Host/Origin, jeton de session sur l'API, pas de shell ni de chemin externe fourni par HTTP, validations de taille et de format, téléchargements identifiés. Une tâche locale à la fois par instance ; les verrous du moteur restent l'autorité sur les écritures. Fermer la Station avec Ctrl+C ; une tâche en cours est attendue. Les journaux et fichiers d'échange sont dans `station/jobs` et `station/uploads` sous la collection privée. Aucun effacement automatique des résultats.

Parcours initial : initialiser MESH (idempotent), sélectionner une branche, préparer un lot de définitions, transmettre le JSON et les références Arketype/GEN pertinentes à l'IA, importer les définitions revues, préparer une file, puis lancer les acquisitions selon la configuration réelle. Les fichiers de retour restent privés. Les opérations partenaire ne peuvent pas être effectuées sans leurs dépendances. Les modules V9 restent intacts ; les dix postes simultanés, l'import par presse-papiers V9 et le mode distribué ne sont pas encore intégrés à la Station V10.

## 3. Bibliothèque commune

Réutilisation du compilateur FTS5 et du vérificateur de bibliothèque V9, avec un espace V10 local sans dépendance à l'ancien registre. Les ressources sont épinglées par SHA-256, conservées par version et qualifiées de références, jamais de preuves documentaires. Les missions SEL, ENR, de réparation et les lots MESH portent l'épingle de bibliothèque lorsqu'elle est disponible. Les ressources à joindre sont exportées explicitement pour éviter de dupliquer une bibliothèque volumineuse dans chaque mission.

```powershell
python ENCYK_V10.py --collection "CHEMIN_COLLECTION_PRIVEE" library-compile
python ENCYK_V10.py --collection "CHEMIN_COLLECTION_PRIVEE" library-compile --inputs "CHEMIN_REFERENCE_INPUTS.json"
python ENCYK_V10.py --collection "CHEMIN_COLLECTION_PRIVEE" library-compile --v9-bundle "CHEMIN_BIBLIOTHEQUE_NATIVE.zip"
python ENCYK_V10.py --collection "CHEMIN_COLLECTION_PRIVEE" library-search "Arketype"
python ENCYK_V10.py --collection "CHEMIN_COLLECTION_PRIVEE" library-export --path "REFERENCES_NATIVES/arketype.md" --output "SELECTION.zip"
```

Le dernier chemin est un exemple : choisir un chemin réellement retourné par la recherche. Les commandes de recherche/export acceptent `--sha256` pour une version historique. La première commande compile UNESCO seule ; elle ne contient pas automatiquement les modèles Arketype. Compiler une nouvelle version ne supprime pas les anciennes. Le manifeste `--inputs` doit contenir une liste explicite de ressources textuelles autorisées, avec leurs empreintes réelles ; aucun parcours implicite des dépôts :

```json
{"format":"encyk.v10.reference-inputs/1","files":{"REFERENCES_NATIVES/arketype.md":"<sha256 réel>"}}
```

Les fichiers sont relatifs au dossier du manifeste. Les chemins autorisés commencent par `REFERENCES_NATIVES/` ou `REFERENTIELS/`. Le manifeste V9 de même forme est accepté. Le bundle V9 est facultatif, vérifié avant réutilisation. Les snapshots transmis ne contiennent pas `bibliotheque_native.zip`, le catalogue Arketype réel ni les anciennes définitions GEN. Aucune attribution automatique de 4 500 archétypes n'a été simulée.

## 4. Maturation et SmartAudit

```powershell
python ENCYK_V10.py --collection "CHEMIN_COLLECTION_PRIVEE" maturity
python ENCYK_V10.py --collection "CHEMIN_COLLECTION_PRIVEE" smartaudit --scope branch --key unesco.mt2.70 --deep --record --output "audit-biologie.json"
```

Périmètres : `all`, `domain` (ex. `mt2`), `branch`, `dossier` (ID `concept…`). Les six axes historiques sont conservés, mais les méthodes V10 ne sont pas directement comparables aux scores V9 :

| Axe | Mesure disponible |
|---|---|
| Couverture | Part des dossiers ayant un lot pour la définition courante. Ce n'est pas la complétude du sujet. |
| Profondeur | Sections de révisions Wikipédia auditées ayant une citation exacte validée (mode approfondi). |
| Fiabilité | Occurrences de candidats ENR passant le contrôle de citation et de périmètre (mode approfondi). Ce n'est pas la vérité scientifique. |
| Diversité | Part des dossiers ayant au moins deux pages Wikipédia distinctes attestées dans des lots individuellement attribuables. |
| Cohérence | N/D en attendant une revue intellectuelle explicite. |
| Traçabilité | N/D pour la complétude native assertion–preuve ; les citations ENR sont contrôlées séparément. |

Les lots multi-dossiers ne sont pas artificiellement attribués à chacun pour les mesures documentaires ; les lots historiques non rattachés sont signalés. Une nouvelle définition n'hérite pas automatiquement de la couverture de l'ancienne. Les six axes ne sont pas agrégés en une note globale. SmartAudit vérifie les reçus, empreintes, références aux anciennes définitions, résultats orphelins, travaux en attente et ressources locales. Les problèmes d'intégrité peuvent interrompre l'audit. Les rapports `--record` sont conservés par empreinte dans `audit-history/`. Les problèmes de niveau collection restent globaux même pour un rapport de branche. Le contrôle approfondi vérifie la mission, le retour, le reçu source et les octets des textes d'origine avant de calculer les métriques. Il ne remplace pas KristalDiag.

## 5. Tests et limites

Tests réalisés sur Linux, Python 3.13, avec le véritable catalogue UNESCO et des fixtures synthétiques pour les résultats de production. 28 tests locaux réussis sur les suites V10 exécutées (9 MESH/production, 12 DEV.3, 7 DEV.4), 1 intégration externe ignorée ; la suite combinée a été interrompue par la limite d'exécution après les 19 tests réussis et le skip, les 9 derniers tests ont été exécutés séparément. Test HTTP de la Station : sécurité du jeton/Host/Origin, initialisation 4 500 dossiers, export MESH, upload et import d'une définition en réserve, audit, refus de commandes et d'uploads invalides. JavaScript : contrôle syntaxique Node, pas de test visuel de navigateur. PowerShell 7 et Windows non disponibles ici. Les benchmarks sur dumps réels, les cinq dépôts partenaires, les contrats exacts et la qualification v11 indépendante restent à vérifier. Le code de V9 et les données de production n'ont pas été changés. Les échecs historiques V9 documentés dans DEV.3 ne sont pas déclarés corrigés.

## 6. Priorités restantes

1. Exploitation du vrai catalogue Arketype et des définitions GEN ; définition individuelle et revue des 4 500 dossiers, y compris les 211 sans mapping.
2. Essai natif de bout en bout et consolidation des candidats successifs, sans inventer de contrat Framework/Kristal Manager.
3. Raccordement des routes de découverte avancée, de la contre-analyse et des règles NOISE à la production continue ; mode distribué, transferts, exports et revue intellectuelle de maturation à compléter.
4. Qualification terrain, Windows, performances, sauvegarde/restauration, interopérabilité avec les lecteurs. Les étapes de production ne valent pas autorisation de publication.

Cette livraison peut être installée directement sur le snapshot de référence DEV.1 documenté, ou après DEV.2/3, sans installation intermédiaire. L'installateur refuse les modifications locales non reconnues, conserve les fichiers remplacés et vérifie les empreintes. Ne pas installer sur une collection de données. Aucune opération Git ou distante.
