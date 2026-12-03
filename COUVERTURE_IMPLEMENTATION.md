# V9 développement natif — livraison 7

**Candidat de qualification, pas la V9 finale.** Registre natif `encyk.v9.registry/3`, sans conversion d'acquisitions historiques. Les contrats des partenaires restent une frontière de qualification séparée. La livraison est autonome et contient le code cumulatif DEV.2 à DEV.7.

## Couverture fonctionnelle DEV.7

| Famille | Capacités livrées ou renforcées | Travail restant |
|---|---|---|
| F01 | Deux modes, affectations permanentes, 10 postes réels de fixture, transitions, pause, parcage, annulation SENT exceptionnelle confirmée | Recette Windows et UX, transition immédiate avec aperçu |
| F02 | Routes natives, expansion Mesh, tous concepts, stock admissible et réservations, raison de blocage, pas de boucle à vide en fin de découverte, réexamen motivé | Coûts effectifs des expansions et coûts des expansions réelles et progression détaillée |
| F03 | 300 SEL, ENR 70k/80,5k, 60 articles et grand article isolé, types/identités et ZIP bornés, SDK commun | Corpus et conversations réels, parcours clipboard Windows |
| F04 | Staging et reçus, lots, dix imports prioritaires, crash de processus avant/après commit, audit simultané | Charge combinée qualifiée en fixture; coupure physique et Windows |
| F05 | Pause/parcage, réexamen HOLD/BLOCKED motivé, annulation explicite READY/SENT, protection des preuves et garde zéro gain | UI avancée du travail conservé, transitions immédiates et profils de complément |
| F06 | Assertions exactes et facettes multiples, révisions, preuves et occurrences, conservation des contradictions privées | Reclassement justifié livré; consolidation sémantique approfondie et graphes de contradictions |
| F07 | Identités Q5, découverte humaine, voisinage, temps/lieux, pagination et relations inverses navigables, preuve et QID consultables; correction du refus erroné des objets-entités | Libellés multilingues et comptage externe instrumentés; alias exhaustifs, événements/rôles et calendriers plus riches, lecteur BZIP2 réel |
| F08 | P31/P279, types mixtes, alternatives, règle simulée/activation/réversibilité, lots indépendants, READY renouvelables | Échantillonnage de calibration plus riche, suggestions qualifiées, parcours groupé complet |
| F09 | Rendement, sections, contre-analyse export/import liée au corpus exact, déduplication | Sections et citations antérieures maintenant distinguées; statistiques approfondies; import inédit d'un rapport ancien nécessite réexport, plutôt qu'une obsolescence non vérifiable |
| F10 | Journal, triage, export ZIP CSV/JSON, pagination, correction ciblée et provenance conservée | Quarantaine opérationnelle plus riche, demandes abandonnées et UX |
| F11 | Six axes, historique, revues, objectif facultatif sans arrêt, dossier de revue démo et obsolescence | Jauges/axes approfondis, dossier de parcours éditorial complet, cadence et navigation |
| F12 | Catalogue, bibliothèque stable par hash, compilation explicite depuis fichiers natifs vérifiés (superposition sur bundle qualifié), index plein texte FTS5 | Qualification de l'ensemble des autorités externes |
| F13 | Verrou OS, registre étranger/corrompu refusé, latch d'écriture, contrôle d'un déverrouillage explicite, sauvegarde et vérification d'artefacts, récupération | Panne matérielle, disque plein réel, plan de reprise avancé |
| F14 | SmartAudit standard/profond, JSON/CSV/HTML/MD, agrégats cohérents et portée déclarée, audit concurrent | Durées par opération et échantillon sections livrés; instrumentation fine et exhaustivité restantes |
| F15 | Loopback, token, origin, MIME, ZIP borné, charge combinée 400k + dix imports et audit concurrent, temps et mémoire mesurés | Sécurité navigateur, corpus réel et Windows |
| F16 | Export privé générique avec preuves et facettes, inventaire fédéré lecture seule | Traceability Konstellation validé sur schéma natif; autres adaptateurs et qualification applicative partenaires. Pas de publication, pas de promesse d'intégration native déjà opérationnelle. |

## Points particulièrement importants

- Le validateur DEV.2 rejetait les objets-entités légitimes lors d'une seconde validation dépourvue de leur valeur. DEV.3 corrige ce contrôle et teste la véritable navigation inverse avec des preuves. Les identités hors scope restent refusées.
- Un échec I/O sur un retour n'est pas une décision documentaire. Le dépôt demeure RECEIVED; le fichier doit être restauré ou redéposé et la reprise explicitement effectuée. Tant que ce dépôt est absent, la protection contre un refill prématuré demeure.
- Le latch d'écriture local est persistant quand le support permet d'enregistrer le marqueur. Si le disque plein interdit toute écriture, le verrou reste en mémoire dans le processus. Au redémarrage, la vérification de santé est obligatoire. Le déverrouillage n'est pas une réparation et refuse les anomalies du registre/audit.
- Les rapports partiels filtrent les branches et concepts mais indiquent que les compteurs opérationnels et du registre sont globaux. Les observations de fichiers sont hors snapshot SQL.
- La bibliothèque compile uniquement les fichiers explicitement listés et hashés, sur la base commune, sans exécuter le contenu et sans changer le catalogue de génération.

## Qualification

