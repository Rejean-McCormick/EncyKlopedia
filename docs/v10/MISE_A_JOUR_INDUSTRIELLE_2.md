# RC4-INDUSTRIEL-2 — suite cumulative

Compatible avec le snapshot RC4 + TRANSFERT-UX-1 ou INDUSTRIEL-1 vérifié. Aucun partenaire, lot, retour, contexte épinglé ou mission existante modifié. Le registre de clôture reste l'autorité sur l'avancement.

## Capacités nouvelles

- Les nouveaux paquets ENR épinglent `workload`: mots, octets de corpus, Human Mesh, cadre sémantique, instructions, SDK, autres fichiers. Le manifeste et la bibliothèque externe sont exclus. Les scénarios 3/4/5 octets par token sont des calculs indicatifs, pas une mesure tokenizer ni une garantie de contexte. Aucun changement automatique du budget ou découpage des sources. Le rapport `AUDIT_CYCLE_001_CAPACITE.json` mesure les dix paquets réels fournis.
- `corpus-accounting` distingue les déclarations uniques par révision courante (processed, incomplete, blocked, no_relevant_claim, not_declared, mixed_declarations) sans arbitrer les déclarations divergentes. Un retour n'est pas une couverture exhaustive.
- `production-tick --inbox REPERTOIRE --scan-renamed` accepte les ZIP et JSON d'un répertoire dédié, même renommés. L'enveloppe et la mission originale sont contrôlées. Les variantes différentes restent en conflit, les fichiers non valides sont signalés. Les octets archivés sont revalidés et les fichiers source conservés. Ne pas activer le balayage intégral d'un dossier Downloads non dédié. Sans `--scan-renamed`, recherche nominale des retours attendus.
- `posts-enroll-batches --apply-active-noise` et `production-tick --apply-active-noise`: applique uniquement une calibration déjà explicitement activée au moment de créer une nouvelle campagne. Aucune règle activée automatiquement, aucune modification des campagnes existantes. L'option est aussi disponible dans la configuration des postes de la Station.
- Les campagnes de récupération NOISE ne sont plus assimilées aux premières passes lors de l'inscription automatique.

## Limites

Projection native complexe et consolidation restent bloquées par les contrats partenaires réels. Aucun retour ancien reprojeté nativement dans cette livraison. Le budget tokens réel, le découpage traçable, l'acquisition sans QID, la déduplication interlots avec conservation des appartenances, le passage direct ENR et le MESH intellectuel restent ouverts. Les tests de fixtures ne constituent pas une qualification Windows ni une qualification sur le dump réel. Pas de publication ni d'admission canonique.

## Vérification

Passe intermédiaire : 157 tests V10, 156 réussis, un externe ignoré, aucun échec. Version finale : 13 tests industriels sur dépôt installé et huit tests du répartiteur réussis. La dernière régression intégrale a été interrompue par le délai d’exécution, sans verdict final. Les avertissements SQLite observés lors de la passe intermédiaire restent à examiner. Installation depuis les deux états de départ et réinstallation idempotente vérifiées.
