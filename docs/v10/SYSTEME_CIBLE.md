# EncyKlopedia V10
## Documentation intégrale du système cible

**Révision documentaire : V10 — architecture cible, 4 décembre 2026**  
**Base technique inspectée :** `10.0.0-dev.1`, snapshot `znapshot_EncyKlopedia_12042131.zip`  
**Statut :** référence de conception proposée pour adoption par le propriétaire ; ne constitue ni une nouvelle version du logiciel, ni une certification de l'ensemble des capacités décrites.  
**Autorités :** constitution Kristal (V1.1 rapportée comme installée à la clôture C3), plan global d'alignement V3, contrats effectifs des composants et décisions explicites du propriétaire. Le texte intégral de la V1.1 et les dépôts externes ne figurent pas dans le snapshot inspecté.

---

## 0. Décision structurante

EncyKlopedia construit une encyclopédie sémantique à partir de Wikipédia et de Wikidata, sous forme d'une collection interconnectée de Kristals natifs, indépendants des applications de production et de lecture.

La production suit trois phases complémentaires, et non quatre :

1. **FOUNDATION** : constituer le Human Mesh, fondation humaine et spatiotemporelle du patrimoine.
2. **MESH** : constituer l'ossature encyclopédique, à la fois par expansion du Human Mesh et par définition individuelle des **4 500 Kristals candidats** issus des concepts du thésaurus UNESCO, répartis dans 88 branches et 7 domaines.
3. **MASSIVE** : acquérir et enrichir à grande échelle les Kristals ainsi définis, avec les mécanismes existants de Skope, Kristalizer et Authoring Kit, en respectant la structure intellectuelle appropriée à chacun.

Les 4 500 concepts de l'instantané local constituent la liste initiale de départ : un dossier candidat par concept. Ce nombre n'est ni un plafond définitif du patrimoine, ni une preuve de validité, de couverture encyclopédique ou de résolution Wikidata. Il ne s'agit pas de créer 4 500 graphes vides présentés comme des Kristals valides. Les dossiers sont des unités de planification qui deviennent des unités de patrimoine lorsqu'un Kristal natif a effectivement été produit. Les regroupements, subdivisions et nouveaux sujets restent possibles, avec traçabilité et sans disparition silencieuse du concept de départ.

**Le Framework impose un contrat commun ; Arketype permet la diversité des organisations intellectuelles. Une branche UNESCO ne prescrit pas une structure identique à tous ses Kristals.**

Cette documentation remplace le README dev.1 comme description de la cible, mais conserve ce README dans [REFERENCE_DEV1.md](REFERENCE_DEV1.md) comme référence des commandes existantes. La documentation V9 demeure un patrimoine technique de référence ; les comportements propres à son registre ne deviennent pas automatiquement des obligations V10.

## 1. Mission, périmètre et principes

EncyKlopedia est le producteur et l'administrateur de sa stratégie de construction encyclopédique, et non un standard concurrent ni un moteur universel de représentation des connaissances. Son intelligence propre décide de ce qui mérite d'être documenté, de la granularité des Kristals, de l'organisation encyclopédique, des priorités, des lacunes et des campagnes. Elle délègue les capacités génériques aux composants compétents.

Le résultat recherché est un patrimoine riche, précis, sourcé, nuancé, réutilisable et navigable. Un Kristal encyclopédique peut représenter une discipline, un phénomène naturel, une théorie, une méthode, une classification, un système, un événement, un lieu, une œuvre, une institution ou une personne. Il doit pouvoir être lu et exploité comme tout autre Kristal conforme, y compris un Kristal GEN, original ou spécialisé. La nature encyclopédique n'implique pas un format natif spécial.

### 1.1 Invariants

| ID | Exigence cible |
|---|---|
| E01 | Le patrimoine natif est indépendant de son producteur, du lecteur, de la langue et de la présentation. |
| E02 | La classification UNESCO est une perspective documentaire ; elle ne prouve ni identité sémantique ni relation ontologique. |
| E03 | Un même référent peut être pertinent dans plusieurs Kristals et branches ; ses sources peuvent être réutilisées. |
| E04 | Les QID/PID attestés, références, preuves, nuances, qualifications et valeurs originales sont conservés conformément au Framework. |
| E05 | Les mappings candidats, associations et propositions restent distincts des équivalences ou assertions qualifiées. |
| E06 | Le Human Mesh est une dimension transversale ; aucun sujet naturel ou abstrait ne doit nécessiter une attribution humaine artificielle. |
| E07 | Chaque Kristal reçoit une organisation appropriée à son sujet, fondée sur les capacités réelles d'Arketype. |
| E08 | Les limites d'une campagne bornent le travail technique, pas la richesse intellectuelle finale. |
| E09 | L'acquisition est additive et traçable ; les reprises sont reproductibles, les migrations réversibles. |
| E10 | Contrôle natif, qualité documentaire, qualification indépendante, admission et autorisation de publication sont distincts. |
| E11 | Le local est la référence de travail désignée par le propriétaire. Toute publication est explicite et séparée. |
| E12 | Réutiliser avant de développer ; aucun nouveau registre natif, dictionnaire, moteur d'acquisition ou système d'archétypes concurrent. |
| E13 | Une lacune locale ou une ressource indisponible ne bloque pas les autres travaux compatibles. |
| E14 | Les textes, graphes de lecture, index et articles sont des réalisations dérivées et traçables, non des sources de vérité concurrentes. |

### 1.2 Limites de mission

EncyKlopedia ne développe pas une infrastructure lexicale autonome, une grammaire concurrente, un lecteur exclusif, un système général de qualification ni une gestion universelle de toutes les collections. La réalisation éditoriale est une exploitation possible, non un prérequis de la connaissance. Les systèmes d'intelligence collective restent hors du périmètre. Le travail courant est centré sur EncyKlopedia ; les conversations C2 et C3 sont clôturées selon la décision du propriétaire. Leurs composants demeurent des dépendances disponibles. C1 reste responsable des composants d'exploitation selon le plan V3. Une anomalie externe est documentée à la source ; on ne réouvre un chantier antérieur que si une dépendance indispensable l'exige.

## 2. Architecture fonctionnelle intégrale

```mermaid
flowchart TD
    R[Catalogue UNESCO : 7 domaines, 88 branches, 4500 concepts]
    WD[Wikidata local et index]
    WP[Wikipedia locale et index de revisions]
    F[FOUNDATION : Human Mesh]
    MS[MESH : expansion semantique]
    MI[MESH : conception intellectuelle]
    A[Arketype et acquis GEN]
    P[Ossature : 4500 dossiers candidats et plans versionnes]
    M[MASSIVE : campagnes par Kristal]
    S[Skope : acces et decouverte]
    K[Kristalizer et Authoring Kit]
    Q[Framework : controles natifs]
    H[Patrimoine prive de Kristals natifs et preuves]
    D[KristalDiag et Kristal Manager]
    X[Integration Pack et lecteurs]
    L[diK : identites et lexique]
    E[SemantiK, GF, Defluens, Spek]
    PUB[Publication autorisee]
    WD --> F
    F --> MS
    R --> MS
    R --> MI
    A --> MI
    MS --> P
    MI --> P
    P --> M
    WD --> S
    WP --> S
    M --> S --> K --> Q --> H
    H --> MS
    H --> MI
    H --> D
    L -. resolution .-> K
    L -. ressources .-> X
    H --> X
    H --> E
    D -. qualification .-> PUB
    X --> PUB
    E --> PUB
```

Les flèches représentent des responsabilités et flux logiques, pas une topologie de services ni un ordre d'exécution intégralement bloquant. Les données natives et preuves restent accessibles indépendamment de leur usage. MESH peut être enrichi pendant MASSIVE ; la production massive s'autorise par définition et lot prêts, non par une exigence d'achèvement exhaustif de tous les domaines.

### 2.1 Répartition des responsabilités et intégrations

| Composant | Autorité / responsabilité | Relation avec EncyKlopedia |
|---|---|---|
| Framework | Norme de représentation, identités, assertions et compatibilités | Contrats natifs et contrôles, sans modifier les pins |
| diK | Résolution d'identités et ressources lexicales | Consultation, demandes d'enrichissement, handoff autorisé ; aucune écriture autonome dans diK |
| Arketype | Archétypes, structures, recettes et profils | Choix vérifié des modèles, pas de catalogue parallèle |
| Skope | Découverte et accès aux sources | Accès indexé et borné, localisations et révisions |
| Kristalizer | Extraction et transformation | Consomme les plans et les preuves, construit les candidats avec le Kit |
| Authoring Kit | Création native conforme | Mécanismes de construction et validation technique |
| EncyKlopedia | Stratégie encyclopédique | Fondation, ossature, sélection, priorités, orchestration, suivi de couverture |
| KristalDiag | Diagnostic et qualification indépendante | Résultats selon versions et profils réellement pris en charge |
| Kristal Manager | Administration, consolidation, archives | Préservation et rapprochements justifiés, gestion de collections |
| Integration Pack | Adaptation et lecture commune | Projections et exports conformes, sans réinterprétation sémantique |
| Konstellation Light / Konstellation | Navigation et exploitation | Consommateurs génériques des Kristals |
| Defluens, GF/RGL, SemantiK, Spek | Réalisation grammaticale, linguistique et éditoriale | Usages dérivés ; GF/RGL est une dépendance externe, pas un standard administré par EncyK |
| EncyK Publication Orchestrator / Konstellation Publisher | Orchestration éditoriale / préparation technique, selon contrats vérifiés | Préparation des produits dérivés, sans autorisation implicite |
| kristal-public | Distribution | Uniquement artefacts explicitement autorisés |

