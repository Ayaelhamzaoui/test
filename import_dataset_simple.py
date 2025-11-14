"""
Script simplifié pour importer des lignes du dataset SMiLER dans Neo4j.
Version avec valeurs par défaut (à modifier selon votre configuration).
"""

import os
import sys

# Ajouter le répertoire parent au path pour importer utils
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils import init_neo4j_connection, add_relation_to_graph, load_smiler

# ============================================================================
# CONFIGURATION - MODIFIEZ CES VALEURS SELON VOTRE ENVIRONNEMENT
# ============================================================================

# Chemin vers le dossier contenant les fichiers TSV du dataset SMiLER
# Les fichiers attendus sont: en_corpora_train.tsv et en-full_corpora_train.tsv
DATASET_PATH = "."  # Modifiez avec le chemin de votre dataset

# Nombre de lignes à importer
NUM_SAMPLES = 20

# Configuration Neo4j (par défaut: utilise les variables d'environnement ou Docker)
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "relation_extraction_password")


# ============================================================================
# FONCTION D'IMPORT
# ============================================================================

def import_samples():
    """Importe quelques lignes du dataset dans Neo4j."""
    
    print("=" * 70)
    print(" IMPORT DE DATASET SMiLER DANS NEO4J (VERSION SIMPLIFIÉE)")
    print("=" * 70)
    print(f"\n📂 Dataset: {DATASET_PATH}")
    print(f"📊 Nombre d'exemples: {NUM_SAMPLES}")
    print(f"🔗 Neo4j: {NEO4J_URI}")
    print(f"👤 Utilisateur: {NEO4J_USER}")
    
    # 1. Charger le dataset
    print(f"\n1️⃣ Chargement du dataset...")
    try:
        df = load_smiler(DATASET_PATH)
        print(f"✅ Dataset chargé: {len(df)} lignes, {df['relation'].nunique()} types de relations")
    except FileNotFoundError as e:
        print(f"❌ Erreur: {e}")
        print(f"\n💡 Assurez-vous que les fichiers existent dans: {DATASET_PATH}")
        print("   Fichiers attendus:")
        print("   - en_corpora_train.tsv")
        print("   - en-full_corpora_train.tsv")
        return False
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return False
    
    # 2. Sélectionner des échantillons
    print(f"\n2️⃣ Sélection de {NUM_SAMPLES} échantillons...")
    df_samples = df.head(NUM_SAMPLES)
    
    # Afficher quelques exemples
    print("\n📋 Exemples sélectionnés:")
    for i, (idx, row) in enumerate(df_samples.iterrows()[:5], 1):
        sentence_preview = row['sentence'][:60] + "..." if len(row['sentence']) > 60 else row['sentence']
        print(f"   {i}. {row['e1']} --[{row['relation']}]--> {row['e2']}")
        print(f"      \"{sentence_preview}\"")
    if len(df_samples) > 5:
        print(f"   ... et {len(df_samples) - 5} autres")
    
    # 3. Connexion à Neo4j
    print(f"\n3️⃣ Connexion à Neo4j ({NEO4J_URI})...")
    graph = init_neo4j_connection(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    if graph is None:
        print("❌ Impossible de se connecter à Neo4j")
        print("\n💡 Vérifiez:")
        print("   - Que Neo4j est démarré (docker-compose up ou service local)")
        print("   - Que l'URI est correcte")
        print("   - Que les identifiants sont corrects")
        return False
    print("✅ Connexion établie")
    
    # 4. Import
    print(f"\n4️⃣ Import des relations...")
    success_count = 0
    for idx, (_, row) in enumerate(df_samples.iterrows(), 1):
        try:
            success = add_relation_to_graph(
                graph,
                row['e1'],
                row['e2'],
                row['relation'],
                row['sentence']
            )
            if success:
                success_count += 1
                if idx <= 5 or idx % 5 == 0:
                    print(f"   ✅ [{idx}/{NUM_SAMPLES}] {row['e1']} --[{row['relation']}]--> {row['e2']}")
        except Exception as e:
            print(f"   ❌ [{idx}/{NUM_SAMPLES}] Erreur: {e}")
    
    # 5. Résumé
    print(f"\n5️⃣ Résumé:")
    print(f"   ✅ Succès: {success_count}/{NUM_SAMPLES}")
    print(f"   📈 Taux: {(success_count/NUM_SAMPLES)*100:.1f}%")
    
    # Statistiques Neo4j
    try:
        node_count = graph.run("MATCH (n:Entity) RETURN count(n) as c").data()[0]['c']
        rel_count = graph.run("MATCH ()-[r]->() RETURN count(r) as c").data()[0]['c']
        print(f"   📍 Nœuds dans Neo4j: {node_count}")
        print(f"   🔗 Relations dans Neo4j: {rel_count}")
    except:
        pass
    
    print("\n" + "=" * 70)
    print("✅ IMPORT TERMINÉ!")
    print("=" * 70)
    print("\n💡 Prochaines étapes:")
    print("   - Ouvrir Neo4j Browser: http://localhost:7474")
    print("   - Exécuter: MATCH (n:Entity)-[r]->(m:Entity) RETURN n,r,m LIMIT 25")
    print("   - Ou utiliser l'app Flask pour visualiser")
    
    return True


if __name__ == "__main__":
    # Vérifier que le chemin du dataset est configuré
    if DATASET_PATH == ".":
        print("⚠️  ATTENTION: DATASET_PATH n'est pas configuré!")
        print("\nModifiez la variable DATASET_PATH dans ce fichier avec le chemin")
        print("vers le dossier contenant les fichiers TSV du dataset SMiLER.")
        print("\nExemple:")
        print('   DATASET_PATH = "C:/Users/MonUser/datasets/smiler"')
        print('   ou')
        print('   DATASET_PATH = "/home/user/datasets/smiler"')
        
        # Demander le chemin interactivement
        user_path = input("\nEntrez le chemin du dataset (ou appuyez sur Entrée pour quitter): ").strip()
        if user_path:
            DATASET_PATH = user_path
        else:
            sys.exit(1)
    
    import_samples()

