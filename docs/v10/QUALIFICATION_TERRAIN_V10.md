# Qualification terrain V10 — procédure courte et progressive

Cette recette ne demande pas de reprendre les audits de C2/C3. Les validations doivent être réalisées sur le poste local avec les vrais partenaires, dans une collection d'essai neuve et distincte des sources et des collections de production. Ne pas lancer une production massive avant le premier passage réel. Les sources et données de production existantes ne sont pas modifiées par l'installation.

## 1. Installer et vérifier les prérequis

Fermer Station et tout processus producteur. Extraire uniquement la dernière archive cumulative et exécuter l'installateur PS7. Renseigner le véritable dépôt via `-Repo` si nécessaire. Ne pas modifier les empreintes pour forcer une installation sur des fichiers locaux inconnus. L'installateur ne lance aucune production.

Depuis le dépôt, utiliser une configuration V10 locale avec les chemins véritables (le fichier d'exemple V9 n'est pas la configuration V10). Clés : `skope`, `kristalizer`, `arketype`, `kit`, `framework`, `index`, `dump`, `wiki`, `direct`, `xml` et éventuellement `legacy_db`. Les cinq premières pointent vers les racines des dépôts partenaires. Les cinq suivantes pointent vers les fichiers locaux réels. Ne pas inventer leurs chemins.

```powershell
# Renseigner $collection (nouveau dossier de qualification) et $config (JSON local)
python ENCYK_V10.py --collection $collection terrain-check --config $config
if ($LASTEXITCODE -ne 0) { throw 'Précontrôle en échec' }
python -m unittest discover -s tests -p 'test_v10*.py' -v
if ($LASTEXITCODE -ne 0) { throw 'Tests en échec' }
```

Python 3.11 ou supérieur, SQLite FTS5. L'intégration synthétique avec les vrais producteurs peut être activée par les variables d'environnement `SKOPE_TEST_REPO`, `KRISTALIZER_TEST_REPO`, `ARKETYPE_TEST_REPO`, `KIT_TEST_REPO`, `FRAMEWORK_TEST_REPO`, en pointant sur les mêmes cinq dépôts. Un test ignoré n'est pas un test réussi. Les fixtures restent synthétiques.

## 2. Passage réel borné (privé)

Démarrer la Station via `DEMARRER_ENCYK_V10.ps1 -Collection $collection -Config $config`. Créer l'ossature MESH (4 500 dossiers, 88 branches, références et mappings candidats). Compiler les références Arketype effectives et les anciennes définitions GEN autorisées via la bibliothèque (si disponibles). Examiner les définitions d'une branche, choisir quelques dossiers intellectuellement différents et confirmer leurs modèles et leurs sources. Utiliser le pilote pour avancer un dossier à la fois ; retenir les réserves explicites. Contrôler que la répétition de l'initialisation n'ajoute aucun dossier.

Effectuer un lot FOUNDATION borné, examiner les identités humaines et la reprise, puis un lot MESH sémantique borné et la découverte par branche. Préparer MASSIVE à partir d'une définition approuvée. Vérifier les rapports natifs du Framework, les assertions, les sources et les identités ; la qualification indépendante v11 reste distincte. Préparer et importer un vrai retour SEL, puis ENR. Consulter les réserves, préparer une contre-analyse et une revue intellectuelle, et vérifier qu'un complément peut être préparé à partir d'une lacune réelle. Exporter un paquet de consolidation et vérifier son intégrité. Ne pas l'assimiler à une fusion native achevée.

## 3. Conditions pour étendre le pilote

- Provenance, identités et versions de définitions conservées ; révision Wikipédia exacte.
- Reprise sans duplication après interruption normale et après retour déjà importé.
- Aucun dossier hors scope ni admission canonique implicite.
- Les modèles Arketype sont confirmés dans le catalogue réel et adaptés à la nature des Kristals, pas uniformes.
- Parcours navigateur et transfert de fichiers utilisables sur le poste Windows ; les dix postes de V9 ne sont pas un prérequis au mode mono-opérateur.
- Diagnostic standard et approfondi explicable ; séparation entre couverture documentaire, revue intellectuelle et qualification native.
- Sauvegarde et restauration vérifiées avec les instruments existants de Kristal Manager, sur un lot de qualification.
- Mesures réelles : temps par fenêtre, mémoire, espace disque, coûts de lecture, reprise et rendement documentaire. Ne pas extrapoler les benchmarks synthétiques V9.

Si ces points sont satisfaits, poursuivre une branche réelle et élargir progressivement. Les opérations peuvent être séquentielles. Ne pas attendre la construction complète des 4 500 Kristals pour obtenir un premier patrimoine utilisable.

## 4. Capacités historiques à préserver, sans certification implicite

`TODO_V9.csv` recense 76 exigences : 62 `LOCAL_OK`, 10 `PARTIEL` et 4 `ENV_REEL` dans le contexte historique V9. Ce fichier est inchangé. Ces états ne sont pas des verdicts V10.