Les frontières d'intégration doivent être vérifiées dans les dépôts effectifs avant toute modification de contrat. Les noms de composants ne prouvent pas la disponibilité d'une API.

## 3. Référentiels et sources de vérité

### 3.1 Le catalogue UNESCO existant

Le fichier `references/catalogue.json` du snapshot contient les tables logiques suivantes, déjà disponibles ; inutile de réacquérir ou réinventer la classification pour amorcer MESH.

| Ressource | Nombre observé | Usage |
|---|---:|---|
| Domaines, dérivés des préfixes `mt1` à `mt7` | 7 | Premier niveau de navigation |
| Branches / microthésaurus | 88 | Perspectives documentaires |
| Concepts distincts | 4 500 | Points de départ des dossiers candidats |
| Appartenances concept-branche | 4 500 | Classement initial de cet instantané |
| Entrées de relations hiérarchiques (`broader_json`) | 4 343 | Structure documentaire à préserver |
| Entrées de relations associatives (`related_json`) | 12 583 | Routes de rapprochement, sans inférence de vérité |
| Alias | 7 432 | Découverte et désambiguïsation |
| Mappings Wikidata candidats | 4 289 | Ancres proposées, non équivalences qualifiées |

Les 4 289 mappings couvrent 4 289 concepts distincts, tous au statut `SINGLE_P3916_CANDIDATE` dans ce catalogue. **211 concepts ne disposent pas de cette correspondance candidate** ; ils doivent tout de même posséder un dossier et être traitables par recherche documentaire. Un mapping unique ne prouve pas qu'il soit exact. Les champs `concept_id`, `source_uri`, `label_en`, `label_fr`, `description`, `broader_json`, `related_json`, `branch_id`, `qid`, `source` et `status` sont exploités selon leur sens réel. Les relations associatives sont des entrées comptées, pas nécessairement des paires uniques non orientées.

| Domaine | Branches |
|---|---:|
| mt1 — Éducation | 14 |
| mt2 — Sciences | 17 |
| mt3 — Culture | 13 |
| mt4 — Sciences sociales et humaines | 9 |
| mt5 — Information et communication | 9 |
| mt6 — Politique, droit et économie | 17 |
| mt7 — Pays et groupements de pays | 9 |
| Total | 88 |

L'instantané indique notamment `source_version: 2026-08-31` pour ses branches. Conserver les vrais identifiants (`unesco.mt2.70`, `concept…`) et URI, non des codes dérivés d'un titre. `references/provenance.json` identifie les archives d'origine ; le hash du catalogue utilisé doit accompagner la définition de l'ossature. Les titres peuvent évoluer sans changement d'identité. Les hiérarchies peuvent être multiples ; conserver le graphe du thésaurus au lieu de le réduire arbitrairement à un arbre de dossiers. Le classement d'origine n'interdit pas d'ajouter des appartenances secondaires qualifiées.

### 3.2 Wikidata

Référentiel externe privilégié pour l'ancrage encyclopédique. Les identités `Q…`, propriétés `P…`, valeurs, rangs, références et qualificateurs sont conservés dans leurs observations originales. L'index local complet permet la découverte et la vérification des identités sans lecture exhaustive du dump. L'existence d'un identifiant ne constitue pas une qualification de l'assertion ou de sa pertinence. Les correspondances vers les espaces d'identité natifs relèvent des contrats du Framework et de diK. Ne jamais inventer de KQ/KP, ni déduire leur équivalence à Q/P par simple transformation de chaîne.

### 3.3 Wikipédia

Corpus documentaire encyclopédique. Conserver langue, page, révision, titre, URL, texte exact, hash, conditions de réutilisation et attribution ; les données documentaires ne se confondent pas avec les observations Wikidata. Les révisions absentes ou incompatibles restent signalées. Ne pas reconstruire les index déjà disponibles pour une campagne ordinaire ; vérifier leur état et leurs contrats.

### 3.4 Arketype et patrimoine GEN

C3 a rapporté Arketype 1.6.0, 19 archétypes, 25 recettes de composition et 23 profils d'usage. Le catalogue détaillé et les anciennes définitions GEN ne sont pas inclus dans ce snapshot. Ils doivent être consultés dans leurs sources réelles avant d'assigner des modèles à grande échelle. Le travail intellectuel GEN constitue une ressource réutilisable, non une nouvelle norme ni une preuve que ses anciennes structures sont toutes compatibles v11. Une définition existante est reprise, adaptée et tracée si elle satisfait le périmètre encyclopédique ; un Kristal ancien n'est jamais remplacé automatiquement par une entrée UNESCO.

## 4. FOUNDATION — Human Mesh

### 4.1 Finalité

Le Human Mesh représente les personnes et collectifs, leurs contributions, œuvres, institutions, activités, événements, lieux, périodes et relations attestées. Il offre une entrée transversale dans l'histoire de la connaissance : qui a contribué à quoi, dans quel rôle, où, quand et selon quelles sources. Il ne constitue pas une 89e branche, une hiérarchie de vérité ni une collection exhaustive de biographies obligatoires.

Les relations de contribution distinguent les rôles réels : auteur, découverte, invention, enseignement, influence, affiliation, collaboration, contestation, édition ou autres rôles documentés. Une association ne devient pas une causalité ; une relation inverse peut servir à naviguer sans être une nouvelle assertion. Les dates approximatives, calendriers, territoires historiques, précisions et incertitudes sont conservés selon les contrats natifs, ou en réserve si non représentables.

### 4.2 Acquisition et capitalisation

La version dev.1 sélectionne les clés `wd:Q…` du stock historique V9 au statut `HUMAN_ROUTED`, vérifie `P31=Q5` avec `best_rank>0` dans l'index, puis produit des lots privés. Les anciennes assertions V9 ne sont pas importées. Les propriétés de départ dans `HUMAN_PROPS` sont `P31, P106, P101, P800, P69, P108, P463, P184, P185, P1344, P19, P20, P27, P569, P570`. Cette liste est un point de départ du code, pas une définition exhaustive de la connaissance humaine.

Une campagne FOUNDATION antérieure peut être réemployée si ses données brutes, rapports, décomptes et hashes sont vérifiés et si ses sujets passent le contrôle Q5. Le plan cible conserve cette voie et permet, si réellement nécessaire, de reprendre le mécanisme d'amorçage indépendant de V9 (`seed_humans`) pour une liste attestée et versionnée de QID. Ne pas présumer que les anciennes listes, bases ou campagnes sont présentes ; vérifier la disponibilité locale avant de décider de reconstruire.

La fondation est une activité incrémentale. Compter les identités vérifiées, ambiguës, non disponibles et déjà acquises séparément. Le passage à MESH peut commencer avec un socle exploitable, sans quota humain arbitraire ; les extensions ultérieures enrichissent l'ensemble du Mesh. Le code dev.1 exige déjà au moins un lot FOUNDATION terminé pour MESH. Un lot terminé n'est pas une preuve de couverture suffisante du Human Mesh.

### 4.3 Livrables et contrôle de sortie

- Inventaire vérifié des identités humaines et leurs références ; observations de source, révisions documentaires et provenance.
- Lots natifs privés contrôlés, reçus immuables et liens utilisables par la découverte MESH.
- État de couverture et lacunes explicites ; capacité de reprise et absence de collision par homonymie.

Un sujet non humain n'a pas à attendre la découverte d'une personne associée pour être planifié dans MESH ou étudié dans MASSIVE.

## 5. MESH — Couche intermédiaire et ossature encyclopédique

MESH est le cœur de planification encyclopédique. Il réunit deux activités complémentaires au sein de la même phase. Ce ne sont pas deux nouvelles applications ni deux nouveaux standards.

### 5.1 MESH sémantique — étendre le Human Mesh

**Acquis V10 :** `encyk_v10/production.py::selection()` lit les observations brutes des lots FOUNDATION et MESH, parcourt les valeurs item de rang normal ou préféré des propriétés `MESH_PROPS`, ignore les sujets déjà acquis, et classe les voisins par fréquence d'observation. `MESH_PROPS` reprend les propriétés humaines hors P31/P569/P570 et ajoute P50, P170, P737, P1412, P135, P136, P361, P527, P921. La fréquence est un critère de découverte et de budget, pas une mesure d'importance, d'exactitude ou d'autorité. Le plan généré utilise actuellement `topic()` avec ARK-01 candidat : ce défaut technique ne doit pas devenir une règle intellectuelle.

