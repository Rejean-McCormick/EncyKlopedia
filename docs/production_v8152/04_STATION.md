# Guide opérationnel — Station V8.15.2

## Démarrage et version

Lancer uniquement la Station installée avec :

```powershell
Start-Process "D:\EncyKlopedia_Launcher\Launch_EncyKlopedia.cmd"
```

Ne pas relancer `OUVRIR_ENCYK_V8.cmd`, `INSTALLER_V8.py`, ni les scripts historiques de destruction/reset. Les anciens documents d'installation concernent une autre étape. Fermer normalement avant les overlays de code et les opérations de maintenance hors ligne. Au premier démarrage V8.15, les deux index additionnels peuvent prendre du temps ; les sauvegardes quotidiennes V8.9 peuvent également retarder l'ouverture.

Pour installer le cumulatif fonctionnel (si nécessaire), utiliser le ZIP `ENCYK_V8152_CUMULATIF_UNESCO_NOISE.zip`, `py -3 INSTALLER_V8152_CUMULATIF.py` (prévol seul), puis `--apply` après fermeture. Bases reconnues : V8.15, V8.15.1 ou V8.15.2 exacte. Ce guide documentaire ne remplace pas cet overlay. Un refus de prévol n'autorise pas à forcer une installation.

## Bibliothèque et conversations

« Compiler / actualiser la bibliothèque » une fois, puis « Copier le ZIP de contexte » pour chaque nouvelle conversation. Les missions restent transmises avec « Copier + ZIP ». Conserver les conversations existantes si elles suivent le nouvel alignement ; une nouvelle compilation facultative permet de prendre l'accueil V8.15. Le nom du ZIP reste V812. L'accueil, le prompt réel et les SDK embarqués sont distincts. Aucun besoin de charger cette documentation de maintenance dans toutes les conversations.

Bibliothèque V8.12 : référentiels UNESCO, index FTS5, métadonnées Wikidata, guides, contrats épinglés, modèles Spek, Arketype et projections. Les références propriétaires sont épinglées à leur collecte ; une divergence locale est signalée, pas adoptée sans qualification. Pas de catalogue canonique KQ/KP exhaustif ni de contenu lexical privé brut. Consulter `00_LIRE_EN_PREMIER.md`, `INDEX.md`, `OUTILS/recherche.py --help` si nécessaire.

## Campagne et dix postes

1. Dans Production, sélectionner « Démonstration UNESCO · 10 branches » ou une sélection personnalisée.
2. Cliquer « Acquisition distribuée ». Le choix est mémorisé dans `pilotage_branches_v8/ACQUISITION_DISTRIBUEE_V8151.json` du workspace. Après un redémarrage, réactiver explicitement l'acquisition ; elle reste en pause par sécurité.
3. Chaque poste utilise sa propre mission SEL ou ENR. Copier + ZIP, déposer le retour reçu. Import groupé possible : le contenu identifie la mission et sa branche, pas la branche affichée.
4. Les missions anciennes, même hors campagne, restent importables. Laisser les postes se libérer naturellement. Les nouveaux postes privilégient des branches distinctes ; réservation globale des articles actifs. Distance approximative (domaines UNESCO et recouvrement QID d'ancrage), non comparaison exhaustive des corpus.
5. Une branche suspendue, clôturée, limitée par un mode ou sans stock mobilisable peut laisser un poste libre. Aucun remplacement automatique hors campagne. La vague essaie un nombre borné de branches ; au besoin réactiver. Le bouton historique « Continuer la production » conserve son sens monobranche. Les compléments PARTIAL restent différés.

La configuration endommagée ne revient pas silencieusement aux 88 branches. Les limites de maturité/stratégie et les plafonds historiques restent applicables ; vérifier les paramètres réels avant d'interpréter une absence de nouveaux lots. Ne pas annuler un lot pour obtenir une répartition parfaite.

## Lecture des résultats

La file de traitement locale est sérialisée. Le statut du dépôt groupé, le reçu d'import et le journal priment sur une simple indication « EN FILE ». L'import est confirmé avant le réapprovisionnement séparé. Les tâches en mémoire ne constituent pas une file durable : en cas d'arrêt, vérifier reçus et retours temporaires avant redépôt. Les outils d'audit doivent lire le registre actif C:, jamais l'ancien registre D:.
