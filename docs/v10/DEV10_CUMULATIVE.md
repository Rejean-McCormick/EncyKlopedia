# EncyKlopedia V10 — DEV.10 cumulatif

Version logicielle 10.0.0-dev.10. Mise à jour cumulative de DEV.2 à DEV.9, fondée sur `znapshot_EncyKlopedia_12042155.zip`. Local-first, privé, sans Git, sans changement de contrat natif. Les modules V9 et le catalogue UNESCO restent intacts.

## 1. Vérification des références intellectuelles

Les 4 500 dossiers candidats restent distincts des Kristals natifs. La définition d'un dossier peut maintenant inclure un objet facultatif `archetype_evidence` :

- `library_sha256` : version historique exacte de la bibliothèque locale V10 ;
- `path` : chemin de la ressource de référence autorisée dans cette bibliothèque ;
- `sha256` : empreinte du fichier de référence ;
- `quote` : citation textuelle exacte contenant l'identifiant ARK sélectionné (au plus 4 000 caractères).

L'import vérifie la bibliothèque, le fichier, la citation et l'identifiant exact. Il refuse une citation fabriquée ou une référence périmée/introuvable. Une ancienne définition sans cet objet reste utilisable selon ses contrats antérieurs ; elle apparaît comme `DECLARED_REFERENCE_ONLY`. Une citation exacte ne prouve ni que le document est une autorité Arketype officielle, ni que le modèle est adapté au sujet : l'opérateur choisit les véritables ressources à importer, et le producteur natif reste responsable de ses contrôles. Aucun modèle ni mapping Arketype n'a été inventé.

Rapport de contrôle pour tous les dossiers, une branche ou un dossier :

```powershell
python ENCYK_V10.py --collection $collection definition-readiness --output $rapport
python ENCYK_V10.py --collection $collection definition-readiness --branch unesco.mt2.70 --output $rapportBranche
python ENCYK_V10.py --collection $collection definition-readiness --dossier concept123 --output $rapportDossier
```

Remplacer les variables et l'identifiant illustratif par les valeurs locales réelles. Le rapport est également disponible dans l'espace Qualité de la Station. Il distingue les définitions absentes, les modèles non sélectionnés, les références simplement déclarées, les bibliothèques non vérifiables, les citations invalides et les citations exactes vérifiées. Il ne modifie aucune définition. Le contrôle utilise un cache borné de bibliothèques historiques pour limiter les lectures répétées sans conserver toutes les archives en mémoire.

## 2. Paquet autonome de transmission pour consolidation

DEV.7 préparait un inventaire des références et des preuves. DEV.10 peut désormais transmettre les fichiers correspondants dans un ZIP privé autoportant, sans dépendre des chemins absolus de la collection d'origine. Le paquet conserve les références UNESCO, les définitions exactes, les bibliothèques épinglées lorsqu'elles sont citées, les lots natifs attribuables à un seul dossier, leurs reçus complets, les candidats documentaires, les retours, les preuves et les missions ENR correspondantes. Les lots partagés ne sont pas attribués arbitrairement au dossier. L'historique est optionnel et les versions sont séparées.

```powershell
python ENCYK_V10.py --collection $collection consolidation-package --dossier concept123 --output $archive
python ENCYK_V10.py --collection $collection consolidation-package --dossier concept123 --include-history --output $archiveHistorique
python ENCYK_V10.py --collection $collection verify-package --file $archive
```

Taille décompressée par défaut : 1 Gio. Une limite explicite `--max-bytes` peut être fournie, de 1 octet à 64 Gio. L'export est en flux, avec empreintes SHA-256, limite de nombre d'entrées, vérification des reçus, des références de définition et des chemins ; aucune extraction n'est effectuée par le vérificateur. Un fichier existant n'est pas remplacé. En cas d'erreur, le ZIP temporaire est supprimé. L'intégrité d'un paquet ne constitue pas une signature ni une preuve d'origine : comparer ses empreintes avec les éléments locaux de confiance avant exploitation.

Le paquet est un format de **transport EncyKlopedia**, pas un format natif Kristal ou un contrat d'import Kristal Manager. Il ne fusionne pas les assertions, n'admet pas de candidat dans le patrimoine canonique et n'autorise aucune publication. La consolidation effective doit utiliser les capacités réelles des outils patrimoniaux. L'export ZIP reste accessible en CLI ; la Station conserve l'export du rapport de transmission JSON.

## 3. Qualification et limites

Huit nouveaux tests ciblés exécutés et réussis : citations exactes, références historiques, refus des citations inventées, diagnostic de bibliothèque absente, export natif/documentaire, historique facultatif, corruption et chemins interdits, limite de taille et absence d'écrasement, CLI et commande Station (plusieurs vérifications dans certains tests).

La suite cumulative a été interrompue par la limite d'exécution après les groupes précédents réussis ; les groupes DEV.6, DEV.7, DEV.8, DEV.9 et MESH ont ensuite réussi séparément. Au total : 80 tests locaux distincts réussis ; un test d'intégration partenaire ignoré. Les tests utilisent des fixtures synthétiques lorsque les dépendances sont absentes. Compilation Python et contrôle syntaxique JavaScript effectués. Aucun test Windows ni test sur les dumps réels ; l'installateur n'a pas été exécuté sous PS7 ici.

Restent à effectuer : fournir les ressources Arketype réelles, définir effectivement les dossiers, qualifier les acquisitions natives avec Skope, Kristalizer, Arketype, Authoring Kit et Framework, vérifier les contrats réels de consolidation, effectuer la qualification Windows et mesurer les performances sur les données locales. Il n'est pas nécessaire de créer un autre moteur de production ou de rouvrir C2/C3 pour réaliser les opérations déjà prises en charge par leurs outils.

## 4. Installation cumulative

Fermer les processus EncyKlopedia. Extraire le ZIP de livraison et exécuter `INSTALLER_V10_CUMULATIF.ps1` dans PowerShell 7. Le paramètre `-Repo` accepte le chemin local exact. Le programme compare les empreintes, sauvegarde les fichiers remplacés et refuse les modifications locales non prévues. Aucun Git, déploiement, lancement de production ou écrasement des données de collection. L'overlay accepte les empreintes des versions DEV.1 à DEV.9 et peut être installé directement sur le snapshot de départ. Les copies des notes et tests précédents sont conservées.