**Acquis V9 à capitaliser :** `encyk_v9/references.py::discover()` et `expand_mesh()` implémentent des routes persistantes et bornées, l'exploration depuis les personnes et les thèmes, les liens entrants/sortants, le rattachement aux concepts et la recherche documentaire indexée. La réutilisation doit préserver les résultats utiles sans importer le registre V9 dans V10. Examiner Skope et Kristalizer avant de déplacer ou dupliquer une capacité générique.

| Route | Rôle à conserver |
|---|---|
| DIRECT | Pages exactes accessibles depuis des QID candidats du catalogue |
| TITLE | Titres et alias, avec désambiguïsation et preuve de correspondance |
| GRAPH | Exploration de relations typées entrantes et sortantes, bornée |
| HUMAN | Professions, champs d'activité et contributions humaines pertinentes |
| LINK | Liens extraits des sources déjà épinglées, résolus par les index |
| MESH | Expansion depuis des personnes attestées, avec provenance du chemin |

V9 possède notamment des parcours entrants d'œuvres et de contributions (P50, P57, P170, P184/P185, etc.) et sortants (P69, P108, P800, P937, P166, P463), avec reprise par curseur. Le code V10 actuel n'implémente pas toutes ces routes dans sa sélection MESH. Leur intégration utile est à faire, sans réintroduire les dépendances historiques de stockage ni créer un second lecteur des dumps. Les liens de découverte et les identités de contexte ne sont pas eux-mêmes des assertions documentaires.

### 5.2 MESH intellectuel — définir les 4 500 Kristals

Décision : établir un dossier candidat individuel pour chacun des 4 500 concepts UNESCO du catalogue épinglé. Chaque dossier reçoit une définition intellectuelle explicite avant son enrichissement MASSIVE. Un seul fichier généré en masse avec des titres et ARK-01 partout ne constitue pas cette définition.

La démarche reprend le travail de conception des Kristals GEN : déterminer ce que le sujet signifie, ce que le Kristal doit couvrir, ses limites, la nature intellectuelle de ses connaissances, les dimensions à documenter, la structure qui convient et les relations qu'il doit entretenir avec d'autres Kristals.

Deux niveaux sont distincts :

- La branche décrit la perspective encyclopédique et ses concepts. Elle peut disposer d'une fiche descriptive ou d'une vue de synthèse, mais ce n'est pas automatiquement un Kristal natif additionnel.
- Le Kristal possède son propre périmètre et son organisation interne. Ses relations ne sont pas limitées à sa branche. Les concepts parents et enfants peuvent avoir chacun leur dossier sans imposer une duplication du contenu.

### 5.3 Organisation logique des dossiers

Exemple de structure **cible illustrative**, à adapter au contrat réel du Kit, à l'emplacement des collections privées et aux mécanismes existants de Kristalizer ; ce n'est pas un nouveau schéma natif ni une commande déjà disponible.

```text
<collection-privee>/
  <ossature-MESH>/
    mt1/
      unesco.mt1.05/
        <concept-id>/
          <definition et historique de conception>
          <plan d'acquisition compatible Kristalizer>
          <references aux lots, preuves et versions natives>
    mt2/
      unesco.mt2.70/
        <concept-id>/
    ... mt3 a mt7 ...
  batches/                    # structure dev.1 existante
  pending/                    # reprises et tentatives
  missions/                   # ENR prive
  documentary-pending/
  documentary-candidates/
  collection.json             # index de lots existant
```

Le dossier logique d'un Kristal doit avoir une référence stable, indépendante du libellé, du numéro de lot et du classement de navigation. Réutiliser le mécanisme d'identité de collection existant s'il est adéquat ; ne pas inventer un identifiant natif Framework. Le `concept_id` est la clé documentaire initiale de planification, non l'identité sémantique native du Kristal. Un classement secondaire référence le dossier de référence au lieu de recopier son patrimoine. Le dossier ne doit pas contenir une copie de tout le dump, de chaque base diK ou des mêmes textes sources. Les artefacts natifs historiques de dev.1 restent conservés dans leurs lots ; une évolution de l'organisation physique ne réécrit pas les reçus immuables.

### 5.4 Contenu minimal de la définition individuelle

Le tableau suivant est un **contrat fonctionnel cible**, non une spécification de champs JSON à imposer aux composants. Mapper ces informations sur les formats existants après vérification.

| Dimension | Contenu attendu |
|---|---|
| Ancrage documentaire | Concept UNESCO, URI, version/hash, libellés FR/EN, branche principale, autres appartenances justifiées |
| Sujet et identité | Référents envisagés, QID attestés ou candidats, ambiguïtés, absence de mapping |
| Intention | Pourquoi le Kristal existe, nature de la connaissance, valeur encyclopédique |
| Périmètre | Contenu à inclure, limites, sujets connexes traités ailleurs, risques de confusion |
| Structure | Arketype réel, version, statut de sélection, justification, recettes/profils applicables selon le contrat |
| Dimensions | Aspects intellectuels à documenter, priorités et questions de connaissance ; aucune assertion préremplie sans preuve |
| Acquisition | Ancres, propriétés, directions, routes, sources, budgets, exclusions circonstanciées |
| Interconnexion | Concepts voisins, relations avec d'autres Kristals et Human Mesh, statut et provenance de ces liens |
| Réutilisation | GEN, plans antérieurs, campagnes ou preuves déjà disponibles ; compatibilité et origine |
| Suivi | Version de définition, état, lacunes, dépendances, plan et reçus, résultats des contrôles |

La définition peut s'améliorer avec les découvertes. Éviter les dimensions artificielles : une connaissance non applicable doit être distinguée d'une connaissance manquante. Une définition incomplète ou ambiguë reste candidate, sans empêcher les dossiers indépendants de progresser.

### 5.5 Arketype — sélectionner selon la nature réelle

Ne pas attribuer un modèle uniformément à une branche, ni déduire un archétype uniquement d'un QID ou d'un titre. Examiner le catalogue Arketype effectif et les définitions GEN disponibles. Choisir un modèle principal approprié, éventuellement des structures complémentaires lorsque les contrats le permettent. Les recettes de composition et profils d'usage ne sont pas des assertions et ne remplacent pas la structure native. Si aucun modèle ne convient clairement, documenter la lacune et utiliser un choix provisoire seulement si le contrat le permet et que son statut reste visible ; ne pas inventer un ARK-ID.

Exemples de conception, sans attribution officielle d'ARK-ID :

| Sujet illustratif | Nature | Dimensions de connaissance possibles |
|---|---|---|
| Biology | Domaine scientifique | Disciplines, objets d'étude, principes, histoire et méthodes |
| Anatomy | Discipline descriptive | Organisation, parties, relations spatiales, variations |
| Photosynthesis | Processus | Entrées, étapes, mécanismes, conditions, produits, variations |
| Evolution | Théorie et processus à désambiguïser | Principes, mécanismes, preuves, histoire, limites |
| DNA | Entité moléculaire | Structure, composition, propriétés, fonctions, interactions |
| Human immune system | Système | Composants, fonctions, régulation, interactions et dysfonctionnements |
| Charles Darwin | Personne | Biographie pertinente, œuvres, contributions, influences sourcées |
| Spectroscopy | Famille de méthodes | Principes, techniques, conditions, applications, limites |

Ces sujets illustrent la diversité ; ils ne constituent pas une liste vérifiée des identifiants UNESCO ni des dossiers déjà produits. Un même modèle de processus peut être réutilisé en sciences, économie ou technologie sans uniformiser les contenus.

### 5.6 Les huit plans scientifiques existants

`encyk_v10/sciences-extension.json` est un acquis concret à reprendre, pas à remplacer sans examen. Le plan `kristalizer.wikidata-topics/1.0` contient 8 thèmes, 49 entrées d'ancres, routes, propriétés, limites et informations de provenance. Les Arketypes portent le statut `DECLARED_UNVERIFIED` ; les mappings P3916 sont candidats.

| Sujet | Ancres du plan | ARK déclaré |
|---|---:|---|
| Astronomy | 5 | ARK-01 |
| Biology | 11 | ARK-09 |
| Botany | 18 | ARK-17 |
| Chemistry | 3 | ARK-09 |
| Physics | 1 | ARK-09 |
| Geology | 3 | ARK-11 |
| Ecology | 2 | ARK-09 |
| Agriculture | 6 | ARK-09 |

Ne pas présenter ces choix comme validés. Conserver `seed_evidence`, `source_evidence` et les preuves de découverte. Certains libellés de branche dans les preuves du plan utilisent un autre format (`unesco-mt2-30`) que le catalogue (`unesco.mt2.30`) ; résoudre explicitement par les clés documentaires attestées, sans créer une branche supplémentaire. Les huit campagnes privées rapportées dans les conversations précédentes ne sont pas jointes au snapshot : vérifier les répertoires et reçus réels avant réemploi.

