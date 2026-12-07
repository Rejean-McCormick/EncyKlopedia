# RC4 — Mise à jour opérationnelle du contexte IA V1

Cette mise à jour ne remplace ni le moteur ni la collection. Elle conserve le numéro de release RC4 et son manifeste, auquel le programme d'installation ajoute les empreintes et la mention `RC4-CONTEXTE-1`. Les deux correctifs Windows antérieurs (qualificateur et délai du test Station) ne sont pas remplacés.

## Utiliser la Station

1. Dans **Produire**, section **Initialiser une conversation IA**, choisir **Préparer avec les références partenaires listées** pour inclure les fichiers explicitement annoncés (confirmation requise). Sans configuration partenaire, choisir **Préparer le contexte (conserver les références existantes)**. Les deux options conservent les références autorisées déjà compilées et les anciennes archives. Une erreur de fichier partenaire n'avance pas la tête de bibliothèque.
2. Une fois le travail local terminé, utiliser **Copier contexte + ZIP (Windows)** dans chaque nouvelle conversation de production. En cas de collage incomplet, utiliser **Télécharger le ZIP épinglé** et **Télécharger le contexte TXT**, puis les transmettre ensemble. Le contexte est aussi dans le ZIP. Le SHA-256 affiché est celui du ZIP effectivement transféré.
3. Attendre l'accusé de réception du poste, puis transmettre les missions successives avec les fonctions existantes. Le contrat propre à chaque mission demeure inchangé. Les missions déjà exportées ne sont pas réécrites ni repointées.
4. Si les références changent, compiler une nouvelle bibliothèque et la transmettre explicitement aux postes. Les anciennes versions restent consultables par empreinte. Une mission qui épingle une version ancienne garde cette référence.

La constitution Kristal 1.0 est reprise à l'identique du document fourni au projet. La bibliothèque inclut le catalogue UNESCO, le contexte et la constitution, et conserve les ressources explicites. Le bouton partenaires copie uniquement une liste fermée de 11 fichiers identifiés dans les diagnostics Windows : huit Arketype, deux Authoring Kit, un Framework. Leur présence et leur empreinte sont contrôlées, pas leur qualification native. Les contenus GEN et les contrats complets non disponibles ne sont ni inventés ni déclarés inclus. Les autres références autorisées peuvent être préparées avec `library-input-pack` et importées depuis Administration. Cette compilation explicite par paquet remplace la tête, comme avant; inclure les références que l'on souhaite conserver dans le paquet. Chaque nouvelle bibliothèque comporte le contexte et la constitution.

CLI équivalent (collection/config explicites) :

```
python ENCYK_V10.py --collection <collection> library-compile --preserve --config <config.v10.json>
```

Sans `--config`, seuls le contexte, la constitution, UNESCO et les références déjà épinglées sont compilés. Aucun dump, registre ancien, données de production V8/V9, code exécutable ou chemin de configuration privé n'est transféré.

## Périmètre

Pas d'ordonnanceur dix postes dans cette mise à jour. Le transfert est répétable pour dix conversations, mais la distribution des missions reste manuelle et les écritures locales séquentielles. Aucun changement des protocoles SEL/ENR, de l'identité native, des lots ou des mécanismes d'import. Pas d'autorisation de publication ni de qualification indépendante. Le presse-papiers Win32 réel et les références partenaires locales sont à vérifier sous Windows.
