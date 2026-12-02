# Human Mesh — branche virtuelle 89

Le Mesh relie les personnes aux connaissances, œuvres, découvertes, institutions et événements. Les phénomènes naturels existent indépendamment de leurs découvreurs. Ne jamais forcer une relation humaine sans preuve ni traiter un nom comme une identité certaine.

## Infrastructure existante

V8.6 route les personnes identifiées par P31=Q5 dans Wikidata local vers `HUMAN_ROUTED` et préserve les associations d'origine. Le recensement historique sur le dump de septembre 2026 portait sur 13 698 507 humains ; ce n'est pas un compteur courant du registre. Les données de référence restent dans l'index Wikidata (`entity`, `entity_edge`, `chronology`) et ne sont pas recopiées en millions de missions biographiques.

V8.13 fournit `identity_hints_v813.json`, issu des liens Wikipédia résolus. V8.15 utilise ces correspondances pour autoriser des référents secondaires vérifiables **par source** dans les nouveaux lots (`linked_subjects_v815`). Les anciens packs ne changent pas de périmètre par simple renouvellement de leur prompt ou SDK.

## Contexte livré par V8.15

`human_mesh/context.json` (`encyk.human-mesh-context.v815/1`) contient les personnes Q5 pertinentes par page, les identités, un voisinage structuré et des propositions antérieures sélectionnées. Statut `OBSERVED`, `ABSENT` ou `UNAVAILABLE` ; un index indisponible ne doit pas faire perdre la mission documentaire. Le statut de disponibilité n'est pas un contrôle de vérité.

Le code `human_mesh_v815.py` fixe `MAX_DETAILS=200`, `MAX_PRIOR=8` (lecture bornée par direction, vue combinée jusqu'à 16 propositions) et au plus 24 arêtes de référence par personne détaillée. Les arêtes structurées ne sont interrogées que si un index par sujet est disponible. Les limites portent sur le contexte auxiliaire, pas sur la richesse de l'empreinte. Les personnes non détaillées peuvent rester référencées. Le fragment porte `REFERENCE_ONLY_NOT_SOURCE_EVIDENCE` : la source de la mission doit étayer chaque proposition nouvelle.

Les propriétés de voisinage sont sélectionnées dans le code (`50,57,61,69,101,106,108,170,184,185,463,737,800,1416`). Ne pas déduire de relation inverse canonique d'un simple parcours inverse. Les index `idx_v815_mesh_object` et `idx_v815_page_revision` accélèrent la consultation par objet et page/révision ; les propositions historiques restent dans le registre. Les clés `Q…` et `wd:Q…` sont des alias de recherche, pas une migration d'identités. Aucune table de graphe canonique supplémentaire n'est créée.

## Ce qui reste à développer

- Découverte inverse par les contributions et les œuvres des personnes, avec qualification thématique.
- Rapprochement global intersources, ambiguïtés, contradictions et qualifications scientifiques dans le chantier de maturation.
- Extension raisonnée aux collectifs, lieux, événements, chronologies et relations typées natives.
- Projection réelle du réseau vers Konstellation/Koreograph et UCKK, avec preuves et autorisation.

La stratégie reste additive : une assertion existante et sa provenance peuvent servir à plusieurs parcours. Ne pas dupliquer artificiellement une relation pour obtenir sa navigation inverse. Le Mesh n'est pas un second canon et ne reçoit pas automatiquement les assertions Wikidata comme preuves nouvelles.