### 5.7 Amorçage, conception, évolution

1. Épingler le catalogue existant et vérifier l'unicité des 4 500 concepts et les 4 500 appartenances de départ.
2. Matérialiser ou indexer les 4 500 dossiers candidats de manière idempotente, sans altérer les lots natifs existants.
3. Rattacher les hiérarchies, alias, mappings et relations du référentiel, en conservant leurs statuts. Associer les dossiers GEN et huit plans existants lorsque leur pertinence et leur provenance sont vérifiées.
4. Définir individuellement les sujets : nature, intention, périmètre, dimensions, modèle Arketype. Mutualiser les patrons de définition et les recettes, mais effectuer les choix au niveau du Kristal.
5. Mobiliser les routes de découverte existantes, y compris celles issues du Human Mesh et celles indépendantes des personnes. Les découvertes affinent les définitions.
6. Construire les plans de production compatibles avec Kristalizer. Vérifier leur lecture avec le parseur réel avant campagne.
7. Préserver les dossiers candidats ambigus ou sans ancre ; prévoir résolution, recherche par titre/alias ou source documentaire. Aucun QID fictif pour les faire passer.
8. Enrichir le réseau des Kristals et réviser les définitions avec un historique explicite, sans effacer l'état d'origine.

Les 4 500 dossiers initiaux doivent exister comme ossature globale ; leur définition approfondie et leur production peuvent avancer par vagues. Une fiche regroupée, subdivisée ou reliée à un Kristal existant garde la référence UNESCO initiale et la décision motivée. Pas d'exigence de 4 500 nouveaux Kristals natifs si certains sont redondants ou mieux représentés par un autre périmètre. Le système peut dépasser 4 500 quand la richesse réelle le justifie.

### 5.8 États et passage à MASSIVE

Les états suivants décrivent une progression logique, non des enums déjà implémentés. Utiliser les états effectifs lorsqu'ils existent.

| État logique | Signification |
|---|---|
| Répertorié | Dossier candidat et ancrage UNESCO enregistrés |
| À préciser | Sujet, mapping, structure ou dimensions encore incomplets |
| Défini | Périmètre et organisation explicités, modèle vérifié ou réserve autorisée |
| Planifié | Plan compatible avec le contrat Kristalizer, sources et budget identifiables |
| En acquisition | Une campagne bornée a commencé |
| Produit privé | Artefacts natifs présents, traçables et contrôlés selon leur version |
| À enrichir | Lacunes, compléments ou réserves identifiés |
| Qualifié pour un usage | Diagnostic indépendant disponible pour ce profil et cette version |
| Publiable / publié | Autorisation explicite et preuve de diffusion, distinctes de la qualité technique |

Un passage MASSIVE est recevable lorsque le dossier visé est défini, que son plan est lisible par le consommateur réel, que les sources sont accessibles, que les ancres utilisées sont suffisamment attestées pour l'opération et que les réserves sont représentables. Les contrôles du Kit et du Framework restent requis. La règle dev.1 « un lot MESH terminé » ne suffit plus comme critère cible ; elle ne prouve ni définition intellectuelle ni couverture. Le contrôle renforcé est à implémenter, avec possibilité de pilotes privés sur une branche prête. Les 88 branches n'ont pas à être toutes intégralement enrichies avant les premiers pilotes.

## 6. MASSIVE — Acquisition encyclopédique et enrichissement

### 6.1 Finalité

MASSIVE transforme les plans MESH en connaissances natives. Il ne s'agit pas d'une simple expansion quantitative du graphe. La stratégie de découverte, la sélection documentaire, l'extraction et la projection doivent répondre aux dimensions définies pour le Kristal, tout en restant ouvertes aux connaissances pertinentes inattendues.

Le choix des campagnes appartient à EncyKlopedia. Les opérations génériques restent dans les composants responsables. Un pilote utile doit parcourir tout le cycle, puis la production s'élargit par branches, familles de sujets ou priorités de couverture, en réutilisant les ressources communes. Les limites de lots, de routes et de transport sont techniques ; elles ne constituent pas un quota intellectuel ni un critère de complétude d'un sujet.

### 6.2 Chaîne Wikidata existante

1. Lire le plan `kristalizer.wikidata-topics/1.0` via `kt.read_plan()` avec la référence Arketype réelle.
2. Découvrir des identités à travers `kt.discover()` et `Skope.WikidataGraph` : ancres, routes et budgets prévus par le contrat.
3. Figer la sélection et ses preuves, les paramètres, versions et générations de source ; ne pas changer un plan pendant sa reprise.
4. Appeler `kristalizer.py wikidata-topics` avec `--build-private`, Skope, Arketype, index, données d'entités, Kit et Framework.
5. Conserver les données brutes, les rapports et les candidats privés par sujet ; contrôler la cohérence des décomptes et les hashes.
6. Préparer les cas natifs et exécuter `tools/v11/qualify_batch_local.py` du Framework. Refuser de déclarer un lot réussi si un cas attendu échoue.
7. Acquérir les révisions exactes de Wikipédia, conserver les lacunes documentaires et les preuves de source. Dev.1 refuse de finaliser un lot sans au moins un texte exact.
8. Émettre le reçu immuable et mettre à jour l'index privé de collection.

Les propriétés sélectionnées et leurs valeurs ne sont jamais complétées par supposition. Les types non projetables restent dans les observations ou réserves. Le format brut demeure la preuve de ce qui a été lu dans la source, non une certification intellectuelle. Le README historique précise les types temporels et quantitatifs déjà supportés ; ils doivent être vérifiés dans Kristalizer avant extension. Ne pas réduire une quantité avec unité, des bornes ou une date de précision partielle à une valeur inventée.

### 6.3 Acquisition physique unique, appartenance intellectuelle multiple

**Correction cible majeure.** Dans dev.1, `selection()` construit `seen` depuis tous les reçus et, en MASSIVE, `used` depuis `seen` puis les sujets retenus dans le même lot. Cela élimine les QID déjà acquis même lorsqu'ils sont pertinents dans un autre Kristal. Le chemin `--reuse-campaign` préserve en revanche les appartenances aux thèmes de la campagne originale, et vérifie ses données brutes.

Il faut dissocier :

| Objet | Règle cible |
|---|---|
| Acquisition physique | Réutiliser les observations brutes et documents exacts pour une même identité/révision/génération compatible. |
| Pertinence | Évaluer pour chaque Kristal, route et dimension ; une décision négative locale ne devient pas une exclusion universelle. |
| Appartenance | Permettre plusieurs Kristals et facettes ; conserver les justifications et références de source. |
| Projection native | Réutiliser les contrats du Framework ; préserver l'autonomie du Kristal et la traçabilité, sans forcer une fusion physique. |
| Nouvel enrichissement | Acquérir les éléments, révisions, propriétés ou perspectives réellement manquants ; ne pas réextraire sans raison. |

Exemple : une entité ou une preuve liée à la photosynthèse est acquise une fois pour une version donnée de la source, mais peut être exploitée dans des Kristals de biologie, botanique, écologie et agriculture. Le contenu pertinent à chaque périmètre peut différer. Ne pas confondre le nombre d'identités source distinctes avec le nombre d'appartenances ou de Kristals.

La correction doit examiner d'abord le mécanisme de réemploi de Kristalizer et `cached()` de V10. Il n'est pas demandé de créer une base canonique fusionnée d'identités, de copier tout le corpus ou de réécrire les reçus existants. Les nouvelles campagnes doivent conserver une identité logique stable pour le dossier cible même si le slug d'exécution dev.1 (`massive-<batch>-<i>`) diffère entre lots. Ne pas modifier l'espace d'identifiants natifs pour résoudre un problème d'ordonnancement.

### 6.4 Acquisition documentaire Wikipédia

La lecture de Wikipédia est une seconde chaîne complémentaire, pas une conséquence automatique de l'acquisition Wikidata. Le code V10 utilise `Skope.WikipediaReader` et conserve `documentary-sources.json` avec sources et lacunes. La récupération d'un texte n'est pas l'extraction de ses assertions. Une page peut comporter plusieurs aspects pertinents et servir plusieurs Kristals.

La version dev.1 dispose de la chaîne `mission` / `import-enr`, fondée sur le transport natif V9 :

