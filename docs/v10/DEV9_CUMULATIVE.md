# EncyKlopedia V10 — DEV.9 cumulatif

Version `10.0.0-dev.9`. Livraison locale cumulative depuis DEV.1. Les ressources UNESCO, les plans scientifiques historiques, les modules V9 et les contrats des composants partenaires sont préservés. Ce développement porte sur le parcours opérationnel de production par branche, sans nouveau moteur d'acquisition ni format natif.

## 1. Pilote de branche : un seul opérateur, une seule conversation

Le module `encyk_v10/branch_pilot.py` orchestre les capacités existantes. Le manifeste du pilote fixe la branche, l'empreinte du catalogue MESH et les limites de chaque opération. Il ne constitue pas un deuxième registre du patrimoine. L'état est reconstruit depuis les définitions courantes, les reçus des lots et les campagnes documentaires existantes. Les fichiers propres au pilote sont des instructions et états opérationnels (paquets de travail, réserves et pointeurs), conservés dans `branch-pilots/<id>/`.

Le pilote choisit d'abord les retours documentaires déjà attendus, puis les opérations documentaires préparables, puis les acquisitions admissibles, puis les nouvelles définitions. Une mission de définition déjà ouverte reste prioritaire jusqu'à son retour ou son annulation explicite. Une invocation de `pilot-next` effectue au maximum une opération bornée; aucun appel IA automatique, aucune publication, aucun lancement autonome en arrière-plan.

| État | Traitement |
|---|---|
| `DEFINE` | Préparer un paquet de définitions individualisées avec la bibliothèque et les références existantes. |
| `WAIT_DEFINITIONS` | Récupérer le même paquet, sans le recréer; transmettre à l'IA. |
| `SCOPE_ONLY` | Préserver une définition dont les prérequis (identité, Arketype, etc.) ne sont pas résolus. Reprendre via les outils MESH existants. |
| `ACQUIRE` | Appeler la file native existante sur un seul dossier; demander une configuration si absente. |
| `DOCUMENTARY` | Retrouver ou créer la campagne SEL–ENR et avancer jusqu'à la prochaine attente explicite. |
| `REVIEW_SHARED_BATCH` / `REVIEW_OTHER_PENDING_BATCH` | Ne pas attribuer arbitrairement les données d'un lot partagé ni dupliquer un lot déjà engagé. |
| `REVIEW_DOCUMENTARY` | Examiner les missions manuelles ou campagnes concurrentes; ne pas recréer automatiquement le travail. |
| `OPERATOR_DEFERRED` | Réserve motivée, liée à la version exacte de définition; possibilité de réactivation. |
| `FIRST_PASS_COMPLETE` | Premier passage borné terminé, pas de preuve de couverture intellectuelle totale. |
| `FIRST_PASS_WITH_RESERVES` | Premier passage atteint, mais sources ou couverture en réserve, ou manque documentaire. |
| `NO_AUTOMATIC_WORK_REMAINING` | Pas d'action automatisable par ce pilote; les réserves et travaux intellectuels demeurent à examiner. |

Le pilote n'impose pas de nouvel ordre de production global : FOUNDATION et MESH sémantique conservent leurs commandes propres. Une acquisition privée ciblée peut utiliser les contrats déjà disponibles. La production massive réelle et la maturation restent distinctes du premier passage borné.

## 2. Commandes PS7 (exemples)

Définir `$collection` sur la collection privée et `$config` sur la configuration locale des composants. Ne pas utiliser les chemins des dépôts comme collection. Initialiser MESH une seule fois si nécessaire.

```powershell
python ENCYK_V10.py --collection $collection mesh-init
python ENCYK_V10.py --collection $collection pilot-create --pilot-id bio --branch unesco.mt2.70 --definition-limit 20 --entity-limit 600
python ENCYK_V10.py --collection $collection pilot-status --pilot-id bio
python ENCYK_V10.py --collection $collection pilot-next --pilot-id bio --config $config
```

Lorsque l'état est `WAIT_DEFINITIONS`, le résultat fournit `packet_path` (fichier de travail épinglé). Avec `--output <nouveau-fichier.json>`, `pilot-next` exporte directement ce paquet s'il attend des définitions, sinon un rapport de l'opération. Transmettre le paquet à l'IA avec les références Arketype réelles et demander un tableau JSON comportant une définition par dossier. Ne pas inventer de QID ni d'Arketype. Les références de bibliothèque sont épinglées; utiliser les commandes `library-search` et `library-export` pour obtenir leur contenu lorsque nécessaire.

```powershell
python ENCYK_V10.py --collection $collection pilot-import --pilot-id bio --file retour-definitions.json
python ENCYK_V10.py --collection $collection pilot-next --pilot-id bio --config $config
```

Le retour doit couvrir exactement les dossiers du paquet; une définition non prête peut être `REVIEWED_SCOPE_ONLY` et expliquer la réserve. L'import utilise le garde de version de `mesh.import_definitions`, refuse les retours anciens et conserve la réponse par empreinte. La répétition du même import après réussite est idempotente tant que le paquet reste le dernier paquet actif. Si l'opérateur souhaite abandonner un paquet, l'annulation conserve les fichiers et son motif, sans effacer les définitions existantes.

