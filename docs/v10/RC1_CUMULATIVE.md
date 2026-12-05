# EncyKlopedia V10 — RC1 cumulatif

Version candidate `10.0.0-rc.1`. Base DEV.12, cumulatif depuis le snapshot initial DEV.1. Cette livraison est une candidate à la qualification locale, pas une version certifiée sur les vrais dumps. Local-first ; aucune publication, aucun Git, aucune modification de V9 ni des dépôts partenaires.

## 1. Station : historique durable et reprise

Les travaux de Station sont exécutés par le processus `encyk_v10.station_worker`, qui appelle directement la CLI V10. Les règles métier, verrous de production, reçus et validations demeurent ceux de V10. Le travail enregistre son identifiant et son résultat dans `station/jobs/`, avec `station/latest.json` pour le dernier travail. Le travailleur conserve un verrou OS distinct et inscrit son code de sortie indépendamment des requêtes HTTP. Une autre instance de la Station est refusée sur la même collection ; un travailleur déjà actif bloque un nouveau travail de Station. La Station attend la fin d'un travail en cours lors d'une fermeture normale. Un arrêt brutal n'est pas une garantie de poursuite : si ni résultat final ni travailleur actif ne sont établis, l'état reste `UNKNOWN_AFTER_RESTART`. Ne pas interpréter cet état comme une réussite ou relancer automatiquement l'opération. Examiner les reçus et reprendre via la commande ou le pilote existant. Aucun mécanisme de tuer de force une acquisition n'est ajouté.

L'historique affiche les 50 derniers travaux, leur état, leurs journaux et les résultats disponibles. Les travaux antérieurs à RC1 restent consultables ; l'ancien dernier travail peut ne pas être sélectionné automatiquement s'il n'existe pas de `latest.json`. Les fichiers et historiques ne sont pas supprimés. La récupération d'un travail en cours après une fermeture anormale s'appuie sur le verrou local ; la recette Windows doit confirmer le comportement du poste réel.

## 2. Bibliothèque : ressources Arketype, Framework et GEN depuis la Station

Le nouveau mode `library-compile --bundle` accepte une archive ZIP explicitement épinglée. Elle contient uniquement `REFERENCE_INPUTS.json` et les fichiers déclarés dans ce manifeste, sous `REFERENCES_NATIVES/` ou `REFERENTIELS/`. Le manifeste utilise le contrat existant `encyk.v10.reference-inputs/1` :

```json
{"format":"encyk.v10.reference-inputs/1","files":{"REFERENCES_NATIVES/arketype/catalogue.json":"<sha256 réel du fichier>"}}
```

Les chemins, empreintes, doublons, taille et ensemble de fichiers sont vérifiés avant extraction temporaire. Aucun fichier supplémentaire n'est accepté. La compilation réutilise ensuite le compilateur et l'index FTS5 existants. Le paquet est une ressource de référence et non une source de faits encyclopédiques. La tête de bibliothèque n'est modifiée qu'après compilation ; les versions précédentes restent disponibles. Inclure toutes les ressources souhaitées dans le paquet, car une compilation produit une nouvelle version complète et ne fusionne pas implicitement la tête précédente. La Station accepte les ZIP depuis Administration. La CLI historique `--inputs` et `--v9-bundle` reste disponible ; `--bundle` ne se combine pas avec ces modes.

```powershell
python ENCYK_V10.py --collection $collection library-compile --bundle $zipReferences
```

Les archives effectives Arketype et GEN n'ont pas été fournies ici ; il n'y a aucune attribution artificielle d'archétypes.

## 3. Export patrimonial depuis la Station

Administration permet de construire un paquet autonome pour un dossier, avec historique facultatif. Le moteur de consolidation déjà disponible vérifie les fichiers et écrit un ZIP privé ; la Station expose le téléchargement uniquement après réussite. Le serveur HTTP transmet le ZIP par flux, sans le lire intégralement en mémoire. Le navigateur peut encore le mettre en mémoire pour le téléchargement ; utiliser la CLI pour les très gros paquets. La vérification indépendante du paquet reste disponible via `verify-package`. Aucun paquet n'est une fusion native ni une autorisation de diffusion.

## 4. Qualification et résultats effectivement observés

- Six nouveaux tests RC1 : import des ressources, rejet des empreintes incohérentes, historique après redémarrage, état inconnu, exclusion de travail concurrent et parcours HTTP de bibliothèque/export privé.
- Après correction d'une course entre la fin du processus et la prochaine commande, les 6 tests RC1 et les 2 tests HTTP/Station DEV.4 ont réussi ensemble. Les 9 tests DEV.9 ont également réussi sur le code final (17 tests distincts ciblés au total).
- La suite globale a été interrompue par la limite d'exécution. Elle avait détecté le problème de synchronisation ci-dessus ; le test en échec est désormais réussi isolément. Ne pas présenter les 96 succès historiques DEV.12 comme une nouvelle qualification exhaustive RC1.
- Un test d'intégration partenaire reste ignoré faute des cinq dépôts. Python compile ; syntaxe JavaScript contrôlée. L'installateur PS7 n'a pas été exécuté sous Windows ici.
- V9 et catalogue UNESCO inchangés. Voir `QUALIFICATION_TERRAIN_V10.md` pour la recette locale et les capacités historiques restant à vérifier.

## 5. Décision de livraison

Installer uniquement cette archive cumulative sur le vrai dépôt local, après arrêt des processus et vérification des empreintes. Aucun changement des données de production. Ne pas chercher à multiplier les développements isolés : le prochain jalon est une qualification sur une collection d'essai privée, avec les cinq partenaires, le catalogue Arketype réel, des index réels, et un petit passage FOUNDATION–MESH–MASSIVE. L'ossature des 4 500 dossiers ne signifie pas 4 500 Kristals natifs terminés. La consolidation effective, les performances industrielles, l'équivalence des dix postes V9, le navigateur Windows et l'exploitation des résultats par les lecteurs restent à confirmer. La constitution et les scopes C2/C3 ne changent pas.
