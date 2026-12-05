# EncyKlopedia V10 — DEV.12 cumulatif

Version `10.0.0-dev.12`, fondée sur le snapshot `znapshot_EncyKlopedia_12042155.zip` et la livraison DEV.11. Local-first. Cumulatif depuis DEV.1 ; aucune modification de V9, des catalogues UNESCO, des contrats natifs ni des dépôts partenaires. Aucune publication.

## 1. Compléments guidés par la revue intellectuelle

Une revue actuelle enregistrée par `intellectual-import` peut désormais orienter une campagne complémentaire. `intellectual-followup` fournit les dimensions explicitement partielles ou sans preuve identifiée, les indices non évalués (distincts) et les sources réellement acquises dans des lots attribués exclusivement à la définition courante du dossier. Une revue périmée exige une nouvelle revue. Les sources proposées ne sont pas réputées pertinentes par défaut ; les sources absentes doivent être acquises par les mécanismes normaux.

```powershell
python ENCYK_V10.py --collection $collection intellectual-followup --dossier $dossier --output $plan
```

Choisir les indices des dimensions à approfondir et les identifiants exacts des révisions à réexaminer dans un lot individuel. Exemple de syntaxe (variables à renseigner à partir du rapport, identifiants d'exemple seulement) :

```powershell
python ENCYK_V10.py --collection $collection intellectual-campaign --dossier $dossier --campaign-id complement-01 --batch-id $lot --dimension 0 --source wiki-en:10:20
python ENCYK_V10.py --collection $collection campaign-next --campaign-id complement-01 --config $config
```

Répéter `--dimension` et `--source` pour sélectionner plusieurs éléments. Le système refuse une dimension non évaluée, une source étrangère, un lot partagé ou une ancienne définition pour la création du complément. Les missions SEL puis ENR reçoivent `intellectual-context.json` et leurs instructions demandent l'approfondissement des dimensions, sans ajouter d'identités ou de prédicats à la portée autorisée. Le paquet est épinglé à la définition, à la revue historique, au reçu du lot et aux révisions exactes. Les missions restent réutilisables après un retour interrompu. Les compléments sur réserves de ce passage héritent du contexte intellectuel en limitant leur portée aux sources réservées. La nouvelle revue est explicite : un retour ENR ne modifie jamais automatiquement la maturation. Une campagne déjà engagée demeure un passage historique, même si une nouvelle définition ou de nouvelles preuves apparaissent ; créer un nouveau complément après revue actualisée. La production de nouvelles sources n'est pas déclenchée par cette commande.

Les deux commandes sont accessibles dans la Station, section Qualité. Le pilote existant et les imports SEL/ENR sont conservés ; aucun second moteur.

## 2. Diagnostics et coût des vérifications

SmartAudit standard recense les pilotes globaux et vérifie les empreintes des revues enregistrées ; l'état des revues est `NOT_CHECKED` tant qu'aucun audit approfondi n'a comparé leur contenu au matériel courant. L'audit approfondi distingue `REVIEW_CURRENT` et `REVIEW_STALE` et émet une anomalie de revue lorsque nécessaire. Les contrôles de pilotes et de revues portent sur la collection globale (le rapport le déclare), tandis que le profil de maturation respecte le périmètre choisi. Les états des pilotes sont des points de passage historiques, pas une évaluation scientifique.

Les reçus déjà vérifiés sont réutilisés dans un même appel d'audit et de construction de revue, et par l'export ENR pour le contexte des acquisitions précédentes. Pas de cache persistant dispensant des contrôles, pas de modification des lots. Le coût des vérifications redondantes est réduit ; aucun gain de performance réel sous Windows n'est revendiqué.

## 3. Précontrôle de l'environnement

`terrain-check` vérifie Python >= 3.11, SQLite FTS5, séparation des ressources et de la collection, présence de fichiers partenaires effectivement utilisés, schémas SQLite minimaux et marqueur de complétude de l'index Wikidata. Il relève l'espace libre sans imposer un seuil arbitraire. Il ne lance pas les partenaires, ne parcourt pas les dumps et ne qualifie pas le contenu ou la compatibilité des modèles Arketype.

```powershell
python ENCYK_V10.py --collection $collection terrain-check --config $config --output $rapport
```

Sans `--config`, les contrôles de base restent disponibles (`LOCAL_ONLY`). Avec blocage, le code de sortie est 2. `PREFLIGHT_PASSED` ne signifie pas que la production réelle fonctionne ; le pilote terrain reste nécessaire. La commande est aussi accessible depuis la Station. Aucun dossier de production n'est créé par le précontrôle. Le rapport peut contenir les chemins locaux : le conserver privé ou les masquer avant partage.

## 4. Recette terrain et limites

Voir `QUALIFICATION_TERRAIN_V10.md` pour l'ordre de reprise : installation unique, précontrôle, tests locaux, petit corpus isolé réel, puis une branche. Les 76 exigences historiques V9 restent dans `TODO_V9.csv` ; le tableau de cette recette identifie les capacités non démontrées dans V10. Ne pas confondre préservation du code V9 et portage intégral de ses comportements. C2/C3 restent clôturées : utiliser les contrats effectivement disponibles sans inventer de consolidation native. Les 4 500 dossiers candidats ne sont toujours pas 4 500 Kristals natifs définis et acquis.

Les résultats de test sont livrés à la racine de l'archive. Le test d'intégration partenaire nécessite les cinq dépôts externes. Le test HTTP local et la vérification syntaxique du JavaScript ne remplacent pas la recette navigateur Windows. L'installateur PowerShell est vérifié structurellement et par ses empreintes, pas exécuté ici.

**Résultat :** 95 tests réussis dans la suite cumulative (un ignoré), puis 19 tests ciblés sur le code final dont un nouveau, soit 96 tests distincts réussis. 58 fichiers dans le payload cumulatif. Empreintes compatibles DEV.1 à DEV.11.
