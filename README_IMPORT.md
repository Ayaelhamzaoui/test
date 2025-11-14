# 📥 Guide d'Import du Dataset SMiLER dans Neo4j

Ce guide explique comment importer des lignes de votre dataset SMiLER directement dans Neo4j.

## 📋 Prérequis

1. **Dataset SMiLER** : Vous devez avoir les fichiers TSV du dataset SMiLER :
   - `en_corpora_train.tsv`
   - `en-full_corpora_train.tsv`

2. **Neo4j** : Neo4j doit être démarré et accessible
   - Si vous utilisez Docker : `docker-compose up`
   - Ou un serveur Neo4j local/externe

3. **Dépendances Python** : Toutes les dépendances doivent être installées
   ```bash
   pip install -r requirements.txt
   ```

## 🚀 Utilisation

### Option 1 : Script Simplifié (Recommandé)

Le script `import_dataset_simple.py` est la version la plus simple à utiliser.

#### Étapes :

1. **Modifier la configuration** dans `import_dataset_simple.py` :
   ```python
   # Chemin vers le dossier contenant les fichiers TSV
   DATASET_PATH = "C:/Users/VotreUser/datasets/smiler"  # Modifiez ici
   
   # Nombre de lignes à importer
   NUM_SAMPLES = 20  # Modifiez selon vos besoins
   
   # Configuration Neo4j (par défaut: utilise Docker)
   NEO4J_URI = "bolt://localhost:7687"
   NEO4J_USER = "neo4j"
   NEO4J_PASSWORD = "relation_extraction_password"
   ```

2. **Exécuter le script** :
   ```bash
   cd relation_extraction_app
   python import_dataset_simple.py
   ```

3. **Si le chemin n'est pas configuré**, le script vous demandera interactivement de le saisir.

### Option 2 : Script Interactif

Le script `import_dataset_to_neo4j.py` est entièrement interactif et demande tous les paramètres.

#### Étapes :

1. **Exécuter le script** :
   ```bash
   cd relation_extraction_app
   python import_dataset_to_neo4j.py
   ```

2. **Suivre les instructions** :
   - Entrer le chemin vers le dossier du dataset
   - Entrer le nombre d'exemples à importer (défaut: 20)
   - Entrer les identifiants Neo4j (optionnel, utilise les valeurs par défaut)

## 📁 Structure du Dataset

Le script attend que les fichiers TSV soient dans un dossier avec cette structure :

```
chemin_vers_dataset/
├── en_corpora_train.tsv
└── en-full_corpora_train.tsv
```

Format attendu des fichiers TSV (colonnes) :
- `text` : La phrase complète
- `entity_1` : Première entité
- `entity_2` : Deuxième entité
- `label` : Type de relation

## ⚙️ Configuration Neo4j

### Avec Docker Compose (par défaut)

Si vous utilisez `docker-compose.yml`, les valeurs par défaut sont :
- **URI** : `bolt://localhost:7687`
- **Utilisateur** : `neo4j`
- **Mot de passe** : `relation_extraction_password`

### Avec Neo4j Local

Si vous avez installé Neo4j localement, utilisez :
- **URI** : `bolt://localhost:7687`
- **Utilisateur** : `neo4j`
- **Mot de passe** : Votre mot de passe configuré

### Avec Neo4j Cloud/Remote

Si vous utilisez Neo4j Aura ou un serveur distant :
- **URI** : `neo4j+s://xxx.databases.neo4j.io` ou `bolt://IP:7687`
- **Utilisateur** : Votre utilisateur
- **Mot de passe** : Votre mot de passe

## 📊 Exemple de Sortie

Lorsque le script s'exécute avec succès, vous verrez :

