# RC4-INDUSTRIEL-18

Prérequis : INDUSTRIEL-17. Conserver navigation_primary_qid pour tous les nouveaux exports ENR, même si les faits locaux restent limités à FOUNDATION. L'option ENCYK_HUMAN_COMPACT_CONTEXT reste désactivée par défaut. La consultation refuse les identités contradictoires ou hors périmètre. Aucun ancien paquet n'est modifié; pas de changement de format natif, de composants partenaires ni de modules épinglés par la campagne compacte.

Tests : python -B -m unittest discover -s tests -p test_v10_industrial18.py -v

Les quatre tests ciblés utilisent de vraies fonctions d'export et des index SQLite synthétiques, avec le service compact simulé. La qualification de nouvelles missions réelles reste ouverte.
