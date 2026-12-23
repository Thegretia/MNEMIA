Objet : Lot60b – registre prêt, règle unique et 7 points à trancher

> Note du 18/12/2026 : les identifiants cités ici (`SYN-MEM-…`, `DOC-…`, `_SCAN`) sont ceux de l'époque. Ils ont été
> remplacés par ceux de la chaîne (`MNM-XXXXXX`) ; la correspondance est dans
> `resultats/1_1_corpus/correspondance_anciens_identifiants.csv` (lot60b : `SYN-MEM-0007` -> `MNM-202007`,
> `SYN-MEM-0007_SCAN` -> `MNM-702007`).


Bonjour,

Le registre d'assignation du lot60b est prêt (60 pages, 4 lots de 15). Je double-annote tout LOT01 en tant que contrôleur. Pour que tout le monde annote de la même façon, la règle suivante s'applique à tous : au plus une boîte par classe et par page, et un accord entre deux annotations dès que l'IoU est supérieur ou égal à 0,80.

Les pages sont désormais identifiées par le document_id du manifeste (DOC- suivi des 16 premiers caractères du SHA-256 du PDF), grâce au travail de MENEHENOUE et d'Aelle. En préparant les lots, j'ai relevé 7 points à décider :

A1 – Noms de fichiers. Les labels générés s'appellent encore SYN-MEM-0001_SCAN.txt alors que les images s'appellent DOC-…_p1. YOLO, LabelImg et CVAT exigent le même nom. Le script renommer_vers_doc_id.py renomme les labels à partir de pages_index.csv ; DJONTU, peux-tu confirmer que la génération suivante utilisera directement le nom DOC-…_p1 ?

A2 – Libellés dans les boîtes. Les boîtes générées incluent « THÈME : » pour le thème (26 pages) et « Année académique : » pour l'année (36 pages). J'ai aligné la règle du guide là-dessus. DONTSAGUE, la normalisation devra retirer ces préfixes.

A3 – Manifeste et splits. Le manifeste du lot60b (60 lignes, aucune anomalie, identifiants DOC-…) est maintenant disponible, mais sa colonne split est vide. De son côté, DASSI a fourni la procédure et le script de génération des splits, pas encore les listes train, validation et test. Son script exige les deux classes (mémoire et autre) avec au moins 8 groupes chacune, or le lot60b ne contient que des mémoires. Il ne pourra donc pas tourner sur ce lot. DASSI, peux-tu confirmer ?

A4 – Proportions. La procédure des splits donne 70 / 10 / 20, alors que le plan opérationnel prévoit 70 / 15 / 15. TANKEU, DASSI, laquelle retient-on ?

A5 – Labels de référence. Les labels générés servent de référence pour mesurer l'accord. Merci de ne pas les ouvrir avant la fin de LOT01.

A6 – Encadrants. J'ai retenu une seule boîte englobant les encadrants académiques et professionnels, sous les titres de bloc. Les labels de référence sont déjà faits ainsi, et le découpage par personne se fera après l'OCR. TCHAKOENG, peux-tu confirmer dans JIRA ?

A7 – Lot60b et test scellé. Tant que les splits ne sont pas générés, je propose de traiter le lot60b comme un lot pilote : il ne ferait jamais partie du test scellé, ce qui évite que des pages du futur test soient annotées par 1.3 (TCHATCHOUANG entraîne YOLO). TANKEU, DASSI, êtes-vous d'accord ? D'ici là, seul LOT01 part chez 1.3.

Merci de répondre dans le ticket JIRA avant le début de l'annotation.

Jordan
