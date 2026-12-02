# Résilience, maintenance et reprise

## Références physiques

Registre actif : `C:\EncyKlopedia_Registry\encyk_v32.sqlite`. Archives de retour nouvelles : `C:\EncyKlopedia_Registry\returns`. Workspace D: : `D:\EncyKlopedia\30_working\encyk_v8_NEUF_88\etat_v32`. Le registre antérieur D: a été mis à l'écart lors de la migration V8.9. Ne pas recréer une base à cet ancien emplacement. Conserver les deux marqueurs `v89_registry.json` et les rapports de migration. Les anciens outils directs doivent être adaptés ou qualifiés avant usage.

V8.9 : SQLite backup cohérent (pas une copie physique du fichier WAL actif), contrôle intégral de l'intégrité et des associations, SHA identique sur C: et D:, rotation sept copies par volume, sauvegarde quotidienne lorsque la Station est disponible. Les sauvegardes SQLite ne contiennent pas les archives ZIP : celles-ci nécessitent leur propre protection. WAL et synchronous FULL sur connexions moteur ; quick_check au démarrage. Une erreur critique ou une anomalie de sauvegarde peut bloquer durablement les écritures. Aucun réarmement ni remplacement du registre manquant automatique. Les outils hors garde ne bénéficient pas nécessairement de ces protections.

## Commandes

```powershell
py -3 "D:\ENCYK_V8_88_BRANCHES\MAINTENANCE_V89.py" status
```

Station fermée pour les commandes `check` et `backup` :

```powershell
py -3 "D:\ENCYK_V8_88_BRANCHES\MAINTENANCE_V89.py" check
py -3 "D:\ENCYK_V8_88_BRANCHES\MAINTENANCE_V89.py" backup
```

Ne pas effacer manuellement `V89_ECRITURES_BLOQUEES.json`. Si incident : arrêter les écritures, préserver journaux et retours, vérifier l'intégrité et les sauvegardes ; ne réarmer qu'après audit (`rearm --confirm REARMER_APRES_AUDIT`). Une restauration `restore --snapshot <fichier.sqlite> --confirm RESTAURER` est exceptionnelle, après qualification du snapshot et réconciliation des travaux plus récents. Une restauration du code n'est pas une restauration du registre.

## V8.13.1 et V8.15

V8.13.1 ajoute trois index et groupe les recherches d'occurrences, sépare import/réapprovisionnement, conserve les temporaires et diffère les changements de sources affectant une réservation. La file n'est pas durable. `RECUPERER_RETOURS_V8131.py` aide à recenser les retours à vérifier ; lire `--help` avant emploi, aucun redépôt automatique. V8.15 ajoute deux index sur les propositions, sans réécriture des lignes historiques. Ils peuvent rester après restauration du code.

En cas de retour bloqué, préserver `station_retours_temporaires` dans Downloads, consulter reçus et archives avant redépôt. Ne pas purger massivement les réservations. Les diagnostics, exports manuels et dumps doivent aller dans `%USERPROFILE%\Downloads`, pas sur le Bureau. Les sauvegardes automatiques du registre restent à leurs emplacements V8.9 dédiés.

Le prévol des overlays fonctionnels vérifie les SHA et les dépendances avant modification. Fermer la Station, installer dans la distribution autonome seulement, relancer avec le lanceur sûr. Ne pas restaurer un ancien validateur alors que des missions V8.15 à sujets secondaires attendent leurs retours. Le fait qu'une suite de tests synthétiques passe ne certifie pas les performances ou la santé du registre Windows réel.