- Une mission privée épingle les textes exacts, page, révision, hash, identité et prédicats autorisés, contexte de mission et reçu du lot source. Le ZIP contient le manifeste, les textes, les propriétés et les instructions.
- L'IA ou l'opérateur analyse le corpus et propose des assertions précises, contextualisées et sourcées. Aucun accès externe LLM n'est supposé.
- Le retour `return.json` (seul, ou dans un ZIP conforme) porte le contrat `encyk.v9.return/1`, l'identité de mission, l'empreinte du manifeste, les faits et la couverture. `canonical_admissions=0` et `publication_authorized=false` demeurent requis.
- Les preuves sont des citations exactes avec offset Unicode ; les identités et propriétés doivent appartenir au périmètre autorisé. Le validateur existant conserve les corrections d'offset uniques et exactes de façon traçable ; il refuse ou met en réserve les propositions non recevables.
- Kristalizer projette les propositions représentables vers un candidat natif privé, puis le Framework exécute le contrôle local. Les propositions rejetées, le retour et les raisons sont conservés. Une reprise d'un même retour est idempotente ; un supplément utilise une mission distincte.

Limites présentes dans dev.1 : `mission` borne l'export de 1 à 60 sources (10 par défaut), limite l'ensemble ordinaire à 80 500 mots, protège les limites de transport et utilise les sources anglaises indexées. Le contrat documentaire est actuellement conservateur : objets entité/texte/booléen sans contexte additionnel pour la projection annoncée ; les cas complexes restent en réserve. L'export détermine des propriétés à partir des graphes natifs du lot ; une dimension de connaissance non couverte par ces propriétés doit être traitée sans détourner leur sens. La réalisation cible doit pouvoir documenter ces réserves, étendre le périmètre uniquement via les contrats compatibles et capitaliser les compléments.

V9 contient déjà les politiques SEL (sélection raisonnée), ENR (extraction intensive), NOISE (filtrage contextuel) et la gestion de couverture. Elles constituent des ressources à réutiliser lorsque le besoin est démontré, notamment pour les routes non résolues et la production documentaire à grande échelle. Les dix postes de V9, le registre de missions, la Station et leurs politiques ne sont pas considérés comme déjà portés en V10 et ne constituent pas un prérequis à la première production MESH/MASSIVE. Aucun retour documentaire n'est une certification factuelle automatique.

### 6.5 Couverture et enrichissement continu

Les dimensions de la définition MESH guident les acquisitions et le bilan. Distinguer : preuve disponible, connaissance proposée, assertion projetée, réserve, absence de donnée, source inaccessible, connaissance non applicable, contradiction et matière restant à exploiter. Une dimension n'est pas complète uniquement parce qu'une citation existe. Les statuts de couverture documentaire V9 (`processed`, `incomplete`, `no_relevant_claim`, `blocked`) peuvent être conservés lorsqu'ils correspondent au contrat effectif ; couverture déclarée et couverture mesurée restent distinctes.

Le premier passage privilégie une acquisition diversifiée et utile. Les compléments sont explicites et n'écrasent pas la première acquisition. Les découvertes nouvelles peuvent enrichir la définition, modifier les priorités, faire apparaître un nouveau dossier ou ouvrir une relation. Aucun quota arbitraire de faits ni taux de remplissage mécanique ne définit la qualité encyclopédique. Les limites de collecte sont ajustées selon le rendement et les besoins réels, pas selon une obligation d'égalité entre 4 500 sujets.

## 7. Patrimoine natif, identités et interopérabilité

### 7.1 Distinguer les unités et les autorités

| Unité | Nature |
|---|---|
| Concept UNESCO | Identité documentaire de classement |
| QID/PID Wikidata | Identité ou propriété de référentiel externe |
| Dossier MESH | Unité de conception, de suivi et de référence au patrimoine |
| Identité native | Identité conforme au Framework, indépendante du dossier et du libellé |
| Observation / source | Donnée ou texte lu dans une version identifiée |
| Assertion / preuve | Connaissance représentée et justification associée selon le contrat |
| Kristal natif | Unité autonome de représentation des connaissances |
| Lot / reçu | Unité technique d'exécution, de traçabilité et de reprise |
| Projection / article | Réalisation dérivée, dépendante d'une version native identifiable |

Les artefacts `registry.json`, `graph.json`, `crosswalk.json` et `catalog.json` produits par les mécanismes natifs dev.1 restent soumis à leur contrat réel. Ne pas créer une représentation EncyK spécifique destinée à remplacer ces artefacts. Les crosswalks candidats et les catalogues lexicaux ne doivent pas être promus automatiquement : le README dev.1 précise que les catalogues restent vides jusqu'à un handoff lexical natif autorisé. Une absence de libellé n'autorise pas l'invention d'une identité.

### 7.2 Human Mesh et réseau conceptuel

Les dossiers UNESCO permettent une navigation documentaire par domaine, branche et concept, tandis que le patrimoine natif permet une navigation sémantique par identités, assertions et relations. Une relation hiérarchique UNESCO peut guider une exploration mais n'est pas automatiquement `subclass of` ni `part of`. Une relation humaine doit préserver son rôle, sa temporalité et ses preuves. Le réseau final interconnecte personnes, œuvres, événements, institutions, phénomènes, concepts et systèmes sans rendre une personne obligatoire au centre de chaque sujet.

Les lecteurs doivent pouvoir distinguer les liens de classement, les associations candidates, les références externes, les relations documentées et les vues calculées. La navigation inverse ou transversale ne crée pas de nouvelles assertions. Les rapprochements sémantiques incertains sont transmis aux mécanismes de résolution et de qualification ; ne pas fusionner deux sujets uniquement parce qu'ils partagent un nom ou une ancre.

### 7.3 Consolidation et préservation

Une nouvelle production ne remplace pas automatiquement un Kristal GEN ou un Kristal encyclopédique historique. La transition dépend de la couverture et de la qualité effectives, pas de la promesse d'une acquisition future. Préserver les connaissances originales, nuances, structures, sources, versions, relations et possibilités de restauration. Distinguer duplication véritable, perspectives complémentaires, contradiction et versions successives. La consolidation scientifique peut relier des Kristals autonomes sans fusionner physiquement leurs dossiers. Utiliser Kristal Manager pour l'inventaire et les opérations patrimoniales ; aucune suppression ou archivage massif n'est implicite dans MESH.

## 8. Qualification et autorisation

Les niveaux de contrôle demeurent indépendants :

| Niveau | Responsable / preuve | Portée |
|---|---|---|
| Prévol et tests techniques | Producteur, dépendances, contrat | Chemins, versions, sources, plans, reprise, intégrité des fichiers |
| Contrôle natif v11 | Framework / `qualify_batch_local.py` | Conformité des cas effectivement vérifiés ; ne certifie pas la véracité des connaissances |
| Qualité documentaire et sémantique | Producteur, preuves, diagnostics | Pertinence, références, préservation de la nuance, couverture, réserves |
| Qualification indépendante | KristalDiag selon version et profil | Aptitude à un usage ; limitations annoncées |
| Administration et conservation | Kristal Manager | Inventaire, intégrité patrimoniale, sauvegarde, restauration |
| Autorisation de publication | Propriétaire | Décision explicite sur les ressources, droits, périmètres et usages |

C3 a livré le contrôle natif v11 et a signalé que la qualification indépendante complète v11 par KristalDiag est reportée. Les contrôles natifs sont utilisables pour la production privée compatible ; ils ne doivent jamais être renommés en certification indépendante. KristalDiag v9/v10 et les profils pris en charge restent utilisables lorsqu'ils correspondent réellement aux artefacts. La qualification ne doit pas devenir une approbation manuelle individuelle obligatoire pour chaque Kristal produit. Les limitations et erreurs de composants sont conservées avec leur gravité, leur portée et leur propriétaire.

La qualité est multidimensionnelle : conformité structurelle, références, couverture lexicale, preuves, cohérence sémantique, relations, compatibilités, couverture documentaire, possibilités de lecture et adéquation à l'usage. Un Kristal partiellement traduit peut rester exploitable dans certaines langues ; une corruption structurelle requiert un traitement distinct. Ne pas inventer des scores ou seuils non définis. Un lot de candidats privés, même contrôlés, n'est pas automatiquement admis au canon ni publiable.

## 9. Multilingue et réalisations du patrimoine

EncyKlopedia est une collection de connaissances indépendantes de leur expression linguistique. Séparer les cinq niveaux retenus dans l'alignement global : identités (Framework/diK), ressources lexicales (diK), réalisation grammaticale (Defluens/GF/SemantiK), réalisation éditoriale (Spek et orchestrateurs) et traduction de l'interface (lecteurs). Ne pas construire un lexique privé concurrent ni traduire les identités elles-mêmes.

Dev.1 fige les plans natifs produits en `fr`, `en` ; sa chaîne de lecture documentaire inspectée est orientée vers l'index Wikipédia anglais. Le catalogue contient les libellés FR/EN et des alias. Le README historique mentionne l'ambition des 80 langues, mais aucune intégration complète de ces langues ni des orchestrateurs éditoriaux n'est démontrée dans le snapshot. La couverture doit être publiée par langue et par capacité réellement disponible, non par le nombre annoncé de langues. Les observations linguistiques attestées et les ressources grammaticales exécutables relèvent de leurs autorités respectives.

