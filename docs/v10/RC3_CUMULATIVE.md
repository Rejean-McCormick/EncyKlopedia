# EncyKlopedia V10 — RC3 cumulatif : finition avant terrain

Version `10.0.0-rc.3`. Cumulatif depuis DEV.1. Priorité au mode mono-opérateur, sans nouvelle infrastructure, sans Git, sans changement de V9 ni des partenaires.

## Finalisation effectuée

- Transfert de missions depuis la Station : vérification de l'identité et des empreintes du paquet, lecture des instructions existantes (`INSTRUCTIONS.md` ou `LIRE_MOI.md` pour ENR), réutilisation de `encyk_v9.clipboard.copy_windows` pour texte et fichier. Sur une plateforme sans presse-papiers natif ou en cas d'échec, les instructions sont affichées et le ZIP reste téléchargeable. Le transfert de la bibliothèque utilise la version épinglée vérifiée. Aucun appel distant ni envoi automatique à une IA.
- Import groupé des retours documentaires SEL, ENR, corrections et contre-analyses : sélection de fichiers, reconnaissance du type et de l'identifiant à partir de l'enveloppe interne, validation du paquet original, délégation aux importateurs existants. Les fichiers acceptés à l'étape de téléversement sont traités séquentiellement, avec un résultat par fichier ; un retour rejeté par l'importateur ne bloque pas les suivants. Un téléversement mal formé peut être refusé avant le lancement du groupe. Un groupe avec échecs retourne un code non nul et conserve son rapport. Pas de transaction globale ni d'annulation des imports réussis. Rejouer les mêmes retours utilise les garanties d'idempotence de leurs importateurs respectifs. Les définitions MESH et revues intellectuelles gardent leur procédure dédiée et leurs pins.
- Préparation des ressources : la commande `library-input-pack` calcule le manifeste et les empreintes à partir d'un répertoire temporaire **explicitement préparé par l'opérateur**. Seuls les fichiers autorisés placés sous `REFERENCES_NATIVES/` ou `REFERENTIELS/` sont pris en compte. Aucun parcours automatique des dépôts. Aucun modèle Arketype supposé. Compiler un paquet complet de références remplace la tête de bibliothèque ; les versions antérieures restent disponibles.
- Missions et bibliothèque : téléchargement local authentifié, diffusion du fichier côté serveur par flux ; les vérifications du contenu des paquets et les limites historiques de transport restent applicables. Refus des téléversements incomplets.
- Exemple de configuration locale V10 fourni, avec chemins à renseigner, sans inventer les emplacements des dépôts.

## Utilisation

Dans la Station : « Importer les retours dans l’ordre », « Copier mission (Windows) », « Télécharger la bibliothèque », « Copier la bibliothèque (Windows) ». En cas d'échec d'un transfert natif, utiliser le téléchargement du ZIP et les instructions affichées. Les échanges restent explicites et privés.

La commande CLI équivalente pour les retours documentaires est :

```powershell
python ENCYK_V10.py --collection $collection import-returns --config $config --file $retour1 --file $retour2 --output $rapport
```

La configuration est indispensable à ENR et aux corrections projetées nativement, pas à SEL ni aux contre-analyses. Les fichiers peuvent avoir été renommés ; l'enveloppe du retour reste l'autorité. Le rapport détaille les réussites et erreurs. Les erreurs détaillées des importateurs figurent également dans la console.

Pour préparer les références, créer un répertoire séparé et y copier uniquement les ressources autorisées. Par exemple, utiliser `REFERENCES_NATIVES/arketype/` et `REFERENCES_NATIVES/gen/` sous ce répertoire de préparation. Les noms des fichiers et leur contenu proviennent des ressources réelles du poste. Puis :

```powershell
python ENCYK_V10.py --collection $collection library-input-pack --directory $referencesPreparees --output $zipReferences
python ENCYK_V10.py --collection $collection library-compile --bundle $zipReferences
```

La compilation du même ZIP est aussi possible depuis Administration dans la Station. `config.v10.example.json` documente les clés ; remplacer les valeurs de démonstration par des chemins absolus réels, dans un fichier local distinct. Ne pas écraser les configurations existantes.

## Ce qui reste : liste de clôture

| Travail | Décision |
|---|---|
| Transferts IA et import groupé documentaire | Implémentés, validation Windows et retours réels à effectuer |
| Préparation des références | Implémentée ; importer les ressources réellement disponibles |
| Tests cumulatifs et empreintes | Réexécutés et vérifiés selon le bilan ci-dessous |
| Dix postes, production distribuée | Reportés volontairement : mode mono-opérateur suffisant ; V9 intacte |
| NOISE, calibration et règles avancées | Tester sur les vraies sources ; compléter seulement si un manque avéré apparaît |
| Projection native de propositions complexes et fusion native | Examiner les vrais contrats Kristalizer/Manager ; aucune fusion parallèle |
| Définitions individuelles, Arketype et dossiers sans mapping | Travail intellectuel de production sur les références réelles ; 4 500 dossiers candidats, pas 4 500 Kristals prêts |
| Human Mesh et MESH sémantique | Exécuter sur les index réels, vérifier la couverture et la reprise |
| MASSIVE et SEL–ENR | Premier passage borné et privé, puis une branche et enrichissement |
| Qualification partenaire et Windows | Installer, précontrôler, exécuter le script de qualification et la recette réelle |
| Charge, sauvegarde et restauration | Mesurer sur le poste avec les instruments existants ; pas de benchmark industriel inventé |
| Diffusion | Hors de ce chantier privé ; autorisation explicite et lecture effective nécessaires |

Ne pas rouvrir les chantiers C2/C3. La suite n'est pas un nouveau lot de développement spéculatif : elle est la qualification du code sur le poste, puis la production effective. Traiter uniquement les défauts réellement observés.

## Bilan des tests

- Suite cumulative intermédiaire RC3 : 116 tests exécutés au total, 115 réussites, un ignoré (`test_all_phases_and_enr`, cinq dépôts partenaires absents), aucun échec.
- Dernière version : sept nouveaux tests RC3 ciblés réussis, dont un test additionnel du nom réel des instructions ENR et contrôle de la préparation des références. Total de 116 tests locaux distincts réussis sur les deux exécutions ; pas de nouvelle réexécution intégrale après ce dernier ajustement ciblé. Tests de presse-papiers par délégation simulée et secours manuel ; Win32 non exécuté.
- La suite V9 n'est pas requalifiée. Son code et le catalogue UNESCO sont inchangés. Les tests synthétiques ne qualifient ni les vrais dumps, ni les contrats externes, ni la richesse intellectuelle, ni le fonctionnement Windows.
- Les scripts PowerShell sont fournis mais non exécutés ici. La compatibilité cumulative des empreintes est vérifiée statiquement.

Installer uniquement RC3. Utiliser `QUALIFIER_ENCYK_V10.ps1` et `QUALIFICATION_TERRAIN_V10.md`. Aucun lancement automatique de MASSIVE, aucune admission canonique et aucune publication.
