# EncyKlopedia V10 — DEV.5 cumulatif

Version : `10.0.0-dev.5`. Base : snapshot local `znapshot_EncyKlopedia_12042155.zip` + intégralité des overlays DEV.2 à DEV.4. Aucun changement des modules V9 ou des dépôts partenaires. Aucun accès aux véritables données de production. Le système cible reste décrit dans `SYSTEME_CIBLE.md`.

## 1. Campagnes documentaires suivies

Le nouveau module `encyk_v10/campaign.py` organise une première passe documentaire d'un lot privé existant. Il réutilise le transport, les sélecteurs et les validateurs existants. Il n'invoque pas d'IA distante ni n'importe automatiquement une réponse.

- Épingle le reçu du lot, l'ordre des révisions documentaires et les tailles des fenêtres SEL/ENR.
- Prépare un SEL, attend son retour, puis prépare les ENR successifs sur les sources sélectionnées. La fenêtre ENR utilise le décalage effectif retourné par l'exporteur (notamment lorsque le budget de mots raccourcit le lot).
- Identifiants de missions déterministes pour cette campagne ; après interruption, la mission déjà exportée est réutilisée. Une reprise ne génère pas une nouvelle mission pour le même emplacement.
- Une absence de décision reste HOLD. Une route rejetée n'annule pas une autre route explicitement sélectionnée. Aucun changement du moteur de sélection V9.
- Un premier passage avec HOLD, couverture incomplète, bloquée ou non déclarée se termine `FIRST_PASS_COMPLETE_WITH_RESERVES`, pas avec un faux statut de complétude. Un premier passage sans réserve déclarée n'établit toujours pas la maturité intellectuelle.
- Les campagnes sont séquentielles : une seule réponse attendue à la fois. Pour une nouvelle passe ou une autre configuration de fenêtres, employer un autre identifiant. Pas de réécriture d'un résultat précédent. NOISE reste une aide de simulation distincte (pas encore un paramètre de campagne automatique).

Commandes (remplacer les exemples de chemins par les chemins locaux réels) :

```powershell
$collection = 'D:\EncyK-private'
python ENCYK_V10.py --collection $collection campaign-create --campaign-id biology-doc1 --batch-id biology-01 --sel-limit 300 --enr-limit 10
python ENCYK_V10.py --collection $collection campaign-next --campaign-id biology-doc1
# Télécharger le paquet indiqué, réaliser SEL, puis utiliser le retour réel :
python ENCYK_V10.py --collection $collection import-sel --mission <mission.zip> --return-file <return.json>
python ENCYK_V10.py --collection $collection campaign-next --campaign-id biology-doc1 --config <config.json>
python ENCYK_V10.py --collection $collection import-enr --config <config.json> --mission <mission.zip> --return-file <return.json>
python ENCYK_V10.py --collection $collection campaign-status --campaign-id biology-doc1
```

Les éléments entre chevrons sont des paramètres à remplacer, pas des commandes directement copiables. `campaign-next` sans configuration sait préparer SEL et présenter l'état, mais exige les partenaires pour préparer ENR. La construction native exige toujours les outils externes réels.

## 2. Contre-analyse documentaire

`counter_review.py` reprend le principe historique V9 de revue épinglée par empreinte, adapté aux candidats V10 privés. Un paquet contient la mission source exacte, le retour original, les réserves, la couverture et l'audit documentaire. L'import vérifie l'identité du paquet, ses empreintes, les bornes des observations, le rattachement aux sources et l'absence d'admission/publication. Les rapports sont conservés par empreinte, jamais appliqués automatiquement. Le statut `CURRENT_MATERIAL` signifie que le rapport concerne les mêmes matériaux, pas que l'analyse est vraie, complète ou effectivement indépendante. Une revue doit déclarer son auteur, sa méthode et ses limites.

```text
review-enr --mission-id ENR-...
import-review --mission <review.zip> --return-file <review-return.json>
review-status --mission-id ENR-...
```