Les articles, exposés, graphes de navigation, analyses et autres réalisations peuvent exploiter le patrimoine, avec référence au Kristal et à sa version, aux assertions utilisées, aux preuves, à la langue et au mode de réalisation. Un article n'est pas une condition de validité du Kristal. L'ancien objectif de 10 160 articles reste un objectif éditorial distinct, non un décompte à atteindre dans MESH ni une mesure de couverture sémantique. Konstellation Light et Konstellation doivent lire les Kristals selon leurs contrats communs, sans réparer silencieusement les défauts des producteurs.

## 10. Exploitation locale, stockage et reprise

### 10.1 Ressources de configuration existantes

La CLI dev.1 exige un fichier de configuration explicite. Les clés suivantes sont lues par `config()` et doivent pointer vers des ressources réelles :

| Clé | Ressource |
|---|---|
| `skope` | Dépôt Skope avec `skope/source_access.py` |
| `kristalizer` | Dépôt Kristalizer avec `kristalizer/wikidata_topics.py` |
| `arketype` | Dépôt / ressources Arketype |
| `kit` | Dépôt Authoring Kit et contrat de pin v11 |
| `framework` | Dépôt Framework et contrôleur natif |
| `index` | Index Wikidata local |
| `dump` | Données Wikidata accessibles par les mécanismes existants |
| `wiki` | Index des pages et correspondances Wikipédia |
| `direct` | Index direct des pages et révisions |
| `xml` | XML local de Wikipédia |
| `legacy_db` | Inventaire historique V9 utilisé pour FOUNDATION dans dev.1 |

Ne pas confondre le `config.example.json` V9 (quatre clés) avec cette configuration V10. Les chemins Windows vérifiés par C3 sont ceux rapportés dans son handoff ; les autres chemins doivent être confirmés sur l'environnement réel. Aucun scan complet, reconstruction d'index, nouvelle base d'identités ou installation automatique n'est requis par principe. Les versions et pins compatibles sont vérifiés, pas remplacés arbitrairement. La collection doit être distincte des dépôts, index, sources et workspaces natifs ; dev.1 interdit les chevauchements de chemins et un espace marqué `kristal.workspace.json` dans les ancêtres.

### 10.2 Organisation actuelle des lots

```text
<private-root>/
  writer.lock                   # temporaire pendant une mutation
  collection.json               # resume des lots, produit par run
  pending/<batch-id>/           # tentative et reprise
  batches/<batch-id>/
    selection.json              # selection, pin et hash du plan
    plan.json                   # plan fige
    candidate/                  # production et preuves Kristalizer
    documents/                  # textes exacts distincts
    documentary-sources.json    # inventaire et lacunes
    native-cases.json
    native-report.json
    receipt.json                # hashes et statut prive
  missions/<mission-id>/mission.zip
  documentary-pending/<mission-id>/
  documentary-candidates/<mission-id>/
```

Les lots terminés sont immuables et vérifiés par leurs reçus. Un même ID et une commande conforme peuvent réutiliser un lot terminé ; un ID dont les paramètres changent doit être remplacé par un nouvel ID. Une sélection pending ne peut être reprise si le plan, les pins ou les sources ont changé. Les tentatives échouées restent conservées en isolation. Une interruption après la construction d'un candidat peut réutiliser cette étape vérifiée. `writer.lock` assure un écrivain unique ; après un crash, confirmer l'absence de processus actif avant retrait manuel. Les reçus ne sont pas réécrits pour corriger rétroactivement une nouvelle stratégie de MESH.

Les commandes dev.1 n'offrent pas encore la navigation par 4 500 dossiers ; cette organisation cible doit s'appuyer sur les artefacts de lot existants plutôt que les faire disparaître. L'état global doit distinguer les lots achevés, les versions natives par dossier, les missions documentaires et les réserves. Le champ `phases_completed` de `collection.json` signifie qu'au moins un reçu de phase existe, pas que la phase entière a atteint sa couverture cible.

### 10.3 Commandes disponibles dans dev.1

À exécuter depuis le dépôt EncyKlopedia avec les chemins privés réels et une configuration valide. Les paramètres illustrés ne sont pas des chemins ou des données vérifiés sur l'ordinateur du propriétaire.

```powershell
python ENCYK_V10.py --collection <private-root> --help
python ENCYK_V10.py --collection <private-root> status
python ENCYK_V10.py --collection <private-root> run --config <config.json> --phase FOUNDATION --batch-id foundation-001 --limit 1000
python ENCYK_V10.py --collection <private-root> run --config <config.json> --phase MESH --batch-id mesh-001 --limit 600
python ENCYK_V10.py --collection <private-root> run --config <config.json> --phase MASSIVE --batch-id sciences-001 --limit 600 --plan encyk_v10/sciences-extension.json
python ENCYK_V10.py --collection <private-root> mission --config <config.json> --batch-id sciences-001 --offset 0 --limit 10
python ENCYK_V10.py --collection <private-root> import-enr --config <config.json> --mission <private-root>/missions/<id>/mission.zip --return-file <return.zip>
```

Remplacer les chevrons par les valeurs réelles avant exécution ; ce sont des exemples, pas un script PowerShell à coller tel quel. `--reuse-campaign` est disponible pour FOUNDATION ou MASSIVE, sous conditions de complétude, preuve de source et namespace unique. Les identifiants de lots acceptés par dev.1 sont minuscules alphanumériques et tirets, longueur maximale 31 ; `--limit` est borné de 1 à 100 000. `status` vérifie les reçus des lots terminés et affiche les métriques correspondantes ; ce n'est pas encore un audit de couverture de MESH ni de toutes les missions documentaires. Aucune nouvelle commande de conception n'est annoncée comme disponible dans cette révision documentaire.

### 10.4 Protection, performances et observabilité

Utiliser les index externes en lecture seule, les chemins explicitement configurés, les hashes et versions de preuves. Préserver les révisions exactes, les réserves et les logs sans multiplier les copies volumineuses. Les campagnes et routes sont bornées, interruptibles et reprises au point sûr. Ne pas effectuer de scan global répété par dossier. La mutualisation des sources doit être mesurée avant optimisation supplémentaire. Les mécanismes d'administration et d'archivage vérifié livrés par C3 doivent être réutilisés lorsqu'ils s'appliquent à la collection réelle, sans présumer que tous les tests historiques sont résolus.

Le suivi utile distingue notamment : 4 500 dossiers référencés, dossiers réellement définis, modèles vérifiés, dossiers planifiés, Kristals natifs produits, versions, identités source distinctes, appartenances, documents exacts, assertions, preuves, réserves, dimensions de connaissance documentées, diagnostics, usages autorisés. Les dénominateurs, dates et méthodes doivent être explicites ; aucun compteur de lots ne doit servir de jauge de complétude intellectuelle.

V9 comporte déjà des mécanismes SmartAudit, de santé et de mesure de performance ; réutiliser les portions appropriées au nouveau modèle de données. Ne pas transposer des compteurs ou des résultats V9 sur V10 sans vérification. Une interface de production V10 peut devenir utile après validation de la chaîne réelle ; ne pas développer d'abord une nouvelle Station ni un système de coordination sophistiqué.

## 11. État des capacités — base inspectée et cible

L'état ci-dessous est un résultat d'inspection statique, non un rapport d'exécution terrain. Les données locales de production ne figurent pas dans le snapshot.

| Capacité | Dev.1 observé | Système cible / décision |
|---|---|---|
| Catalogue UNESCO | Présent, 4 500 concepts | Réutiliser tel quel comme ossature initiale épinglée |
| FOUNDATION | Sélection indexée Q5, lots, réemploi | Étendre seulement selon besoins et disponibilité du socle |
| MESH sémantique | Expansion sortante par fréquence depuis les lots | Capitaliser les routes V9 et capacités Skope existantes, avec provenance et rattachement |
| MESH intellectuel | Pas d'implémentation dédiée identifiée | 4 500 dossiers candidats, définitions individuelles, modèles Arketype |
| Plans scientifiques | 8 thèmes, 4 ARK déclarés non vérifiés | Reprendre, vérifier et approfondir |
| Raccord MESH → MASSIVE | Condition : au moins un lot MESH terminé ; plan séparé | Consommer les plans individualisés de l'ossature |
| Acquisition Wikidata | Chaîne native par lots | Conserver et réutiliser |
| Appartenance multiple | Réemploi de campagne utile ; exclusion globale des QID en sélection ordinaire | Dissocier acquisition physique et pertinence par dossier |
| Acquisition Wikipédia | Textes exacts, révisions, lacunes | Conserver ; enrichir selon dimensions du Kristal |
| ENR documentaire | Export/import privé, projection conservatrice | Réutiliser, adapter le contexte de mission à la définition MESH |
| Conception via Arketype | ARK-01 générique pour MESH, modèles candidats des plans | Vérifier les modèles réels et les choix individuels |
| Contrôle natif | Appel au Framework v11 | Conserver et compléter les cas réels de régression |
| Qualification indépendante v11 | Non établie | Reportée, transparence obligatoire |
| Inventaire et archivage | Reçus et index privé ; capacités Manager externes rapportées | Raccorder selon les besoins, protéger le patrimoine existant |
| Lecture commune et multilingue | Pas de lecteur V10 dédié dans le snapshot ; FR/EN dans la chaîne | Consommation native via Integration Pack, diK et lecteurs existants |
| Réalisation éditoriale | Pas d'intégration native complète démontrée | Option d'exploitation via composants compétents |
| Distribution publique | Interdite par défaut dans les reçus | Autorisation distincte et explicite |