`TODO_V9.csv` conserve exactement 76 lignes d'exigences et les références des tests réellement exécutés. LOCAL_OK signifie que le scénario local ciblé a été exercé; ce n'est pas une certification de toute la famille fonctionnelle. PARTIEL et ENV_REEL restent ouverts. `QUALIFICATION.txt` contient le journal de la suite complète DEV.6. Le benchmark synthétique DEV.3 à 400 000 assertions est terminé et intègre; ne pas confondre ses temps avec la latence d'une vague ChatGPT réelle. La syntaxe JavaScript est vérifiée; le test navigateur Linux est bloqué par la politique locale; Windows reste à qualifier. Aucun KQ/KP/KA/KS canonique créé, aucune publication autorisée.

## Delta DEV.4

- Réemploi explicite et idempotent des facettes avec preuve résoluble, justification et événement de provenance. Aucun fait, preuve, occurrence ou couverture n’est fabriqué.
- Bibliothèque compilée avec index FTS5 SQLite et recherche littérale; anciennes bibliothèques toujours accessibles après compilation refusée.
- Rendement: sections réellement présentes, citations de la mission et citations antérieures offertes dans le pack distinctes; N/D et signaux non normatifs.
- SmartAudit: fichiers opérationnels détaillés, limites de lignes, suppression des notes/payloads/chemins de diagnostic dans les exports standard; temps total de l’audit mesuré. Les métriques non instrumentées restent N/D.
- Dépôts groupés: descripteur durable avant ZIP; recovery respecte lot, ordinal et fermeture. Tests de crash processus avant/après publication et pendant refill.
- Konstellation: projection traceability native conforme au schéma épinglé, enveloppe privée séparée; pas de validation du renderer ni admission canonique.

## Delta DEV.5

- Schéma /3 neuf : index de libellés humains et index d’événements; pas de migration.
- Expansion Mesh sans plafond fixe par personne; reprise exacte entre fenêtres.
- Clipboard natif texte et ZIP avec empreinte contrôlée; exécution réelle Win32 ouverte.
- Compilation CLI par défaut et manifeste de bibliothèque initiale corrigés.
- Lecteur Wikidata isolé : racine corrigée, vérification du localisateur et de la provenance, test sur JSON non compressé.
- SmartAudit : chronométrage des opérations, découverte, échantillon ENR par section.
- Charge synthétique combinée 400k + 10k, audit concurrent, mémoire et plans indexés.
- Les autres partenaires exigent des autorités ou états natifs supplémentaires; aucune fabrication de KQ/KP/KA/KS.

Recette : 62 LOCAL_OK, 10 PARTIEL, 4 ENV_REEL; 117 tests réussis et un test navigateur non exécuté.

## Delta DEV.6

- SmartAudit : agrégats d’admissibilité conformes à Engine.stock, réservations globales, exclusions d’état disjointes; dénominateurs par reçu, mesures réelles disque et RSS si disponibles; version/schéma/instants et limites au manifeste; référence et bibliothèque vérifiées selon profondeur.
- UI : verrou de rafraîchissement asynchrone pour prévenir les initialisations concurrentes; états writer/direct/file distingués. Syntaxe JS validée; comportement réel navigateur reste ouvert.
- Prévol terrain : génération isolée, lecture seule des index, découverte et lecture XML échantillonnées, bibliothèque et lecteur brut; option clipboard Win32 sur ZIP factice. Test du parcours sur fixture, ressources intactes et rapport sans texte source.
- Aucun changement de schéma. La matrice garde toutes les exigences ouvertes qui nécessitent des mesures ou fonctions supplémentaires.

Recette DEV.6 : 62 LOCAL_OK, 10 PARTIEL, 4 ENV_REEL; 121 tests réussis, un scénario navigateur bloqué. Aucun résultat terrain ni partenaire n’est revendiqué.

Benchmark combiné DEV.6 réussi : `BENCHMARK_COMBINE_DEV6.json` (400000 + 10000 assertions, 10 retours, audit concurrent, 0 anomalie). Import 2,431 s; audit 4,852 s; génération synthétique initiale 44,829 s. Aucun résultat Windows revendiqué.

## Delta DEV.7

Reprise d'un lot interrompu par ses positions manquantes, clôture partielle explicite, contrôle serveur et snapshot cohérent du lot; mesures de traitement et d'attente par dépôt, agrégats distincts, rapports des retours indépendants. Une altération du staging est une anomalie de stockage qui protège les écritures et ne refuse pas la mission. Prévol étendu aux options navigateur, charge synthétique Windows et clipboard, sans intervention sur la production. Le scénario navigateur reste soumis à ses dépendances et à la politique locale. Les statistiques ne mesurent pas les manipulations humaines ni le temps des conversations. Aucun nouveau partenaire déclaré intégré. Schéma /3 inchangé.

Benchmark combiné DEV.7 : `BENCHMARK_COMBINE_DEV7.json`, 400 000 + 10 000 assertions, 10 retours, 0 invalide, 0 anomalie, 0 réservation résiduelle; import 2,687 s, audit concurrent 4,920 s. Synthétique Linux, pas de mesure terrain.

Recette finale DEV.7 : 128 scénarios unittest, 127 réussis, 1 non exécuté (politique navigateur), zéro échec. TODO : 62 LOCAL_OK, 10 PARTIEL, 4 ENV_REEL. Les six nouveaux tests ne suffisent pas à clore les exigences de terrain. La recette des options de prévol navigateur et charge utilise des doubles de test pour vérifier les statuts, et non une preuve d'exécution Windows.
