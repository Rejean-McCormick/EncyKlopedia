# INDUSTRIEL-4

Prérequis : EncyKlopedia INDUSTRIEL-2 installé. La correction partenaire INDUSTRIEL-3 n’est pas modifiée.

Installer : `python -B apply_update.py --repo <repo>`. Arrêter les writers avant installation. Aucun changement de la collection ni des partenaires. Les nouveaux paquets ENR portent le contrat 2 ; les paquets déjà préparés gardent le contrat d’origine et restent importables. Les qualifiers utilisent les valeurs déjà acceptées et des PID présents dans le paquet, sans réécriture du sens. Le contrôle d’import groupé s’arrête lorsque la collection/configuration disparaît ou change d’identité aux frontières des imports. Un résultat non confirmé doit être contrôlé puis repris via les fonctions idempotentes. Ne pas relancer si D est instable.

Validation : tests ciblés locaux, pas de régression complète ou qualification Windows de cette version. Voir registre.
