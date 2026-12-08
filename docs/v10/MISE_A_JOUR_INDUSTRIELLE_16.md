# RC4-INDUSTRIEL-16 — Contexte compact pour MESH et ENR

Mise à jour incrémentale à partir d'INDUSTRIEL-15. Le moteur de projection,
les partenaires, l'index existant et les missions déjà créées ne sont pas modifiés.

Prévisualisation en lecture seule :

```
python -B -m encyk_v10.human_compact_context --collection <collection> --qid Q42 --qid Q5
```

Pour activer le contexte sur les futurs exports ENR et MESH, définir
`ENCYK_HUMAN_COMPACT_CONTEXT=1` dans l'environnement du processus générateur.
Par défaut (0 ou variable absente), les exports gardent leur comportement antérieur.
La base SQLite attendue est `operational/human-global-index-v1/index.sqlite`.
Si l'activation est explicite mais la base absente ou incohérente, l'export échoue.
L'index n'est pas synchronisé automatiquement par les exports. Relancer sync séparément.

Le contexte est un aperçu borné de relations entre entités, avec localisateurs
et empreintes, pas une extraction exhaustive ou une preuve du corpus. Les QID/PID
sont des identifiants de navigation; ENR ajoute les labels disponibles dans son
index local. MESH ne résout pas ici de nouveaux labels ni ne valide les graines.
Les références, rangs, littéraux et qualificateurs complets ne sont pas reproduits.
Ne pas supprimer une extraction du corpus parce qu'une relation existe déjà.
Le résultat indique la couverture, les ancres retenues et les troncatures.

Tests ciblés : `python -B -m unittest discover -s tests -p test_v10_industrial16.py -v`
avec `ENCYK_TEST_PARTNERS` pointant vers les vrais dépôts partenaires.
Quatre tests de données synthétiques réelles projetées/indexées, trois tests
activation/branchements dont deux avec contexte simulé. Sept réussis séparément
localement (Python 3.13.5). La suite intégrale et les exports terrain ne sont
pas qualifiés par cette livraison.
