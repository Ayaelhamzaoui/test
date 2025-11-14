"""
Script pour importer quelques lignes du dataset SMiLER dans Neo4j.
Utilise les relations annotées directement du dataset (pas de prédiction).
"""

import os
import sys
import pandas as pd
from utils import init_neo4j_connection, add_relation_to_graph, load_smiler

def import_dataset_samples(
    dataset_path: str,
    num_samples: int = 20,
    neo4j_uri: str = None,
    neo4j_user: str = None,
    neo4j_password: str = None
):
    """
    Importe quelques lignes du dataset SMiLER dans Neo4j.
    
    Args:
        dataset_path: Chemin vers le dossier contenant les fichiers TSV du dataset SMiLER
        num_samples: Nombre de lignes à importer (par défaut: 20)
        neo4j_uri: URI de connexion Neo4j (par défaut: bolt://localhost:7687)
        neo4j_user: Utilisateur Neo4j (par défaut: neo4j)
        neo4j_password: Mot de passe Neo4j (par défaut: relation_extraction_password)
    """
    
    # Valeurs par défaut pour Neo4j
    if neo4j_uri is None:
        neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    if neo4j_user is None:
        neo4j_user = os.getenv("NEO4J_USER", "neo4j")
    if neo4j_password is None:
        neo4j_password = os.getenv("NEO4J_PASSWORD", "relation_extraction_password")
    
    print("=" * 60)
    print("IMPORT DE DATASET SMiLER DANS NEO4J")
    print("=" * 60)
    print(f"\n📂 Chemin du dataset: {dataset_path}")
    print(f"📊 Nombre d'exemples à importer: {num_samples}")
    print(f"🔗 Neo4j URI: {neo4j_uri}")
    print(f"👤 Utilisateur Neo4j: {neo4j_user}")
    print("\n" + "-" * 60)
    
    # 1. Charger le dataset
    print("\n1️⃣ Chargement du dataset SMiLER...")
    try:
        df = load_smiler(dataset_path)
        print(f"✅ Dataset chargé: {len(df)} lignes au total")
        print(f"   Colonnes: {list(df.columns)}")
        print(f"   Relations uniques: {df['relation'].nunique()} types")
    except FileNotFoundError as e:
        print(f"❌ Erreur: {e}")
        print("\nAssurez-vous que les fichiers suivants existent dans le dossier:")
        print(f"  - {os.path.join(dataset_path, 'en_corpora_train.tsv')}")
        print(f"  - {os.path.join(dataset_path, 'en-full_corpora_train.tsv')}")
        return
    except Exception as e:
        print(f"❌ Erreur lors du chargement: {e}")
        return
    
    # 2. Sélectionner quelques échantillons
    print(f"\n2️⃣ Sélection de {num_samples} échantillons...")
    df_samples = df.head(num_samples).copy()
    
    # Afficher un aperçu
    print("\n📋 Aperçu des échantillons sélectionnés:")
    print("-" * 60)
    for idx, row in df_samples.iterrows():
        print(f"\n[{idx+1}]")
        print(f"  Texte: {row['sentence'][:80]}...")
        print(f"  Entité 1: {row['e1']}")
        print(f"  Entité 2: {row['e2']}")
        print(f"  Relation: {row['relation']}")
    
    # 3. Connexion à Neo4j
    print(f"\n3️⃣ Connexion à Neo4j...")
    graph = init_neo4j_connection(neo4j_uri, neo4j_user, neo4j_password)
    if graph is None:
        print("❌ Impossible de se connecter à Neo4j")
        print("\nVérifiez que:")
        print("  - Neo4j est démarré")
        print("  - L'URI est correcte")
        print("  - Les identifiants sont corrects")
        return
    print("✅ Connexion à Neo4j établie")
    
    # 4. Import des relations
    print(f"\n4️⃣ Import des {num_samples} relations dans Neo4j...")
    print("-" * 60)
    
    success_count = 0
    error_count = 0
    
    for idx, row in df_samples.iterrows():
        entity1 = row['e1']
        entity2 = row['e2']
        relation = row['relation']
        sentence = row['sentence']
        
        try:
            # Ajouter la relation
            success = add_relation_to_graph(
                graph,
                entity1,
                entity2,
                relation,
                sentence
            )
            
            if success:
                success_count += 1
                print(f"✅ [{idx+1}/{num_samples}] {entity1} --[{relation}]--> {entity2}")
            else:
                error_count += 1
                print(f"❌ [{idx+1}/{num_samples}] Erreur pour {entity1} --[{relation}]--> {entity2}")
        except Exception as e:
            error_count += 1
            print(f"❌ [{idx+1}/{num_samples}] Exception: {e}")
    
    # 5. Résumé
    print("\n" + "=" * 60)
    print("📊 RÉSUMÉ DE L'IMPORT")
    print("=" * 60)
    print(f"✅ Relations importées avec succès: {success_count}")
    print(f"❌ Erreurs: {error_count}")
    print(f"📈 Taux de succès: {(success_count/num_samples)*100:.1f}%")
    
    # 6. Vérification dans Neo4j
    print(f"\n5️⃣ Vérification dans Neo4j...")
    try:
        query = "MATCH (n:Entity) RETURN count(n) as node_count"
        result = graph.run(query).data()
        node_count = result[0]['node_count'] if result else 0
        
        query = "MATCH ()-[r]->() RETURN count(r) as rel_count"
        result = graph.run(query).data()
        rel_count = result[0]['rel_count'] if result else 0
        
        print(f"   📍 Nombre de nœuds Entity dans Neo4j: {node_count}")
        print(f"   🔗 Nombre de relations dans Neo4j: {rel_count}")
    except Exception as e:
        print(f"   ⚠️ Erreur lors de la vérification: {e}")
    
    print("\n" + "=" * 60)
    print("✅ Import terminé!")
    print("=" * 60)
    print("\n💡 Vous pouvez maintenant:")
    print("   - Visualiser le graphe dans Neo4j Browser: http://localhost:7474")
    print("   - Ou utiliser l'application Flask pour visualiser les relations")


