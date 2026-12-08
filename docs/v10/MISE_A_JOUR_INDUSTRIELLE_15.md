# RC4-INDUSTRIEL-15 — Index privé du Human Mesh compact

## Périmètre

L'index dérivé SQLite est indépendant de la projection compacte INDUSTRIEL-14.
Il ne modifie ni les cinq fichiers de code épinglés par cette campagne, ni les
partenaires, ni les sources Skope, ni les missions existantes. Il peut lire un
préfixe déjà commis pendant la projection. Une exécution `sync` prend un instantané
initial de `state.json` : elle ne suit pas indéfiniment les partitions à venir.
Sur Windows une concurrence réelle avec le producteur reste à qualifier ; les
lectures et la charge disque/CPU peuvent gêner la campagne. Ne pas lancer deux
indexeurs simultanément. Aucune tâche de fond, aucun envoi IA.

## Contrat opérationnel

- Une base séparée, choisie explicitement hors de `operational/human-global`.
- Les seules partitions admises sont celles nommées et épinglées dans le point de
  reprise. Une partition physique non encore commise est ignorée.
- SHA-256 du manifeste, du reçu, des fichiers gzip, de l'acquisition source et
  des trois documents natifs lus (graphe, crosswalk candidat et preuves).
  Les enregistrements originaux ne sont pas réinflés ni audités individuellement
  par cet index ; cette vérification appartenait à la projection INDUSTRIEL-14.
- Le graphe et les preuves sont rapprochés assertion par assertion ; Q/P sont
  issus du crosswalk candidat, les espaces de noms restent dans les résultats.
- Indexation des sujets acquis et des assertions principales entrantes/sortantes,
  y compris les assertions littérales sortantes. Les qualificateurs sont restitués
  avec l'assertion, mais leurs cibles ne sont pas indexées en sens inverse.
- Transaction par partition, reprise par manifeste, unicité des sujets acquis,
  refus d'un changement de génération. L'index ne fusionne aucune identité
  canonique. Aucun doublon de preuve JSON n'est stocké dans SQLite : pointeurs
  d'assertions uniquement.
- Requêtes bornées : 1–30 résultats par sens, au plus 1–20 partitions hydratées.
  Les preuves et assertions natives sont lues et revérifiées dans les fichiers
  compressés concernés, sans écrire un dossier natif décompressé. Le lecteur
  charge les trois documents JSON d'une partition en mémoire (limite de 512 Mio
  par document, pas une limite RAM globale) ; coût réel à mesurer.
- `INDEX_PARTIAL` distingue couverture incomplète et résultat vide ; même
  `INDEX_COMPLETE` signifie seulement que toutes les partitions prioritaires
  projetées ont été indexées. Les assertions filtrées/différées et les humains
  réserves restent hors de cet index. Le statut repose sur les reçus indexés,
  sans réaudit physique de l'ensemble ; les partitions consultées sont revérifiées.
- La réserve disque est contrôlée avant chaque partition, pas un quota dur.

## Commandes (depuis le repo)

```powershell
$python = 'C:\Users\rejea\AppData\Local\Programs\Python\Python313\python.exe'
$collection = 'D:\EncyKlopedia_V10\qualification\20261205_174710\collection'
$db = Join-Path $collection 'operational\human-global-index-v1\index.sqlite'
& $python -u -X utf8 -B -m encyk_v10.human_compact_index --collection $collection --db $db sync --max-shards 5 --min-free-gib 100
& $python -X utf8 -B -m encyk_v10.human_compact_index --collection $collection --db $db status
& $python -X utf8 -B -m encyk_v10.human_compact_index --collection $collection --db $db query --qid Q42 --limit 3 --max-proof-shards 3
```

`sync` sans limite rattrape le préfixe disponible au démarrage ; relancer pour
les nouvelles partitions. Les requêtes restituent les assertions, preuves,
qualificateurs, références, empreintes et namespace d'origine. Elles n'établissent
pas la vérité indépendante des observations Wikidata.

## Qualification

Six tests industriels nouveaux, avec vrais partenaires et sources synthétiques :
reprise et consultation bidirectionnelle sous verrou de projection tenu,
partition non commise ignorée, corruption et maintien du checkpoint, corruption
preuve/source refusée, changement de manifeste refusé, protection d'une base
étrangère et bornes. Qualification Windows et dimensionnement réels ouverts.
Pas encore de branchement automatique MESH/ENR, build Kit, consolidation Manager,
ni admission canonique. Le module Python `query` fournit la première interface
réutilisable ; les futurs consommateurs devront respecter leurs périmètres et
budgets existants. Ne pas modifier le producteur pendant sa campagne.
