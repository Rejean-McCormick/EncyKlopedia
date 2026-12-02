# NOISE indépendant et multibranche

La calibration est un service de préparation documentaire, indépendant des réservations de production. Les règles appartiennent à une branche ; elles ne sont pas une liste noire universelle. Le module V8.15.2 permet jusqu'à dix branches par opération, parmi les 88, même lorsque des missions sont actives dans ces branches.

## Procédure de campagne

1. Dans le panneau V8.15.2, « Branches de la campagne » charge la sélection mémorisée si elle contient au plus dix branches.
2. « Calibrer + exporter les ZIP » lance la découverte de calibration puis l'export par branche. « Calibration seule » ne construit pas les ZIP ; « Exporter le stock existant » ne relance pas la découverte.
3. Chaque ZIP individuel contient un inventaire et jusqu'à 5 000 extraits stratifiés, le contrat de règles et ses instructions. Traiter indépendamment les ZIP par ChatGPT, sans considérer un échantillon comme une preuve de l'ensemble du graphe.
4. Sélectionner jusqu'à dix fichiers JSON `noise_rules.json` distincts (pas des ZIP de retour). Le champ `branch_id` identifie la branche indépendamment de la vue active. Une seule simulation par branche et par lot.
5. Examiner la simulation puis déclencher explicitement l'activation des règles compatibles. Une branche en échec n'annule pas les autres. Les règles sont re-simulées à l'activation ; si les règles actives ont changé depuis la simulation, refaire celle-ci.

Les ZIP et rapports sont enregistrés dans `%USERPROFILE%\Downloads\ENCYK_NOISE_V8152\<lot>`. Les bilans SEL groupés ne déclenchent aucune activation. Les tâches locales restent sérialisées ; les retours de production peuvent passer devant les tâches NOISE en fin de file, sans interrompre l'opération en cours. Les branches clôturées ou suspendues refusent les écritures ; l'export du stock reste possible. La protection globale `source_epoch` subsiste.

## Règles et apprentissage

Une règle associe précisément branche, concept, origine, ancre et chemin de propriété ; les contraintes P31/P279 peuvent délimiter les types. Préserver les routes alternatives, les candidats réservés et les SELECT/HOLD. Les règles de campagne sont additives selon l'identité de route/type ; la désactivation explicite reste dans le panneau historique. Les heuristiques lexicales doivent respecter les frontières de mots. L'incertitude de type ne doit pas être transformée en exclusion certaine.

Motifs SEL V8.8 : `SUBSTANTIAL_RELEVANCE`, `INSUFFICIENT_EVIDENCE`, `AMBIGUOUS_RELEVANCE`, `LEXICAL_NOISE`, `RELATIONAL_NOISE`, `WRONG_BRANCH`, `LOW_RELEVANCE`, `DOCUMENTARY_POOR`, `REDUNDANT`, `OTHER_REJECT`. Les anciennes décisions sans code restent `UNCLASSIFIED`. Seuls les bruits lexicaux/relationnels alimentent les suggestions apprenantes, avec famille exacte, au moins cinq pages et deux missions, 100 % de bruit observé et aucune contradiction SELECT/HOLD ou non classifiée selon le contrat V8.8. Suggestions ≠ activation.

## Reprise

Les lots et la file sont en mémoire ; les fichiers terminés restent sur disque. Après redémarrage, resimuler les retours avant activation. Si la calibration a réussi et l'export échoué, les candidats restent découverts : utiliser l'export seul. Ne pas relancer tout le stock ou annuler les missions par réflexe.
