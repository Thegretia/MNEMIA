# Recherche sémantique MNEMIA

## Fonctionnement
1. Le backend lit chaque PDF mémoire page par page avec `pypdf`.
2. Le texte est normalisé puis découpé en passages (maximum 1 000 caractères, avec chevauchement d'une phrase).
3. Chaque passage garde `document_id`, `page_number`, `chunk_number` et une empreinte SHA-256.
4. Un encodeur multilingue Sentence Transformers calcule les embeddings; PostgreSQL/pgvector classe les passages par distance cosinus.
5. La requête applique les règles d'accès avant de renvoyer les passages et leurs numéros de page.

## Modèle conseillé
Le modèle par défaut est `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, adapté aux requêtes multilingues dont le français.

Installer le runtime IA dans l'image backend:
```bash
pip install "sentence-transformers>=3,<6"
```

Variables d'environnement:
```env
EMBEDDING_PROVIDER=sentence-transformers
EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
```

Le premier chargement peut télécharger le modèle; en production, pré-télécharger le modèle dans l'image ou monter un cache Hugging Face persistant. Le fournisseur `hashing` est uniquement un fallback déterministe pour tests et développement: il ne comprend pas la sémantique et ne doit pas être présenté comme une recherche IA en production.

## CNN et RNN
Les CNN sont utiles pour extraire des caractéristiques visuelles (par exemple une page de garde ou un scan) et les RNN/LSTM/GRU pour des séquences. Ils ne sont pas le meilleur choix par défaut pour représenter le sens de phrases entières. Pour cette tâche, un encodeur Transformer multilingue pré-entraîné fournit des embeddings de phrases plus pertinents. Un CNN/OCR ou un RNN de séquence peut être ajouté au pipeline documentaire, mais ne remplace pas l'encodeur sémantique.

## API
- `GET /api/v1/search/semantic?q=...`: recherche authentifiée, retourne les passages avec leur page.
- `GET /api/v1/search/semantic/index/{memory_id}`: état de l'index (personnel autorisé).
- `POST /api/v1/search/semantic/index/{memory_id}`: indexation/réindexation du PDF (personnel + CSRF).
- `DELETE /api/v1/search/semantic/index/{memory_id}`: purge (personnel + CSRF).

Seuls les mémoires approuvés et publiés sont indexables. Les résultats sont filtrés à la requête selon les droits de l'utilisateur, ce qui masque immédiatement un mémoire dépublié ou dont l'accès est restreint.
