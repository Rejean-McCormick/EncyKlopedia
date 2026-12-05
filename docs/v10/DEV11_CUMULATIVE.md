# EncyKlopedia V10 — DEV.11 cumulatif

Version `10.0.0-dev.11`. Mise à jour cumulative DEV.2 à DEV.10, fondée sur `znapshot_EncyKlopedia_12042155.zip`. Local-first, privé, sans Git, sans déploiement distant, sans changement de contrat Kristal natif. Le code V9 et le catalogue UNESCO restent intacts.

## 1. Pilotage global séquentiel

`global_pilot.py` coordonne les pilotes de branche existants. Il ne recrée aucun moteur de production. Créer un parcours sur toutes les branches dans l'ordre numérique UNESCO, ou sur une liste explicite ordonnée de branches. Un seul parcours actif est traité par appel. La configuration de départ et le manifeste MESH sont épinglés. Un pilote de branche unique déjà présent est réutilisé ; si plusieurs pilotes existent pour la même branche, la décision est laissée à l'opérateur. La progression est enregistrée sur disque et reprend à la première branche non clôturée pour ce passage. Le retour d'une définition doit correspondre au pilote actif et à l'empreinte exacte du paquet. Les états d'attente SEL/ENR restent pris en charge par les commandes et imports existants.

```powershell
python ENCYK_V10.py --collection $collection global-create --global-id encyk
python ENCYK_V10.py --collection $collection global-status --global-id encyk
python ENCYK_V10.py --collection $collection global-next --global-id encyk --config $config --output $mission
python ENCYK_V10.py --collection $collection global-import --global-id encyk --pilot-id $pilot --packet-sha256 $packetSha --file $retour
```

Pour limiter le parcours à certaines branches, ajouter `--branch unesco.mt2.70` et répéter `--branch` pour chaque autre branche désirée, dans l'ordre voulu. L'option `--config` est nécessaire pour les opérations d'acquisition qui utilisent les partenaires. Utiliser un nouveau chemin `--output` à chaque appel. Les commandes de retour documentaire SEL/ENR restent inchangées. L'identifiant du pilote et l'empreinte du paquet sont indiqués dans la console lorsque le moteur attend une définition. Utiliser la Station, section Production, pour les mêmes opérations. Si une branche est terminée pour ce passage, un nouveau clic passe à la suivante. Les réserves sont conservées et comptées. `FIRST_PASS_RECORDED` ne signifie ni couverture intellectuelle complète, ni publication, ni qualification native. Un nouveau parcours permet de revoir les branches sans effacer les passages antérieurs.

## 2. Revue intellectuelle explicite

`intellectual_review.py` prépare une revue des dimensions prévues par la définition courante et des propositions documentaires attribuables au dossier, à partir du registre de preuves existant. Le paquet contient la définition, les dimensions indexées et les références de propositions. Les sources et la définition déterminent l'empreinte de ce paquet. Une revue n'est pas un score calculé automatiquement et n'est pas une validation de la vérité des assertions.

```powershell
python ENCYK_V10.py --collection $collection intellectual-work --dossier $dossier --output $revue
python ENCYK_V10.py --collection $collection intellectual-import --dossier $dossier --file $retour
python ENCYK_V10.py --collection $collection intellectual-status --dossier $dossier --output $rapport
```

Le retour JSON contient `dossier_id`, `packet_sha256` et `dimensions` (un objet par index, avec `index`, `state`, `proposal_sha256` — liste — et `reason`). États permis : `NOT_ASSESSED`, `NO_EVIDENCE_IDENTIFIED`, `PARTIAL`, `COVERED_BY_REVIEW`. Les deux derniers exigent une ou plusieurs références de propositions présentes dans le paquet ; les deux premiers n'en acceptent pas. Le motif est obligatoire. Les réponses périmées et références étrangères sont refusées. Les revues sont versionnées ; le statut signale une revue devenue périmée au changement de définition ou de preuves. Les lots partagés non attribuables restent exclus. Le dispositif ne qualifie pas les candidats natifs ni les affirmations scientifiques. Disponible dans la section Qualité de la Station.

## 3. Démarrage simplifié

Depuis le dépôt, après installation cumulative et dans PowerShell 7 :

```powershell
.\DEMARRER_ENCYK_V10.ps1 -Collection $collection -Config $config
```

Renseigner les chemins locaux réels. La configuration est facultative pour les commandes sans partenaires. Le lanceur indique l'adresse locale `http://127.0.0.1:8765/` ; ouvrir cette adresse après démarrage. Ctrl+C arrête la Station. Le lanceur n'installe rien, ne modifie pas les données et n'autorise aucune publication. Le port peut être changé avec `-Port`.

## 4. Qualification

87 tests locaux réussis au total en plusieurs groupes, 0 échec observé, 1 test partenaire ignoré (dépendances externes explicites). Les sept nouveaux tests couvrent notamment la reprise et les réserves, l'ambiguïté des pilotes, la stabilité du statut, les revues périmées, les références documentaires vérifiées et les commandes CLI/Station. L'exécution cumulative initiale a atteint sa limite d'exécution ; les groupes DEV.6/7, DEV.8/9 et MESH ont été exécutés séparément. Les résultats sont joints. Les tests restent des fixtures locales, pas une qualification sur les véritables dumps ou une qualification Windows. Le lanceur PowerShell n'a pas été exécuté sur Windows ici.

## 5. Installation et limites restantes

Fermer les processus de production. Extraire l'archive puis lancer `INSTALLER_V10_CUMULATIF.ps1` avec PowerShell 7. `-Repo` permet d'indiquer le chemin local exact. L'installateur vérifie les empreintes avant toute modification, sauvegarde les fichiers remplacés et refuse les modifications locales inattendues. Aucune installation intermédiaire n'est nécessaire. Aucune production n'est lancée par l'installateur.

Restent notamment : qualification avec les vrais index et partenaires, définition intellectuelle et Arketype effectives des 4 500 dossiers, acquisition réelle, revue de profondeur, consolidation native indépendante et validation Windows. Un passage global est un mécanisme d'orchestration, non une preuve d'achèvement. La revue intellectuelle nécessite un retour humain ou IA explicite, sans automatisation de la validation scientifique.