if __name__ == "__main__":
    # Configuration
    # Modifiez ces valeurs selon votre configuration
    
    # Chemin vers le dossier contenant les fichiers TSV du dataset SMiLER
    DATASET_PATH = input("\n📂 Entrez le chemin vers le dossier du dataset SMiLER: ").strip()
    
    if not DATASET_PATH:
        print("❌ Chemin du dataset requis!")
        sys.exit(1)
    
    if not os.path.exists(DATASET_PATH):
        print(f"❌ Le dossier '{DATASET_PATH}' n'existe pas!")
        sys.exit(1)
    
    # Nombre d'exemples à importer
    num_samples_input = input("📊 Nombre d'exemples à importer (défaut: 20): ").strip()
    NUM_SAMPLES = int(num_samples_input) if num_samples_input.isdigit() else 20
    
    # Configuration Neo4j (optionnel, utilise les valeurs par défaut si vide)
    print("\n⚙️ Configuration Neo4j (appuyez sur Entrée pour utiliser les valeurs par défaut):")
    neo4j_uri_input = input("   URI Neo4j (défaut: bolt://localhost:7687): ").strip()
    neo4j_user_input = input("   Utilisateur Neo4j (défaut: neo4j): ").strip()
    neo4j_password_input = input("   Mot de passe Neo4j (défaut: relation_extraction_password): ").strip()
    
    NEO4J_URI = neo4j_uri_input if neo4j_uri_input else None
    NEO4J_USER = neo4j_user_input if neo4j_user_input else None
    NEO4J_PASSWORD = neo4j_password_input if neo4j_password_input else None
    
    # Lancer l'import
    import_dataset_samples(
        dataset_path=DATASET_PATH,
        num_samples=NUM_SAMPLES,
        neo4j_uri=NEO4J_URI,
        neo4j_user=NEO4J_USER,
        neo4j_password=NEO4J_PASSWORD
    )

