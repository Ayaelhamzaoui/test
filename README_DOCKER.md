# 🐳 Guide Docker pour l'Application d'Extraction de Relations

Ce guide explique comment utiliser Docker pour lancer l'application avec Neo4j.

## 📋 Prérequis

- Docker installé ([Installation Docker](https://docs.docker.com/get-docker/))
- Docker Compose installé (généralement inclus avec Docker Desktop)

## 🚀 Démarrage rapide

### 1. Construire et lancer les conteneurs

Depuis le répertoire `relation_extraction_app/`, exécutez :

```bash
docker-compose up --build
```

Cette commande va :
- Construire l'image Docker de l'application Streamlit
- Lancer le conteneur Neo4j
- Lancer le conteneur Streamlit
- Configurer automatiquement la connexion entre les deux

### 2. Accéder à l'application

Une fois les conteneurs démarrés, vous pouvez accéder à :

- **Application Streamlit** : http://localhost:8501
- **Interface Neo4j Browser** : http://localhost:7474
  - Utilisateur : `neo4j`
  - Mot de passe : `relation_extraction_password`

### 3. Arrêter les conteneurs

Pour arrêter les conteneurs :

```bash
docker-compose down
```

Pour arrêter et supprimer les volumes (données Neo4j) :

```bash
docker-compose down -v
```

## 🔧 Configuration

### Variables d'environnement

Les variables d'environnement sont définies dans `docker-compose.yml` :

- `NEO4J_URI` : URI de connexion Neo4j (par défaut : `bolt://neo4j:7687`)
- `NEO4J_USER` : Utilisateur Neo4j (par défaut : `neo4j`)
- `NEO4J_PASSWORD` : Mot de passe Neo4j (par défaut : `relation_extraction_password`)

### Modifier les identifiants Neo4j

Pour changer le mot de passe Neo4j, modifiez dans `docker-compose.yml` :

```yaml
environment:
  - NEO4J_AUTH=neo4j/votre_nouveau_mot_de_passe
```

Et dans la section `streamlit-app` :

```yaml
environment:
  - NEO4J_PASSWORD=votre_nouveau_mot_de_passe
```

## 📁 Structure Docker

```
relation_extraction_app/
├── Dockerfile              # Image Docker pour Streamlit
├── docker-compose.yml      # Orchestration des services
├── .dockerignore          # Fichiers ignorés par Docker
├── app.py
├── utils.py
└── models/
    ├── relation_model.pkl
    └── vectorizer.pkl
```

## 🛠️ Commandes utiles

### Voir les logs

```bash
# Logs de tous les services
docker-compose logs -f

# Logs de l'application Streamlit uniquement
docker-compose logs -f streamlit-app

# Logs de Neo4j uniquement
docker-compose logs -f neo4j
```

### Reconstruire l'image

```bash
docker-compose build --no-cache
```

### Redémarrer un service

```bash
docker-compose restart streamlit-app
docker-compose restart neo4j
```

### Accéder au shell du conteneur

```bash
# Shell de l'application Streamlit
docker-compose exec streamlit-app /bin/bash

# Shell de Neo4j
docker-compose exec neo4j /bin/bash
```

## 💾 Persistance des données

Les données Neo4j sont stockées dans un volume Docker nommé `neo4j_data`. Elles persistent même après l'arrêt des conteneurs.

Pour supprimer toutes les données :

```bash
docker-compose down -v
```

## 🔍 Dépannage

### Port déjà utilisé

Si le port 8501 ou 7687 est déjà utilisé, modifiez les ports dans `docker-compose.yml` :

```yaml
ports:
  - "8502:8501"  # Changer le port externe
```

### Erreur de connexion à Neo4j

1. Vérifiez que Neo4j est démarré : `docker-compose ps`
2. Vérifiez les logs : `docker-compose logs neo4j`
3. Attendez que Neo4j soit complètement démarré (peut prendre 30-60 secondes)

### Modèles non trouvés

Assurez-vous que les fichiers de modèles sont présents dans `models/` :
- `relation_model.pkl`
- `vectorizer.pkl`

## 📝 Notes

- La première construction peut prendre plusieurs minutes (téléchargement des images, installation des dépendances)
- Neo4j peut prendre 30-60 secondes pour démarrer complètement
- Les données Neo4j sont persistantes entre les redémarrages

