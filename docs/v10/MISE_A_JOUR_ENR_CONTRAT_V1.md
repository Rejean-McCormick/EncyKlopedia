# RC4-ENR-CONTRAT-1 — clarification des responsabilités IA / logiciel

Le premier cycle réel a révélé une incohérence : le SDK V9 acceptait une liste `coverage`, alors que l'importateur V10 attendait un objet par source. Deux retours contenaient 223 faits et 129 propositions, avec des déclarations PARTIAL. La correction ne doit pas consister à empiler des consignes.

Nouveaux paquets ENR uniquement (`enr_input_contract=encyk.v10.enr-input/1`):
- LIRE_MOI.md est centré sur la recherche de connaissances et la couverture intellectuelle ; le détail du transport est séparé dans FORMAT_RETOUR.md.
- data.template.json est généré avec les véritables source_id et des états non renseignés. Le poste décide des états, pas le logiciel.
- Le même adaptateur de couverture est utilisé dans le SDK et l'importeur : normalisation déterministe d'une liste non ambiguë ; PARTIAL devient incomplete, avec déclaration originale conservée ; doublons et sources étrangères refusés. Aucun état de réussite n'est inféré. Les réserves restent conservées.
- Les facettes uniques sont fournies depuis le manifeste si omises ; l'ancrage exact est calculé pour une citation unique. Un offset explicite est nécessaire si la citation est répétée. Le SDK fournit déjà l'enveloppe et le nom. Il vérifie les PID autorisés et peut valider le ZIP effectivement produit.
- Les connaissances et leurs qualifications ne sont pas réduites à ce que la projection native peut accepter ; les propositions restent dans le retour brut, sans admission automatique.

Aucun changement du contexte permanent 1.0, de la bibliothèque, de la taille des fenêtres, des missions antérieures, des acquisitions ou de la projection native. Les retours anciens utilisent leur contrat d'origine. Le SDK partagé conserve son comportement historique pour les constructions sans marqueur. Aucun besoin de réinitialiser les conversations. Le prochain cycle servira à mesurer l'amélioration de profondeur ; aucun gain intellectuel n'est présumé.
