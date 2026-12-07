# RC4-INDUSTRIEL-1

Mise à jour cumulative du dépôt RC4 + TRANSFERT-UX-1. Le programme d'installation vérifie les fichiers suivis et sauvegarde les fichiers remplacés. Il ne modifie aucune collection ni aucun partenaire.

Commandes (préfixer avec `python -X utf8 -B ENCYK_V10.py --collection <collection>`):

- `semantic-stock --output <rapport.json>` : construit/actualise un index opérationnel dérivé, non canonique, à partir des retours existants. Les occurrences, qualifications, contradictions et preuves ne sont pas fusionnées intellectuellement. Une proposition conservée n'est pas une assertion validée.
- `projection-probe --config <config.json> --output <contrats.zip>` : collecte les fichiers de code/contrats partenaires nécessaires au diagnostic ; aucune modification partenaire. Ce ZIP contient du code local, à transmettre seulement si autorisé.
- `reproject-enr --config <config.json> --mission-id <ENR-id> --output <rapport.json>` : reprojection candidate versionnée à partir des faits existants. À utiliser après examen des contrats. Ne remplace pas le candidat d'origine et ne doit pas être additionné à celui-ci.
- `corpus-accounting --config <config.json> --include-human-count --output <rapport.json>` : comptages exacts sur index local ; potentiellement coûteux sur les grands index.
- `residual-window --config <config.json>` : inventaire des pages non acquises, y compris sans QID ; ne lance pas leur acquisition.
- `noise-sample` : export d'échantillons et suggestions de règles prudentes à partir des décisions SEL attestées. Voir `--help`. Aucune activation implicite. Sur une nouvelle campagne, `campaign-create --apply-noise` applique les filtres actifs. `--recover-noise-from` récupère les sources filtrées après désactivation, sous les conditions du contrat.
- `production-tick --config <config.json> --inbox <dossier>` : traite les retours ZIP des postes assignés et renouvelle les postes actifs. Facultativement `--acquire-batch <nouvel-id>` autorise un seul lot FOUNDATION borné. Les fichiers de dépôt restent intacts. Pas de service continu ou d'appel à ChatGPT.
- `cycle-audit --mission-id <ENR-id> --output <archive.zip>` : export contrôlé des missions/retours et éléments d'audit. Répéter `--mission-id` pour un cycle.

Les nouveaux paquets ENR contiennent les artères structurelles candidates ciblées du stock documentaire, leur génération et leur empreinte. Elles ne sont pas des preuves. Les anciennes campagnes et missions restent inchangées, y compris leur limite historique de dix articles. Pour les nouvelles campagnes, le défaut est 60 articles, sous budget de mots existant. Pas de promesse de traitement exhaustif ou de tokenisation exacte.

Le contexte permanent 1.1 est disponible dans le code, mais la bibliothèque 1.0 épinglée demeure inchangée à l'installation. Ne pas réinitialiser les postes existants pour cette seule mise à jour.

Voir `LISTE_CLOTURE_INDUSTRIELLE.md` pour les tâches restantes et `AUDIT_CYCLE_001_REJEU.json` pour le résultat réel du rejeu de validation. Aucun changement de Kristalizer, Framework, Skope, Arketype, Kit ou Manager n'est livré. La projection native des dates et qualifications reste ouverte.
