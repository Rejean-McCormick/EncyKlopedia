# Recette terrain V9 DEV.7

Objectif : obtenir des preuves mesurées sur les index réels sans activer la production, sans intégrer de faits de test au patrimoine, et sans toucher aux générations existantes.

## Prévol automatique (une opération)

Extraire la livraison dans un répertoire neuf. `QUALIFIER_TERRAIN.ps1` vérifie le manifeste et appelle le programme Python `tools/qualify_environment.py`. Celui-ci crée une nouvelle génération indépendante dans `%LOCALAPPDATA%/EncyKlopediaV9/qualification/V9_DEV7_<horodatage>`. Il consulte les quatre ressources indexées en lecture seule, vérifie les plans d'accès, amorce Q42 si l'identité Q5 est confirmée, effectue deux fenêtres de 60 unités de découverte Éducation, lit jusqu'à trois révisions XML, compile la bibliothèque et demande une notice Wikidata au lecteur rapide. Aucune mission ni assertion n'est créée. Les fichiers de test sont conservés dans ce dossier séparé, sans suppression automatique.

```powershell
& .\QUALIFIER_TERRAIN.ps1
```

Les chemins par défaut sont ceux de `config.example.json`. Pour des chemins différents, fournir `-Config 'C:\chemin\config.json'`. Le lecteur brut facultatif emploie par défaut `py -3.13`, les localisateurs préexistants et le dump BZIP2 connu. Le programme ne reconstruit pas d'index et ne parcourt pas le dump entier. Une erreur d'accès devient un état individuel `ERROR`, `PARTIAL` ou `UNAVAILABLE` ; le ZIP peut être produit malgré des contrôles ouverts. Aucun statut `OK` n'est déduit de la seule présence du ZIP.

L'option `-Clipboard` réalise un aller-retour Win32 CF_UNICODETEXT et CF_HDROP sur un ZIP factice non sensible. Elle remplace le contenu du presse-papiers, sans essayer de restaurer le contenu précédent. Elle ne qualifie pas le collage de fichier dans ChatGPT.

Options facultatives (une seule invocation, sans installation automatique) :

```powershell
& .\QUALIFIER_TERRAIN.ps1 -Browser -Load -Clipboard
```

- `-Browser` tente le scénario Playwright sur un registre synthétique temporaire, avec Chromium, Chrome ou Edge installé. Playwright doit déjà être disponible pour `py -3`. Une dépendance absente ou un blocage administrateur donne `NOT_EXECUTED`. La recette force seulement une panne de presse-papiers dans le serveur de test, pas dans la Station réelle; elle ne prouve pas le collage dans ChatGPT.
- `-Load` exécute le benchmark synthétique 400 000 assertions + dix retours, sur un répertoire temporaire indépendant. Prévoir plusieurs Gio d'espace libre sur le volume temporaire. Les métriques sont jointes au même rapport; elles ne mesurent pas les corpus réels.
- `-Clipboard` est le contrôle natif décrit plus haut. Sans option, chacun des trois contrôles est explicitement non exécuté.

Le ZIP `ENCYK_V9_TERRAIN_*.zip` contient `terrain.json`, `SmartAudit.zip` (périmètre Éducation) et un manifeste SHA-256. Transmettre uniquement ce ZIP. Les chemins absolus, textes des sources et notices brutes ne sont pas inclus dans le rapport de terrain. Les agrégats de l'audit sont destinés au diagnostic privé.

## Recette restante après le prévol

| Exigences | Épreuve restante |
|---|---|
| Q35 Q37 Q62 Q64 Q71 | Navigateur réel : transmettre mission et bibliothèque, retour groupé, explorer une autre branche sans changer le mode, vérifier preuve et affichage sûr, suivre les états de file; scénario Playwright fourni dans `tests/test_dev4.py`. |
| Q44 | Lecture native des deux formats puis collage effectif dans une conversation, fichier et texte exacts; secours visible. |
| Q47 | Lecture d'une vraie notice BZIP2, puis cas d'index absent sur une configuration de test, sans déplacer l'index réel. |
| Q66 | Panne disque uniquement sur support de test isolé; absence de substitution, verrou et reprise explicite. Ne jamais saturer le disque de production. |
| Q69 | Plusieurs fenêtres sur les vrais index, toutes les familles de routes effectivement sollicitées, reprise après pause, mesure des coûts. Le prévol est un échantillon et ne suffit pas à clore Q69. |
| Q38 | Un SEL et un ENR Éducation authentiques, retour d'une conversation réelle, preuves vérifiées. |
| Q39 | Deux vagues ou plus de dix conversations dédiées UNESCO, retours désordonnés, affectations stables. |
| Q40 | Mesures de latences et volumes Windows, comparées à la charge synthétique documentée; ne pas confondre temps de génération et import réel. |
| Q42 | Contrats partenaires et autorités explicites; recette par les applications partenaires. Aucun identifiant canonique fabriqué. |
| Q75 | Compléments d'instrumentation, contrôles de portée et confidentialité sur un patrimoine réel. |

## Critère de passage en production

Les contrôles du prévol ne constituent pas une activation. Un pilote réel doit être initialisé dans une génération séparée, avec les seules identités humaines vérifiées et les référentiels. Ne pas importer le registre de qualification, ses candidats ni ses missions éventuelles. Conserver les 76 lignes de TODO et n'indiquer LOCAL_OK/ENV_OK que lorsque le scénario correspondant a été réellement exercé et sa preuve jointe.
