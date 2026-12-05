# EncyKlopedia V10 — DEV.8 cumulatif

Version `10.0.0-dev.8`. Livraison locale cumulative à partir de DEV.7. Les modules V9, le catalogue UNESCO, les plans scientifiques historiques et la spécification du système cible sont conservés. Aucun nouveau format natif ni changement des composants partenaires. Les résultats demeurent privés.

## 1. Relier la découverte aux campagnes SEL–ENR

Le module `discovery_context.py` assemble les observations de la campagne de découverte par branche et, facultativement, un aperçu LINK des révisions déjà acquises. Il exploite les moteurs DEV.6/DEV.7 existants sans recréer leurs routes. Il exige une campagne de découverte terminée pour le dossier, non périmée, et un lot attribué exclusivement à ce même dossier et à cette même empreinte de définition. Une campagne effectuée avant une modification de définition doit être renouvelée pour servir de contexte courant.

Les correspondances de pages sont strictement liées au couple page/révision. Les observations GRAPH/HUMAN sans page peuvent être présentées avec un document dont le QID est déjà attesté dans le lot; elles portent la marque `ATTESTED_BATCH_QID_ONLY`. Ce n'est ni une équivalence nouvelle, ni la preuve d'une assertion. Les correspondances de QID ne remplacent jamais une révision différente. Les pistes non acquises restent en réserve, visibles dans le rapport intégral, et n'élargissent pas la sélection ni les identités autorisées par ENR.

Exemple (les identifiants sont illustratifs, `$collection`, `$config` et `$batch` sont à définir localement) :

```powershell
python ENCYK_V10.py --collection $collection campaign-create --campaign-id doc-01 --batch-id $batch --discovery-campaign bio-01 --dossier concept123 --link-config $config
python ENCYK_V10.py --collection $collection campaign-context --campaign-id doc-01 --output pistes-01.json
python ENCYK_V10.py --collection $collection campaign-next --campaign-id doc-01 --config $config
```

`--link-wiki` permet de fournir directement l'index Wikipédia au lieu de `--link-config`. Ces deux options sont mutuellement exclusives. Sans l'une de ces options, seules les observations de la campagne par branche sont incluses. L'aperçu LINK est limité aux 20 premières sources du lot et à 100 cibles par source au maximum; les curseurs, lacunes et indicateurs de troncature sont préservés. Ce n'est pas une exploration exhaustive. La commande indépendante `link-discover` de DEV.7 conserve son usage pour les recherches plus longues.

Le contexte intégral est enregistré sous `document-campaigns/<id>/discovery-context.json`, avec empreinte logique dans le manifeste de campagne. Chaque mission SEL reçoit le contexte de ses sources seulement; la mission ENR reprend ce contexte filtré depuis la mission SEL vérifiée. Les observations extérieures au corpus restent accessibles via `campaign-context`. Aucune nouvelle source, identité ou assertion n'est admise automatiquement. Les nouvelles pistes doivent être examinées et acquises au moyen des instruments et contrats existants avant un nouveau lot privé.

## 2. Campagnes complémentaires bornées

`campaign-status` affiche maintenant `followup_sources`, qui associe les sources encore en réserve à la raison observable (`SEL_HOLD` ou état ENR de couverture non achevé). Une campagne complémentaire distincte peut cibler exactement ces sources après la fin du premier passage du même lot :

```powershell
python ENCYK_V10.py --collection $collection campaign-status --campaign-id doc-01
python ENCYK_V10.py --collection $collection campaign-create --campaign-id doc-02 --batch-id $batch --followup doc-01
python ENCYK_V10.py --collection $collection campaign-next --campaign-id doc-02 --config $config
```

Le nouveau manifeste contient la référence du parent, son empreinte, l'ordre d'origine des sources et les réserves. Le contexte de découverte déjà épinglé est réutilisé sauf si un autre contexte est explicitement fourni. Les options NOISE peuvent être spécifiées sur la nouvelle campagne; elles ne sont pas automatiquement héritées. Les sources déjà traitées ou explicitement rejetées ne sont pas réintroduites automatiquement. Les raisons accompagnent la mission SEL puis la mission ENR. Les connaissances antérieures sont toujours fournies par le mécanisme `prior_context` existant, dans les limites documentées. Une campagne sans réserve, non terminée ou d'un lot différent ne peut pas servir de parent. Les corrections de citations et les contre-analyses restent traitées par les outils spécialisés DEV.3/DEV.5; une lacune de couverture ne mesure pas la vérité ni la richesse intellectuelle.

Les campagnes antérieures restent compatibles. Aucun manifeste historique n'est réécrit par l'évolution du logiciel. Les retours existants sont relus et contrôlés; les nouvelles informations de progression sont dérivées de leurs états.

## 3. Reprise, coûts de lecture et configuration

Si une interruption a laissé un retour SEL écrit mais pas le résultat, `campaign-next` réutilise le retour enregistré et le validateur d'origine pour terminer l'importation, sans recréer la mission. Une réponse absente reste en attente; une réponse conflictuelle ou altérée n'est pas remplacée. Ce mécanisme ne constitue pas une réparation automatique des résultats natifs.

`operations.documentary_receipt` permet de lire directement le reçu d'une mission ENR précise. Le parcours d'une campagne ne re-hashe donc plus tous les candidats documentaires des autres campagnes à chaque étape. Les reçus concernés et les empreintes des sources restent vérifiés. Les inventaires et audits globaux conservent leurs contrôles complets. Le CLI vérifie toujours les reçus des lots d'acquisition: aucune promesse de performance industrielle sans benchmark réel.

`campaign-next` ne charge les cinq dépôts partenaires que lorsque la prochaine opération est réellement la préparation d'une mission ENR. Une préparation SEL, une attente ou une campagne terminée peuvent être consultées sans configuration partenaire complète. Les autres commandes de production conservent leurs préconditions.

## 4. Station et SmartAudit

La Station expose les paramètres de découverte facultative, l'aperçu LINK, la campagne précédente et le bouton d'export des pistes/réserves. Elle utilise les mêmes commandes et contrôles que le CLI. SmartAudit standard inventorie les campagnes sans prétendre vérifier leurs missions; SmartAudit approfondi vérifie leurs états et signale les incohérences de métadonnées comme réserves opérationnelles. Un audit global d'intégrité qui détecte une altération de reçu conserve son comportement bloquant. Les six axes de maturation ne changent pas de signification. Aucune qualification scientifique n'est inférée.

## 5. Qualification et limites

Les tests DEV.8 couvrent les cinq routes sur des index synthétiques, les limites de périmètre, la non-admission de pistes, l'empreinte du contexte, l'export ENR réel sur corpus synthétique, la campagne complémentaire, la reprise après interruption, l'audit et le raccordement CLI/Station. Les résultats cumulatifs exacts figurent dans `TESTS_V10.txt` dans l'archive de livraison.

Les 4 500 définitions effectives et leurs Arketypes doivent encore être produits et vérifiés avec les références authentiques. Les cinq dépôts partenaires, les dumps de production, le corpus GEN, Windows et les essais visuels restent nécessaires pour la qualification finale. Le moteur de consolidation native n'a pas été inventé; la transmission DEV.7 demeure le mécanisme prévu. L'exécution de la chaîne complète avec les partenaires reste non démontrée. Aucun déploiement ni opération distante.