Le fichier `tests/test_v10.py` prévoit un parcours synthétique des trois phases, reprises, ENR et détection d'une altération de preuve. Il dépend de cinq dépôts externes explicitement configurés (`SKOPE_TEST_REPO`, `KRISTALIZER_TEST_REPO`, `ARKETYPE_TEST_REPO`, `KIT_TEST_REPO`, `FRAMEWORK_TEST_REPO`). Sans ces ressources, le test est ignoré ; il ne peut pas être compté comme réussi. Les tests historiques V9 ne prouvent pas à eux seuls la qualification de la cible V10.

## 12. Plan de réalisation — capitalisation, pas reconstruction

Le propriétaire a clôturé C2 et C3 et concentre le travail sur EncyKlopedia. Le plan est fini, orienté vers le patrimoine et ne nécessite pas de relancer les conversations parallèles. Il s'agit d'une séquence de travail d'EncyKlopedia, pas de nouveaux projets autonomes.

| Ordre | Intervention | Livrable / preuve de fin |
|---|---|---|
| 0 | Documentation cible | Présent document, README et référence dev.1 conservée |
| 1 | Vérifier les ressources strictement nécessaires | Catalogue épinglé, versions Arketype/Kit/Kristalizer, définitions GEN accessibles, lots existants identifiés |
| 2 | Amorcer l'ossature | 4 500 dossiers candidats uniques, 88 branches, relations et mappings préservés, reprise idempotente |
| 3 | Définir une branche pilote et diversifier les modèles | Dossiers réels de la branche Biologie ou une autre branche pertinente, choix Arketype vérifiés, dimensions individualisées, réemploi des plans existants |
| 4 | Raccorder MESH et MASSIVE | Plans lisibles par le consommateur réel, appartenance multiple conservée, sources réutilisables, traçabilité de la sélection |
| 5 | Produire et qualifier localement un pilote réel | Kristals natifs privés de structures différentes, textes et preuves, résultats de contrôle, lacunes et reprises explicites |
| 6 | Généraliser aux autres branches | Définitions et campagnes par vagues, enrichissement progressif, suivi des 4 500 dossiers et nouvelles extensions justifiées |
| 7 | Passer à l'exploitation | Patrimoine diversifié et dossier de transmission pour C1, sans attendre la complétude encyclopédique |

Le choix de Biologie comme pilote est une proposition technique, pas une obligation normative ; son catalogue est disponible et le plan scientifique initial la couvre. On ne commence pas par écrire 4 500 plans uniformes ni par exécuter MASSIVE sur tous les sujets. La création globale des dossiers peut être mécanique ; la définition intellectuelle ne peut pas être remplacée par cette mécanique. Chaque intervention doit exploiter ce qui existe et produire une capacité réutilisable ou du patrimoine réel. Aucun audit exhaustif, refactoring intégral, nouveau standard ou nouvel orchestrateur général n'est nécessaire avant le pilote.

## 13. Recette d'acceptation du système cible

Les scénarios suivants sont les critères fonctionnels à vérifier dans les tests réels. Les identifiants ci-dessous sont des repères de documentation, non des tests existants ni des résultats déjà obtenus.

| ID | Scénario et résultat attendu |
|---|---|
| M01 | L'amorçage sur le catalogue épinglé donne exactement 4 500 références candidates distinctes dans 88 branches et 7 domaines ; le second passage n'en duplique aucune. |
| M02 | Les 211 concepts sans mapping candidat conservent un dossier ; aucun QID n'est inventé. Les 4 289 mappings candidats conservent leur statut. |
| M03 | Les relations hiérarchiques et associatives restent accessibles avec provenance ; une hiérarchie documentaire n'est pas projetée automatiquement en ontologie. |
| M04 | Deux sujets de nature différente d'une même branche disposent de définitions et de structures appropriées ; les ARK-ID sont présents dans la version réelle et le plan passe le parseur existant. |
| M05 | Les huit plans scientifiques et les acquis GEN disponibles sont comparés et réutilisés lorsque compatibles ; leur origine et les modifications restent traçables. |
| M06 | Une entité découverte depuis le Human Mesh et une entité naturelle sans relation humaine peuvent toutes deux rejoindre l'ossature, sans relation humaine fabriquée. |
| M07 | Une même source exacte enrichit deux dossiers distincts sans nouvelle lecture injustifiée ; l'appartenance multiple et les preuves restent visibles. |
| M08 | MASSIVE consomme un plan de dossier défini ; un simple lot MESH terminé ne donne pas un feu vert global. Un autre dossier non prêt n'empêche pas un pilote prêt. |
| M09 | Un dossier est subdivisé ou réuni avec un autre par décision documentée ; les 4 500 références d'origine, versions et preuves restent retrouvables. |
| M10 | Une acquisition interrompue reprend avec les mêmes pins, ou refuse explicitement une reprise incompatible ; aucun reçu terminé n'est modifié. |
| M11 | Une citation Wikipédia exacte est importée avec son offset et son origine ; une proposition non représentable reste en réserve avec sa preuve. |
| M12 | Les contrôles natifs v11 passent sur les cas du pilote ; l'absence de qualification indépendante v11 est signalée. Aucun candidat n'est admis ni publié par défaut. |
| M13 | Le même Kristal est exploitable par les lecteurs compatibles et présente des références cohérentes ; les limites du lecteur sont déclarées, non corrigées dans le patrimoine par approximation. |
| M14 | Une réalisation éditoriale reste traçable à la version du Kristal ; l'absence d'article ou de traduction ne supprime pas le patrimoine natif. |
| M15 | Les métriques distinguent dossiers, identités, appartenances, documents, assertions et preuves ; le statut de couverture n'est pas déduit du seul nombre d'objets. |
| M16 | Une sauvegarde et sa restauration sont vérifiées avec les mécanismes disponibles ; un export public requiert une autorisation explicite et conserve les droits et attributions. |

### Critère de clôture du chantier MESH

L'ossature est en place lorsque les 4 500 dossiers candidats sont référencés de façon stable et reproductible, que la conception individuelle est opérationnelle sur un corpus réel diversifié, que les modèles Arketype choisis sont vérifiés, et que MASSIVE sait utiliser les plans prêts sans perte d'identité, de preuve ni d'appartenance multiple. La généralisation de la définition approfondie et de l'acquisition peut ensuite être continue ; elle ne nécessite pas de maintenir indéfiniment un chantier d'architecture MESH.

Le critère de réussite d'EncyKlopedia n'est pas un dossier par sujet vide, un compteur d'identités impressionnant ni la seule exécution d'une CLI : c'est un patrimoine effectivement structuré selon la nature de ses connaissances, sourcé, interconnecté, exploitable et préservé.

## 14. Instructions permanentes pour les IA intervenant sur V10

1. Lire cette documentation, la constitution en vigueur et les contrats réellement utilisés ; vérifier la version du dépôt et les ressources nécessaires à l'intervention.
2. Distinguer systématiquement l'architecture cible de l'état du code, des expérimentations et des capacités qualifiées.
3. Ne pas réimplémenter le catalogue UNESCO, les archétypes, les lecteurs indexés, la production native, le transport ENR, la qualification ou la résolution lexicale lorsque la capacité existe déjà.
4. Préserver l'identité et le statut de toute source, preuve, mapping, relation, version et connaissance ; traiter les incertitudes explicitement.
5. Préserver les lots immuables, les dossiers initiaux et les anciennes connaissances ; ne jamais réécrire un historique pour le faire correspondre à la cible.
6. Identifier la cause réelle d'un problème et le composant responsable. Ne pas corriger dans EncyKlopedia un défaut normatif par un format parallèle, ni modifier un composant externe sans besoin et décision explicites.
7. Ne pas attribuer uniformément ARK-01, ni inventer de QID/PID, de modèle Arketype, de donnée, de traduction, de statut de qualification ou de couverture.
8. Favoriser le développement autonome dans le périmètre EncyKlopedia. Ne pas réouvrir C2/C3 pour des améliorations facultatives ; documenter les dépendances réellement bloquantes et poursuivre les autres interventions.
9. Tester les changements sur des données réelles dès que les ressources sont disponibles, avec des tests synthétiques ciblés et des contrôles de non-régression proportionnés ; rapporter les tests ignorés et échecs, pas seulement les réussites.
10. Livrer des résultats concrets et réutilisables, avec les fichiers modifiés, preuves, limites, versions et prochaines actions. Une évolution de contrat ou de mission requiert un arbitrage explicite du propriétaire.