```
======================================================================
 IMPORT DE DATASET SMiLER DANS NEO4J (VERSION SIMPLIFIÉE)
======================================================================

📂 Dataset: C:/datasets/smiler
📊 Nombre d'exemples: 20
🔗 Neo4j: bolt://localhost:7687
👤 Utilisateur: neo4j

1️⃣ Chargement du dataset...
✅ Dataset chargé: 50000 lignes, 36 types de relations

2️⃣ Sélection de 20 échantillons...

📋 Exemples sélectionnés:
   1. Barack Obama --[has-parent]--> Stanley Dunham
      "barack obama was born in hawaii to stanley..."
   ...

3️⃣ Connexion à Neo4j (bolt://localhost:7687)...
✅ Connexion établie

4️⃣ Import des relations...
   ✅ [1/20] Barack Obama --[has-parent]--> Stanley Dunham
   ✅ [2/20] Apple Inc. --[headquarters]--> Cupertino
   ...

5️⃣ Résumé:
   ✅ Succès: 20/20
   📈 Taux: 100.0%
   📍 Nœuds dans Neo4j: 35
   🔗 Relations dans Neo4j: 20

======================================================================
✅ IMPORT TERMINÉ!
======================================================================

💡 Prochaines étapes:
   - Ouvrir Neo4j Browser: http://localhost:7474
   - Exécuter: MATCH (n:Entity)-[r]->(m:Entity) RETURN n,r,m LIMIT 25
   - Ou utiliser l'app Flask pour visualiser
```

## 🔍 Vérification dans Neo4j

Après l'import, vous pouvez vérifier les données dans Neo4j Browser :

1. **Ouvrir Neo4j Browser** : http://localhost:7474

2. **Exécuter des requêtes Cypher** :

   ```cypher
   // Voir toutes les relations
   MATCH (n:Entity)-[r]->(m:Entity)
   RETURN n, r, m
   LIMIT 25
   ```

   ```cypher
   // Compter les nœuds et relations
   MATCH (n:Entity)
   RETURN count(n) as total_nodes
   ```

   ```cypher
   // Voir les types de relations
   MATCH ()-[r]->()
   RETURN type(r) as relation_type, count(*) as count
   ORDER BY count DESC
   ```

   ```cypher
   // Chercher une relation spécifique
   MATCH (n:Entity)-[r]->(m:Entity)
   WHERE type(r) = 'has-parent'
   RETURN n, r, m
   LIMIT 10
   ```

## 🐛 Dépannage

### Erreur : "Expected SMiLER files not found"

**Solution** : Vérifiez que le chemin `DATASET_PATH` pointe vers le bon dossier contenant les fichiers TSV.

### Erreur : "Impossible de se connecter à Neo4j"

**Solutions** :
1. Vérifiez que Neo4j est démarré : `docker-compose ps` (si Docker)
2. Vérifiez l'URI : doit être `bolt://localhost:7687` pour local
3. Vérifiez les identifiants (utilisateur et mot de passe)
4. Testez la connexion manuellement dans Neo4j Browser

### Erreur : "spaCy model not loaded"

**Solution** : Installez le modèle SpaCy :
```bash
python -m spacy download en_core_web_sm
```

### Aucune relation importée

**Vérifications** :
1. Le dataset contient bien des données valides
2. Les colonnes ont les bons noms (`text`, `entity_1`, `entity_2`, `label`)
3. Les entités ne sont pas vides
4. Les relations ne sont pas vides

## 💡 Astuces

- Commencez avec un petit nombre (10-20 lignes) pour tester
- Vérifiez les résultats dans Neo4j Browser avant d'importer plus
- Les relations sont ajoutées avec `MERGE`, donc les doublons sont évités
- Vous pouvez importer plusieurs fois sans créer de doublons (merci à MERGE)

## 📝 Notes

- Les relations utilisent les **vraies labels du dataset** (pas de prédiction ML)
- Les nœuds sont créés avec le label `Entity`
- Le texte source est stocké dans la propriété `source_text` de chaque relation
- Le script utilise les fonctions existantes de `utils.py`

## 🔗 Liens Utiles

- [Documentation Neo4j Cypher](https://neo4j.com/docs/cypher-manual/)
- [Neo4j Browser Guide](https://neo4j.com/docs/browser-manual/)
- [Dataset SMiLER](https://github.com/anon337/smiler)

