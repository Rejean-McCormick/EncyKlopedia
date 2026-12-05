# EncyKlopedia V10 — DEV.7 cumulatif

Version 10.0.0-dev.7. Mise à jour locale additive de DEV.6, conservant les modules V9, les références, les définitions et les lots privés existants. Aucun nouveau format natif ni publication.

## 1. FOUNDATION : progression par curseur

`foundation.py` reprend les points de progression des lots FOUNDATION effectivement terminés. Les checkpoints figurent dans `selection.json` couvert par le reçu immuable. Sur un index muni d'un accès inverse permettant la recherche par `subject_id`, la sélection suivante commence après le dernier identifiant effectivement parcouru, sans sauter les personnes encore non sélectionnées. Les candidats historiques `HUMAN_ROUTED` restent prioritaires si configurés. Leur identifiant maximal ne devient pas un curseur.

Le changement de génération d'index invalide l'ancien curseur. Pour un index dépourvu de l'accès requis, le comportement antérieur est conservé et identifié `COMPATIBILITY_SCAN`, sans gain revendiqué. Les lots en attente ne font pas progresser le curseur. L'épuisement observé est un résultat de parcours, non une mesure de couverture intellectuelle. L'ancien code et les anciens lots sans checkpoint restent compatibles. Les signatures utilisent le mécanisme V9 (chemin, taille et mtime), et ne constituent pas un hash intégral des dumps.

## 2. Découverte persistante par branche

`branch_discovery.py` utilise les routes DIRECT, TITLE, GRAPH et HUMAN de DEV.6, sans les réimplémenter. Une campagne fixe la branche, les références des dossiers, leurs définitions courantes, la génération des deux index et la taille des fenêtres. Elle se poursuit en une seule conversation et sans réimportation manuelle des curseurs.

```powershell
python ENCYK_V10.py --collection $collection discovery-create --campaign-id bio-01 --branch unesco.mt2.70 --config $config
python ENCYK_V10.py --collection $collection discovery-next --campaign-id bio-01 --take 10
python ENCYK_V10.py --collection $collection discovery-status --campaign-id bio-01 --deep
```

Les fenêtres sont écrites atomiquement dans `discovery-campaigns/<id>/windows/`. Chaque enregistrement conserve le curseur suivant, les candidats et le hash de son prédécesseur. Une invocation peut être reprise après interruption; elle ne supprime aucune fenêtre terminée. Le statut approfondi vérifie la chaîne disponible; il ne s'agit pas d'une signature cryptographique externe ni d'une protection contre la suppression de la fin du journal. Une modification des sources ou de la définition d'un dossier restant à parcourir nécessite une nouvelle campagne. Les dossiers déjà parcourus restent des observations historiques.

Le rapport de revue regroupe uniquement les coordonnées exactes (QID, page, révision), avec routes alternatives et réserves explicites sur la troncature. Les candidats ne deviennent pas automatiquement des identités attestées ni des assertions.

```powershell
python ENCYK_V10.py --collection $collection discovery-report --campaign-id bio-01 --dossier concept123 --output review.json
python ENCYK_V10.py --collection $collection mesh-work --branch unesco.mt2.70 --limit 10 --discovery-campaign bio-01 --output definitions.json
```

Remplacer `concept123` par un identifiant réel de la branche. L'option de contexte de découverte refuse les données devenues périmées. Les aperçus sont bornés et les données complètes demeurent dans le journal. L'intégration de cette option aux grandes campagnes reste à mesurer; elle peut relire le journal pour chaque dossier du paquet.

## 3. Route LINK

`link_discovery.py` reprend l'approche V9 à partir des liens internes présents dans le texte d'une révision Wikipédia déjà acquise et vérifiée. Les titres sont recherchés par index; les doublons de liens vers un même titre sont réduits au premier emplacement. Les pages ambiguës, absentes ou sans révision restent en réserve. Les QID ambigus ne sont pas choisis arbitrairement. Les espaces de noms contenant `:` sont ignorés, comme dans la route historique.

```powershell
python ENCYK_V10.py --collection $collection link-discover --batch-id $batch --page $page --revision $revision --config $config --limit 100 --output links-01.json
python ENCYK_V10.py --collection $collection link-discover --batch-id $batch --page $page --revision $revision --config $config --cursor links-01.json --output links-02.json
```

La route LINK est accessible indépendamment de la campagne par branche. Elle ne matérialise pas les nouvelles pages et n'alimente pas automatiquement SEL. Le texte source et l'index sont épinglés; les coordonnées produites restent candidates.

## 4. Préparation de la consolidation

`consolidation_handoff.py` exporte, pour un dossier, les références des candidats natifs et documentaires, leurs empreintes, les reçus, les groupes de propositions et leurs preuves. Les lots partagés non attribués, les artefacts incomplets et les versions historiques restent distingués. L'option `--include-history` est explicite.

```powershell
python ENCYK_V10.py --collection $collection consolidation-handoff --dossier concept123 --output handoff.json
```

Ce dossier de transmission ne réalise aucune fusion native. Aucun contrat d'importation Kristal Manager n'a été inventé ni vérifié. Les chemins sont relatifs à la collection privée d'origine.

## 5. Station

Les commandes précédentes sont accessibles depuis les formulaires de la Station locale. Les opérations passent par les mêmes commandes CLI, contrôles et verrous. Les formulaires n'exigent aucun accès distant ni plusieurs opérateurs.

## 6. Limites

Le test de chaîne avec les cinq partenaires reste dépendant de leurs dépôts réels. Les 4 500 définitions intellectuelles et leurs Arketypes doivent toujours être établis à partir des références authentiques. La consolidation native, l'intégration LINK→SEL, la couverture complète du Human Mesh, les benchmarks industriels sur les dumps locaux, la qualification Windows et visuelle restent ouverts. Le code V9 n'a pas été modifié. Les tests joints sont des preuves locales sur données synthétiques, pas une certification des partenaires.