## 15. Sources de conception et traçabilité

La documentation s'appuie sur le snapshot fourni et sur les décisions de cette conversation. Les références ci-dessous sont des chemins dans le dépôt ou des documents de coordination, non des affirmations de disponibilité de dépôts externes.

| Référence | Usage dans cette révision |
|---|---|
| `encyk_v10/__init__.py`, `ENCYK_V10.py`, `encyk_v10/production.py` | Version, CLI, sélection, phases, reçus et contrôles actuels |
| `encyk_v10/documentary.py` | Acquisition documentaire, export/import, réserves et transport |
| `encyk_v10/sciences-extension.json` | Huit plans scientifiques, preuves et Arketypes candidats |
| `references/catalogue.json`, `references/provenance.json` | 88 branches, 4 500 concepts, relations, alias et mappings |
| `encyk_v9/references.py`, `encyk_v9/mesh.py` | Mécanismes historiques de découverte et fondation à examiner/réutiliser |
| `encyk_v9/codec.py`, `sdk.py`, `validation.py` | Transport et validation effectivement réutilisés par V10 |
| `docs/v9/01_CONSTITUTION.md`, `03_HUMAN_MESH.md`, `05_REFERENTIELS.md`, `06_ACQUISITION.md`, `07_PRODUCTION.md`, `10_PROJECTIONS.md`, `15_DECISIONS.md`, `16_ACQUISITION_AVANCEE.md`, `21_CONTRATS_NATIFS.md` | Acquis conceptuels et opérationnels V9 ; applicabilité V10 à vérifier |
| `tests/test_v10.py` | Parcours de qualification synthétique prévu, dépendances externes |
| `KRISTAL_ECOSYSTEM_AI_INSTRUCTIONS.md` et plan global V3 | Frontières de composants, intégrité, autonomie et anti-drift |
| Handoff de clôture C3 | Versions et capacités rapportées, limites v11 |
| Décisions du propriétaire dans cette conversation | Focus EncyK, diversité structurelle, 4 500 dossiers, MESH comme ossature avant MASSIVE |

Empreintes SHA-256 de la base inspectée :

- Snapshot ZIP : `0935da69f4982b1ebd7766786fcc2ff211d3fd5f50e71b0c8071e9dc7d165281`
- `references/catalogue.json` : `629d09de44d4ad3ca4c4ee00b977c027c471ce07e5df461593f2f107383aea3c`
- `encyk_v10/sciences-extension.json` : `29ebf1ce4a77b798347d03cfa2dff11c944179ed47b113a18c645c2f3479ea81`

**Limites de cette révision :** le catalogue Arketype détaillé, les définitions GEN, le code des cinq dépendances externes, les données de production locales et la constitution V1.1 intégrale ne sont pas fournis dans le snapshot. Aucun modèle Arketype nouveau n'est assigné, aucun dossier de production n'est généré et aucun code n'est changé par cette livraison. Les propositions relatives à l'organisation des dossiers, aux états de conception et au raccord MESH–MASSIVE devront être mises en œuvre dans les contrats existants, pas imposées comme un nouveau format natif. Les capacités non démontrées sont décrites comme des cibles.

---

**FOUNDATION apporte les acteurs humains de la connaissance. MESH organise l'ensemble du patrimoine à constituer. MASSIVE le remplit et l'enrichit. Les Kristals, selon le Framework et Arketype, en sont les unités intellectuelles durables.**


## Annexe opérationnelle — Capitalisation des capacités V9

La cible V10 préserve la sélection raisonnée SEL, le filtrage NOISE réversible et contextuel, les missions ENR riches en citations (70 000 mots visés, 80 500 en débordement, 60 documents ordinaires maximum), les corrections ciblées, la contre-analyse, la bibliothèque de ressources IA versionnée, les indicateurs de maturation et SmartAudit. La Station doit conserver les quatre espaces Produire, Explorer, Qualité, Administration, les transferts locaux et la reprise des missions. Le mode concentré et le mode distribué à dix postes restent des capacités utiles ; un seul opérateur et une seule conversation doivent suffire à l'exploitation. Les mécanismes d'intégrité, de reprise, de performance et d'administration V9 sont à réutiliser lorsqu'ils conviennent au patrimoine natif V10. L'ancien registre V9 ne devient pas une deuxième autorité.

Voir [DEV.3 cumulatif](DEV3_CUMULATIVE.md) pour les capacités effectivement implémentées, les limites et les instructions locales. Les fonctionnalités cibles ne sont pas des attestations de qualification.


### État DEV.4 — mise en service locale

Voir [DEV.4 cumulatif](DEV4_CUMULATIVE.md). La Station locale interactive, la bibliothèque de références épinglées, les profils de maturation et SmartAudit sont maintenant implémentés dans un premier périmètre opérationnel. Les tests externes, la qualification intellectuelle et native complète, le mode distribué et la production réelle restent distincts de cette réalisation.


### Mise à jour d’implémentation DEV.5 (non normative)

Les campagnes documentaires SEL–ENR suivent désormais un lot épinglé et reprennent les fenêtres sans dupliquer les missions. Les réserves de sélection et de couverture restent explicites. Les paquets de contre-analyse sont versionnés par empreinte des matériaux et les rapports sont consultables sans admission native. Le rapprochement par dossier préserve les preuves et versions de chaque proposition exacte ; il ne constitue pas une fusion de Kristals. Voir [DEV5_CUMULATIVE.md](DEV5_CUMULATIVE.md). La qualification sur les dépôts partenaires et la construction intellectuelle des 4 500 dossiers restent nécessaires.


## Actualisation de l’implémentation — DEV.6

La livraison DEV.6 capitalise les routes de découverte DIRECT, TITLE, GRAPH et HUMAN dans des fenêtres indexées par dossier, enrichit les missions de définition avec les références documentaires voisines et protège les retours fondés sur une définition périmée. Elle ajoute des rapports de lacunes opérationnelles et l’intégration facultative de NOISE aux campagnes SEL–ENR. Voir [DEV6_CUMULATIVE.md](DEV6_CUMULATIVE.md) pour les commandes, preuves et limites. Les véritables définitions individuelles, la couverture intellectuelle, la consolidation native et la qualification terrain restent des objectifs à réaliser.

## Actualisation d’implémentation — DEV.7 à DEV.9 (non normative)

DEV.7 apporte la progression indexée de FOUNDATION, la découverte persistante par branche et la route LINK, ainsi que le dossier de transmission pour consolidation. DEV.8 raccorde les observations aux campagnes SEL–ENR et prépare les compléments documentaires. DEV.9 fournit un pilote local par branche qui réutilise les définitions, acquisitions et campagnes existantes, propose une opération bornée à la fois, retrouve les missions en attente et documente les réserves. Voir [DEV7_CUMULATIVE.md](DEV7_CUMULATIVE.md), [DEV8_CUMULATIVE.md](DEV8_CUMULATIVE.md) et [DEV9_CUMULATIVE.md](DEV9_CUMULATIVE.md). Un premier passage opérationnel ne constitue ni une encyclopédie complète ni une qualification sémantique indépendante. Les définitions effectives suivant Arketype, la consolidation native et les essais terrain restent indispensables.

## Actualisation d’implémentation — DEV.10 (non normative)

DEV.10 vérifie les citations facultatives des références Arketype épinglées et fournit un paquet privé autonome de transmission des candidats et preuves pour consolidation. Voir [DEV10_CUMULATIVE.md](DEV10_CUMULATIVE.md). Ces contrôles ne constituent ni une sélection effective des 4 500 modèles, ni une qualification indépendante, ni une consolidation native.

### Qualification RC2

Les garde-fous locaux, la portabilité des archives de référence et le script de qualification groupée sont documentés dans [RC2_CUMULATIVE.md](RC2_CUMULATIVE.md). Aucun changement de mission, de contrat natif ou de classification.

### Complément de capitalisation V9 — RC4

Les missions SEL, ENR et de correction doivent rester autonomes grâce au SDK V9 embarqué et vérifié dans le manifeste. Le contexte Human Mesh fourni aux missions ENR est un contexte de référence borné, non une preuve documentaire. Les calibrations NOISE sont explicites, réversibles, limitées au lot et épinglées par campagne. Les compléments documentaires répétitifs sans gain observable demandent une dérogation motivée. Le réapprovisionnement reprend les pistes déjà découvertes et soumet les identités candidates à sélection explicite avant acquisition via MASSIVE. SmartAudit conserve les mesures réellement enregistrées et offre un export autonome sans corpus. La Station ne devient pas un lecteur sémantique concurrent de Konstellation. Les détails d’implémentation et les limites figurent dans RC4_CUMULATIVE.md.