Ces commandes sont à préfixer par `python ENCYK_V10.py --collection <private-root>`. Le format du retour est défini dans `INSTRUCTIONS.md` du paquet. Les corrections restent des missions distinctes ; une observation ne change aucune assertion native. Les limites du transport ZIP V9 s'appliquent aussi aux paquets de revue.

## 3. Continuité documentaire entre lots et versions

`document_quality.prior_context` peut maintenant reprendre des propositions de lots antérieurs lorsque les deux lots partagent un dossier logique et que la révision documentaire et son empreinte sont identiques. Les références de mission et de lot d'origine sont conservées. La limite de taille du contexte reste en vigueur. Ce contexte n'est pas une admission native : les anciennes propositions doivent être réexaminées suivant le nouveau périmètre et les identités/propriétés autorisées. Aucune propagation automatique à un dossier sans rattachement commun.

## 4. Préparation de la consolidation

`dossier_evidence.py` fournit un registre dérivé par dossier. Il référence les candidats natifs et groupe uniquement les propositions documentaires exactement identiques (sujet, prédicat, objet, énoncé et contexte). Toutes les occurrences, citations, offsets, empreintes et versions d'origine restent présentes. Les lots multi-dossiers sont signalés sans attribution automatique. Par défaut, seules les acquisitions associées à la définition courante sont rapprochées. L'option historique conserve les versions et ne les déclare pas équivalentes. Ce registre n'est pas un nouveau format Kristal ni une fusion sémantique ; Kristal Manager et les contrats Framework restent compétents pour la consolidation native.

```text
dossier-evidence --dossier <concept-ID> --output <rapport.json>
dossier-evidence --dossier <concept-ID> --include-history --output <rapport-historique.json>
```

## 5. Station locale

Les nouveaux formulaires pilotent les mêmes commandes CLI et les mêmes verrous. Créer une campagne, préparer/reprendre la mission suivante, consulter l'état dans la console, importer un retour SEL/ENR ou une contre-analyse, télécharger un paquet `REV-...`, exporter un rapprochement par dossier. Les échanges restent locaux et explicites. Aucune orchestration distante ou application parallèle. La qualification graphique en navigateur réel et le parcours Windows ne sont pas effectués ici.

## 6. Qualification et limites

Huit nouveaux tests ciblés sur des fixtures locales. Ils comprennent notamment l'exporteur ENR réel avec deux fenêtres sur des index SQLite synthétiques, la reprise sans nouvelle mission, les réserves HOLD, les paramètres épinglés, les rapports de contre-analyse, la réutilisation documentaire avec empreinte identique et le refus d'attribution d'un lot partagé. Les résultats natifs utilisés dans ces tests sont des fixtures, et non des exécutions du Framework. Consulter `TESTS_V10.txt` à la racine de la livraison pour les résultats réellement observés, ainsi que le bilan de non-régression historique partiel de DEV.3.

Encore à faire : catalogue Arketype réel et anciennes définitions GEN, qualification de la chaîne externe sur données réelles, stratégie de reprise des HOLD et des lacunes après une première passe, intégration complète de NOISE et des capacités distribuées V9, fusion native contrôlée et consolidation via les partenaires, performance industrielle et qualification indépendante v11. Les 4 500 dossiers restent des candidats, pas 4 500 Kristals natifs qualifiés. Aucun déploiement ni autorisation de publication.

## 7. Installation

Overlay cumulatif compatible avec le snapshot DEV.1 documenté et les overlays DEV.2, DEV.3 et DEV.4, sous réserve d'empreintes reconnues. Décompresser puis lancer `INSTALLER_V10_CUMULATIF.ps1` sous PS7. Préciser `-Repo` si plusieurs dépôts sont détectés. Aucun Git. L'installateur sauvegarde les fichiers remplacés et refuse les modifications locales non reconnues. Installation Windows non exécutée ici.
