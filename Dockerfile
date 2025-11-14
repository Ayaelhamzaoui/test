# Dockerfile pour l'application d'extraction de relations
FROM python:3.11-slim

# Définir le répertoire de travail
WORKDIR /app

# Installer les dépendances système nécessaires
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copier le fichier requirements
COPY requirements.txt .

# Installer les dépendances Python
RUN pip install --no-cache-dir -r requirements.txt

# Télécharger le modèle SpaCy anglais
RUN python -m spacy download en_core_web_sm

# Copier les fichiers de l'application
COPY app.py .
COPY utils.py .
COPY models/ ./models/
COPY templates/ ./templates/

# Exposer le port Flask
EXPOSE 5000

# Commande de santé pour vérifier que l'application fonctionne
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/healthz')" || exit 1

# Lancer l'application Flask
CMD ["python", "app.py"]