| Groupe V9 | Situation V10 DEV.12 / vérification à poursuivre |
|---|---|
| Identités, facettes, provenance, contradictions | Production privée et preuves préservées par reçus et dossiers ; consolidation native et représentation exhaustive des qualifications à vérifier. |
| Découverte et Human Mesh | Cinq routes adaptées ; couverture et performances sur index réels non qualifiées. |
| NOISE et SEL | Simulation contextuelle et sélection versionnée ; calibration, gestion complète des règles et décision terrain restent à vérifier. |
| ENR et correction | Transport V9, citations, réserves, correction et contre-analyse raccordés ; projection native de certains types encore conservatrice. |
| Production concentrée | Pilotes global et par branche ; vérifier la chaîne réelle et les retours IA. |
| Production distribuée, dix postes, imports groupés | Code V9 préservé ; portage équivalent dans V10 non démontré, facultatif pour l'opérateur actuel. |
| Bibliothèque, SmartAudit, maturation | Fonctions V10 et profils explicites ; les mesures historiques détaillées, la cohérence scientifique et la traçabilité native exhaustive ne sont pas intégralement qualifiées. |
| Station, presse-papiers, navigation | Station locale V10 et tests HTTP ; presse-papiers Win32 et ergonomie navigateur terrain non démontrés dans V10. |
| Robustesse, performance, sauvegarde | Empreintes et reprise de lots ; disque plein réel, tests de charge terrain et restauration patrimoniale restent à valider. |
| Projections et interopérabilité | Paquets privés autonomes ; qualification par les partenaires et exploitation réelle par les lecteurs restent à effectuer. |

Les 14 exigences historiques ouvertes sont Q35, Q37, Q38, Q39, Q40, Q42, Q44, Q47, Q62, Q64, Q66, Q69, Q71 et Q75. Les mécanismes V9 qui ne sont pas portés restent disponibles dans V9, sans revenir à son registre comme source native de V10.

## 5. Contrôles supplémentaires RC1

Dans la Station, compiler un petit paquet de références épinglées, vérifier son empreinte et sa recherche, puis fermer et redémarrer la Station après un travail réussi. Vérifier le retour de l’historique et du résultat. Sur un essai sans données précieuses, contrôler la récupération après interruption et l’absence de double travail ; consulter les reçus avant une reprise. Télécharger un paquet de consolidation privé depuis Administration et le contrôler via `verify-package`. Tester les gros paquets en CLI. Voir `RC1_CUMULATIVE.md`.

## 6. RC2 — commande de qualification groupée

Depuis le dépôt local, après avoir renseigné les chemins véritables :

```powershell
& .\QUALIFIER_ENCYK_V10.ps1 -Collection $collection -Config $config
```

Le script conserve le précontrôle JSON et les journaux de tests dans un dossier temporaire dédié. Il active les cinq chemins partenaires pour le test synthétique et refuse une réussite implicite si ce test est ignoré. Il ne lance pas de campagne sur les dumps ni de publication. La qualification réelle décrite en section 2 reste indispensable. Le précontrôle RC2 protège les répertoires de code connus, les espaces de travail Kristal, le registre V9 par défaut (`mesh.sqlite`) et les chemins partenaires/sources explicitement configurés ; conserver une collection distincte. Le script PS7 n’a pas été exécuté sur Windows dans cet environnement.

## 7. RC3 — transferts et références

Préparer les ressources réelles via `library-input-pack` (ou un paquet épinglé existant), puis compiler dans Station. Tester le transfert d’une mission SEL et ENR, ainsi que la bibliothèque, avec le presse-papiers Windows ; vérifier le mode manuel au besoin. Importer deux retours documentaires réels et vérifier que le rapport associe chacun à son identifiant exact. Rejouer un retour déjà accepté, puis un retour incorrect dans la collection de qualification. Voir `RC3_CUMULATIVE.md`. Pour l’exemple de configuration locale, consulter `config.v10.example.json`. Le reste de la recette terrain demeure inchangé.

## 8. RC4 — récupération des acquis V9

Sur une collection de qualification, extraire une mission SEL, ENR et de correction dans un dossier isolé, exécuter le SDK fourni puis importer les retours. Vérifier que le contexte Human Mesh ne modifie pas le scope des identités. Simuler une calibration NOISE étayée, activer puis désactiver le profil et vérifier l’immuabilité des campagnes existantes. Examiner les pistes d’une campagne et acquérir un petit ensemble explicitement sélectionné en utilisant le vrai Kristalizer. Vérifier la reprise du même lot. Exporter SmartAudit et vérifier ses empreintes, ses réserves et les mesures temporelles. L’export ne contient pas les corpus mais peut contenir des chemins et métadonnées locaux : examiner avant tout transfert. Voir RC4_CUMULATIVE.md.
