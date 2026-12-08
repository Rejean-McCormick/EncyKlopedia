# RC4 — INDUSTRIEL-11 : acquisition FOUNDATION indépendante des postes IA

Prérequis : INDUSTRIEL-10 installé, Station fermée pour l'installation. Le pack n'écrit ni dans la collection ni chez les partenaires. Aucune mission existante n'est modifiée.

## Fonctionnement

`ENCYK_V10.py --collection <collection> foundation-acquire --config <config> --entity-limit 1000 --batch-count 1 --output <nouveau rapport JSON>`

- Une demande explicite de 1 à 10 lots, 1 à 100 000 entités par lot (commencer par 1 × 1 000). Aucune boucle infinie ou tâche détachée.
- Réutilise le feed monotone INDUSTRIEL-7, sa sélection keyset, son intention persistante et les reçus immuables. Ne dépend plus de l'état des postes. Ne lance aucun traitement IA, n'inscrit pas les campagnes et ne renouvelle pas les missions. Le bouton existant « Inscrire les lots et renouveler » permet de les inscrire ensuite.
- Le pipeline natif existant est conservé : acquisition Wikidata, construction privée, contrôles natifs, collecte des originaux Wikipédia. Ce n'est pas un mode Wikidata seul, ni une expansion de la liste de propriétés FOUNDATION. L'enrichissement par l'IA est découplé, pas la collecte des sources documentaires.
- Verrou unique par lot, relâché entre les lots. Le travail Station demeure séquentiel ; pas d'import simultané depuis cette même Station. Les conversations IA externes peuvent continuer leur extraction. La pause des postes IA n'arrête pas cette acquisition indépendante explicitement demandée.
- Arrêt au premier échec ou épuisement. Reprendre avec la même taille de lot si intention en attente. Les lots déjà commis restent acquis. Les garde-fous de stockage sont aux frontières de lot ; aucune garantie de détection d'une déconnexion transitoire. Pas de reconstruction d'index ni de comptage global. Le feed conserve la politique de sélection et le profil de propriétés existants.
- Nouveau formulaire dans Produire > Centre de production documentaire, « Acquérir FOUNDATION indépendamment des postes IA ».

## Validation et limites

52 tests industriels, 8 postes, 4 contrat ENR, soit 64 tests ciblés locaux. Les nouveaux tests exercent l'intention, la reprise, la borne, l'arrêt sur épuisement, l'absence d'appel aux postes et la route CLI/Station ; construction partenaire simulée. Premier lot réel Windows, débit, régression intégrale et qualification indépendante restent ouverts. Les vérifications historiques des reçus ne sont pas encore incrémentales et peuvent devenir coûteuses. Ne pas lancer une série de gros lots avant la première qualification terrain.