Les états `WAIT_SEL_RETURN` et `WAIT_ENR_RETURN` fournissent le ZIP de mission existant. Employer les commandes historiques `import-sel` / `import-enr`, puis `pilot-next`. Si la préparation ENR ou une acquisition exige les partenaires, l'absence de configuration est indiquée, sans lancer de production simulée.

```powershell
python ENCYK_V10.py --collection $collection pilot-defer --pilot-id bio --dossier concept123 --reason 'Attente de ressources attestées'
python ENCYK_V10.py --collection $collection pilot-resume --pilot-id bio --dossier concept123 --reason 'Ressources disponibles'
python ENCYK_V10.py --collection $collection pilot-cancel-packet --pilot-id bio --reason 'Contexte à actualiser'
```

Les identifiants de dossier ci-dessus sont illustratifs. Une réserve de dossier s'applique uniquement à la définition courante et cesse de s'appliquer après modification de cette définition. Un dossier appartenant au paquet ouvert ne peut être reporté avant son retour ou son annulation. Aucun lot historique n'est supprimé.

`pilot-next --discovery-campaign <id>` permet de réutiliser un contexte de découverte frais pour un nouveau paquet de définitions ou une nouvelle campagne documentaire. Les contrôles DEV.7/DEV.8 restent applicables; un contexte devenu périmé doit être renouvelé. Un paquet ou une campagne déjà préparés conservent leur contexte initial. La route LINK, NOISE, les campagnes complémentaires et la contre-analyse restent disponibles dans les commandes existantes, sans répétition automatique ou exclusion irréversible.

## 3. Station et SmartAudit

La Station dispose d'un panneau « Pilote de branche » dans Produire. Créer le pilote une fois, puis utiliser Suivant. Le même identifiant se reporte dans les formulaires du panneau; les retours IA sont importés dans le pilote. Le bouton de téléchargement du résultat donne le paquet JSON de définition ou le rapport de l'opération. Les ZIP SEL/ENR sont récupérés via le mécanisme de téléchargement de missions existant. La Station reste sur localhost, sans Git ni diffusion distante.

SmartAudit standard inventorie les pilotes; SmartAudit approfondi contrôle les états et les réserves, à partir des reçus vérifiés. Une anomalie est signalée, non effacée. Le pilote ne certifie pas la qualité scientifique, ne fusionne pas les candidats natifs et n'autorise aucune publication.

## 4. Intégrité et limites

- Les IDs de lot dérivent du dossier et de l'empreinte de définition. Les limites d'une acquisition engagée restent épinglées par le producteur; ne pas les modifier pour forcer une reprise.
- Une seule campagne documentaire primaire existante est réutilisée. Si plusieurs existent, ou si des missions manuelles concurrentes existent, le dossier reste en revue. Les campagnes complémentaires sont conservées, mais le pilote ne les déclenche pas automatiquement.
- Les lectures vérifient les reçus et les missions existantes. Sur un patrimoine très important, le coût des scans doit être mesuré avant de proposer une indexation additionnelle. Aucune performance industrielle revendiquée.
- L'assistance à la définition n'est pas la définition intellectuelle de 4 500 sujets. Le catalogue réel Arketype et les acquis GEN restent nécessaires. Les partenaires absents empêchent la validation de la construction native de bout en bout.
- Le premier passage n'épuise pas les sources, ne remplace pas l'enrichissement progressif, ne qualifie pas la collection historique et ne remplace pas Kristal Manager pour la consolidation native.
- Installation cumulative depuis les versions compatibles DEV.1 à DEV.8 via le manifeste des empreintes. Fermer les processus EncyKlopedia avant l'installation. L'installateur refuse les modifications locales imprévues et ne touche pas aux données de production. Il reste à exécuter sous Windows.

## 5. Résultats de qualification locale

Suite cumulative `python -m unittest discover -s tests -p "test_v10*.py" -v` : 72 tests recensés, 71 réussis, 1 ignoré (dépendances partenaires explicites absentes), aucun échec. Après ajout du test HTTP du pilote, nouvelle exécution du module DEV.9 : 9/9 réussis, dont les 8 déjà inclus dans la suite. Au total 72 tests locaux distincts réussis et un ignoré. Les tests de reprise, refus des retours périmés, réserves, missions SEL existantes, import du retour et parcours HTTP exploitent de vrais fichiers temporaires et le transport local. L'appel d'acquisition native et le parcours ENR du nouveau pilote sont testés par délégation simulée; ils ne constituent pas une qualification des partenaires. Les tests historiques V10 des exporteurs locaux et de MESH sont conservés. Syntaxe JavaScript et compilation Python vérifiées. L'intégration externe, la qualification Windows, la validation visuelle et la production à grande échelle restent à réaliser.
