# EncyKlopedia V10 — RC2 cumulatif

Version `10.0.0-rc.2`, cumulative depuis DEV.1. Stabilisation locale après RC1, sans nouveau format de connaissance, sans modification de V9, du catalogue UNESCO ou des dépôts partenaires.

## Corrections de code

- Protection de la collection avant création de répertoires, import de partenaires ou démarrage de la Station : refus des racines/ancêtres du dépôt EncyKlopedia et des répertoires de code et références connus, des espaces de travail Kristal, du registre V9 par défaut `mesh.sqlite` (contrôle conservateur par nom) et du chevauchement avec les chemins partenaires/sources explicitement configurés. Un sous-dossier de données indépendant dans le dépôt reste possible ; privilégier une collection distincte. Ce contrôle ne détecte pas tous les registres V9 nommés autrement, ni toutes les données non déclarées. Le précontrôle produit un rapport même si un espace natif est refusé.
- Portabilité des références : rejet avant extraction des noms de périphériques Windows (`NUL`, `CON`, `COM1`, etc.), caractères interdits et espaces/points terminaux. Les noms Unicode valides sont préservés. Aucun remplacement silencieux de nom, aucune modification des références antérieures.
- Station : éviter que les interrogations d'historique sondent le verrou pendant le démarrage du propre travailleur ; les états du processus local font foi tant qu'il est actif. Refus explicite des actions HTTP mal formées. Le verrou OS et l'état inconnu après interruption restent en place.

## Installation et qualification

`INSTALLER_V10_CUMULATIF.ps1` : vérification des chemins de livraison et doublons, empreintes originales avant remplacement, sauvegardes vérifiées et `RECOVERY_MANIFEST.json` conservé, contrôle des restaurations et signalement des erreurs de rollback. Fermer Station et les producteurs avant installation ; aucune protection n'est promise contre une coupure de courant durant la copie, ni contre des modifications simultanées extérieures. Le manifeste de livraison contrôle l'intégrité, pas une signature d'auteur. L'installateur n'a pas été exécuté dans PowerShell ici.

`QUALIFIER_ENCYK_V10.ps1` : précontrôle local, puis suite V10 avec les cinq dépôts configurés. Les journaux sont conservés dans un dossier temporaire dédié. Les chemins des partenaires sont passés uniquement au processus de qualification et restaurés ensuite. Une réussite explicite du test partenaire est exigée ; les tests emploient des données synthétiques. Aucune acquisition massive ni modification des données de production. Les contrats et index réels devront toujours être qualifiés selon la recette terrain.

```powershell
& .\QUALIFIER_ENCYK_V10.ps1 -Collection $collection -Config $config
```

## Résultats effectivement obtenus

- RC1 d'origine : suite entière, 103 tests, 102 réussites, 1 ignoré, aucun échec (59,598 s dans ce conteneur).
- RC2 : sept nouveaux tests ciblés, tous réussis ; suite entière finale, 110 tests, 109 réussites, 1 ignoré, aucun échec (63,781 s). Le test `test_all_phases_and_enr` est ignoré faute des cinq dépôts externes.
- L'intégrité cumulative des fichiers est vérifiée séparément ; les tests V9 n'ont pas été réexécutés. Aucun code V9 ni catalogue modifié.
- Le temps synthétique de la suite n'est pas un benchmark des index industriels. Les scripts PS7 et l'ergonomie navigateur doivent être vérifiés sous Windows.

## Ce qui reste à faire sur le poste réel

1. Installer RC2 cumulatif sur le dépôt local exact, une seule fois.
2. Exécuter le précontrôle et la qualification synthétique avec les vrais partenaires.
3. Démarrer Station et importer les modèles Arketype/GEN autorisés, confirmer les définitions d'un échantillon diversifié.
4. Faire un premier passage privé FOUNDATION–MESH–MASSIVE sur les vrais index, puis SEL–ENR, revue, complément et transmission.
5. Vérifier la consolidation native effective avec les instruments existants, les performances et la restauration. Autorisation de publication distincte.

Aucune attribution des 4 500 Arketypes ni production de 4 500 Kristals natifs n'est revendiquée. La consolidation effective, la qualification sur données réelles, les capacités V9 non portées à équivalence (dont dix postes et presse-papiers Windows) et les seuils intellectuels demeurent à vérifier. Le prochain progrès utile dépend des ressources du poste réel, plutôt que d'ajouter une architecture parallèle. RC2 est candidate à la qualification, pas une certification industrielle.
