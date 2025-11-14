# # Remplace / complète les fonctions dans ton module utils.py par ce bloc.

# import re
# import os
# import spacy
# import joblib
# import numpy as np
# from typing import List, Tuple, Optional, Dict
# from py2neo import Graph, Node, Relationship
# from collections import deque
# from scipy.sparse import hstack, csr_matrix

# # Charger SpaCy (déjà dans ton fichier, mais on remet la sécurité)
# try:
#     nlp = spacy.load("en_core_web_sm")
# except OSError:
#     print("⚠️  Modèle SpaCy 'en_core_web_sm' non trouvé. Exécutez: python -m spacy download en_core_web_sm")
#     nlp = None


# def find_entity_in_doc(doc, entity_text: str, start_char: Optional[int] = None) -> Optional[int]:
#     """
#     Trouve l'index du token correspondant à une entité dans un document SpaCy.
#     Utilise doc.char_span si possible (meilleure robustesse pour entités multi-mots).
#     Retourne l'index du premier token de l'entité ou None si non trouvé.
#     """
#     if doc is None or not entity_text:
#         return None

#     entity_text_strip = entity_text.strip()
#     # 1) Si on a un start_char fourni, tenter doc.char_span directement
#     if start_char is not None:
#         span = doc.char_span(start_char, start_char + len(entity_text_strip), alignment_mode="expand")
#         if span is not None:
#             return int(span.start)

#     # 2) Chercher la première occurrence textuelle dans le texte (cas le plus fiable)
#     doc_text = doc.text
#     idx = doc_text.lower().find(entity_text_strip.lower())
#     if idx != -1:
#         span = doc.char_span(idx, idx + len(entity_text_strip), alignment_mode="expand")
#         if span is not None:
#             return int(span.start)

#     # 3) Tenter de trouver une entité nommée (SpaCy) qui correspond exactement
#     for ent in doc.ents:
#         if ent.text.lower() == entity_text_strip.lower():
#             return int(ent.start)

#     # 4) Fallback token matching: chercher séquence de tokens qui correspond aux mots de l'entité
#     entity_words = [w for w in re.split(r"\s+", entity_text_strip) if w]
#     if len(entity_words) == 0:
#         return None
#     for i in range(len(doc) - len(entity_words) + 1):
#         seq = " ".join([doc[i + j].text for j in range(len(entity_words))]).lower()
#         if seq == " ".join(entity_words).lower():
#             return int(i)

#     # 5) Fallback: chercher token qui contient le premier mot
#     first_word = entity_words[0].lower()
#     for token in doc:
#         if first_word in token.text.lower() or token.text.lower() in first_word:
#             return int(token.i)

#     return None


# def shortest_dependency_path(doc, ent1_text: str, ent2_text: str, ent1_pos: Optional[int] = None, ent2_pos: Optional[int] = None) -> str:
#     """
#     Wrapper pour calculer le SDP entre deux entités données par texte.
#     Retourne une chaîne (tokens séparés par des espaces) ou "NO_PATH"/"NO_LCA".
#     """
#     if doc is None:
#         return "NO_PATH"

#     e1_idx = find_entity_in_doc(doc, ent1_text, start_char=ent1_pos)
#     e2_idx = find_entity_in_doc(doc, ent2_text, start_char=ent2_pos)

#     if e1_idx is None or e2_idx is None:
#         return "NO_LCA"

#     # Re-utiliser la logique BFS pour SDP
#     n = len(doc)
#     graph = [[] for _ in range(n)]
#     for token in doc:
#         if token.head.i != token.i:
#             graph[token.head.i].append((token.i, token.dep_))
#             graph[token.i].append((token.head.i, token.dep_))

#     queue = deque([(e1_idx, [e1_idx])])
#     visited = {e1_idx}
#     while queue:
#         current, path = queue.popleft()
#         if current == e2_idx:
#             sdp_tokens = [doc[idx].text for idx in path]
#             return " ".join(sdp_tokens)
#         for neighbor, _ in graph[current]:
#             if neighbor not in visited:
#                 visited.add(neighbor)
#                 queue.append((neighbor, path + [neighbor]))

#     return "NO_PATH"


# def detect_entities_relations(text: str,
#                               vectorizer_svm=None,
#                               best_svm=None,
#                               min_sdp_len: int = 1,
#                               max_sdp_len: int = 12,
#                               valid_labels: Optional[set] = None) -> List[Dict]:
#     """
#     Détecte automatiquement les entités et prédit les relations avec le modèle SVM (ou tout modèle compatible).
#     - text: phrase complète (ou phrase déjà nettoyée)
#     - vectorizer_svm: objet vectorizer (TF-IDF)
#     - best_svm: modèle entraîné (doit exposer predict et décision_function ou predict_proba)
#     - renvoie une liste de dicts: {entity_1, entity_2, SDP, relation_predite, confidence}

#     Améliorations apportées:
#     - détection robuste des entités multi-mots (doc.ents + heuristiques PROPN)
#     - ordre des entités par position d'apparition dans le texte
#     - heuristique simple de résolution de pronom: mappe 'he/she/they' au dernier PERSON précédent dans la phrase
#     """
#     if nlp is None:
#         raise RuntimeError("SpaCy non chargé. Installez 'en_core_web_sm' et rechargez SpaCy.")

#     if valid_labels is None:
#         valid_labels = {"PERSON", "GPE", "LOC", "ORG", "PRODUCT", "EVENT"}

#     doc = nlp(text)
#     results = []

#     # 1) Récupérer les entités détectées par SpaCy (avec leur position)
#     ents_spacy = [(ent.start_char, ent.end_char, ent.text, ent.label_) for ent in doc.ents if ent.label_ in valid_labels]

#     # 2) Heuristique: regrouper tokens PROPN consécutifs non détectés par SpaCy
#     propn_spans = []
#     i = 0
#     while i < len(doc):
#         if doc[i].pos_ == "PROPN":
#             j = i + 1
#             while j < len(doc) and doc[j].pos_ == "PROPN":
#                 j += 1
#             span_text = doc[i:j].text
#             span_start = doc[i].idx
#             span_end = doc[j-1].idx + len(doc[j-1].text)
#             # éviter doublons: si ce span chevauche une entité spacy déjà prise => skip
#             overlap = False
#             for s,e,_,_ in ents_spacy:
#                 if not (span_end <= s or span_start >= e):  # chevauche
#                     overlap = True
#                     break
#             if not overlap:
#                 propn_spans.append((span_start, span_end, span_text, "PROPN"))
#             i = j
#         else:
#             i += 1

#     # 3) Combiner et trier par position
#     combined = ents_spacy + propn_spans
#     combined = sorted(combined, key=lambda x: x[0])  # tri par start_char

#     # Construire listes entities et positions
#     entities = [c[2] for c in combined]
#     positions = [(c[0], c[1], c[3]) for c in combined]  # (start,end,label)

#     # 4) Si moins de 2 entités détectées, on retente une détection plus permissive:
#     if len(entities) < 2:
#         # prendre les proper nouns isolés (même un seul token) si existants
#         propn_tokens = [token for token in doc if token.pos_ == "PROPN"]
#         for token in propn_tokens:
#             if token.text not in entities:
#                 entities.append(token.text)
#                 positions.append((token.idx, token.idx + len(token.text), "PROPN"))
#         # toujours si moins de 2, on essaie noun_chunks (en dernier recours)
#         if len(entities) < 2:
#             for chunk in doc.noun_chunks:
#                 if chunk.text not in entities:
#                     entities.append(chunk.text)
#                     positions.append((chunk.start_char, chunk.end_char, "NOUN_CHUNK"))
#                 if len(entities) >= 2:
#                     break

#     # 5) Simple coref heuristics: map pronouns to previous PERSON if present
#     #    (ex: "Barack Obama ... he ...")
#     pronouns = {"he", "she", "they", "him", "her", "them"}
#     mapped_entities = []
#     last_person = None
#     # build list of (text, (start,end,label))
#     for ent_text, pos in zip(entities, positions):
#         start_char = pos[0]
#         # if entity is pronoun token, map to last_person
#         if ent_text.strip().lower() in pronouns and last_person is not None:
#             mapped_entities.append((last_person, None, "COREF"))
#         else:
#             mapped_entities.append((ent_text, pos, pos[2] if len(pos) > 2 else None))
#             if pos[2] == "PERSON":
#                 last_person = ent_text

#     # Normalize back to lists of entity texts and positions (positions may be None for mapped)
#     final_entities = []
#     final_positions = []
#     for ent, pos, label in mapped_entities:
#         final_entities.append(ent)
#         if isinstance(pos, tuple):
#             final_positions.append(pos)
#         else:
#             final_positions.append((None, None, label))

#     # 6) Parcourir toutes les paires (i<j) et prédire
#     for i in range(len(final_entities)):
#         for j in range(i + 1, len(final_entities)):
#             e1 = final_entities[i]
#             e2 = final_entities[j]
#             pos1 = final_positions[i]
#             pos2 = final_positions[j]
#             # éviter paires identiques ou inclusion complète (ex: "United States" vs "States")
#             if e1.strip().lower() == e2.strip().lower():
#                 continue
#             if e1.strip().lower() in e2.strip().lower() and len(e1.split()) < 3:
#                 continue
#             if e2.strip().lower() in e1.strip().lower() and len(e2.split()) < 3:
#                 continue

#             # Calculer SDP (wrapper)
#             sdp = shortest_dependency_path(doc, e1, e2, ent1_pos=pos1[0] if pos1 else None, ent2_pos=pos2[0] if pos2 else None)
#             if sdp in ["NO_PATH", "NO_LCA", ""]:
#                 continue

#             # Filtrer selon longueur du SDP
#             sdp_len = len(sdp.split())
#             if sdp_len < min_sdp_len or sdp_len > max_sdp_len:
#                 continue

#             # Construire feature pour SVM
#             feature = f"{text} {e1} {e2} {sdp}".lower()

#             # Vectoriser et prédire si les objets sont fournis
#             relation_pred = "UNKNOWN"
#             confidence = 0.0
#             try:
#                 if vectorizer_svm is not None and best_svm is not None:
#                     X_new = vectorizer_svm.transform([feature])
#                     # gérer dimension mismatch grace à csr padding/truncation (comme tu avais)
#                     expected_features = getattr(best_svm, "n_features_in_", None)
#                     actual_features = X_new.shape[1]
#                     if expected_features is not None and actual_features != expected_features:
#                         if actual_features < expected_features:
#                             padding = csr_matrix((X_new.shape[0], expected_features - actual_features))
#                             X_new = hstack([X_new, padding])
#                         else:
#                             X_new = X_new[:, :expected_features]
#                     pred = best_svm.predict(X_new)[0]
#                     relation_pred = pred
#                     if hasattr(best_svm, "predict_proba"):
#                         proba = best_svm.predict_proba(X_new)[0]
#                         confidence = float(np.max(proba))
#                     elif hasattr(best_svm, "decision_function"):
#                         df_val = best_svm.decision_function(X_new)
#                         # si multi-dim
#                         if isinstance(df_val, np.ndarray):
#                             score = df_val
#                             # si multi-classe -> prendre max
#                             if score.ndim > 0:
#                                 score_val = np.max(score)
#                             else:
#                                 score_val = float(score)
#                         else:
#                             score_val = float(df_val)
#                         # approx sigmoid
#                         confidence = float(1.0 / (1.0 + np.exp(-score_val)))
#                 else:
#                     # Si pas de modèle fourni, on renvoie SDP pour inspection
#                     relation_pred = "NO_MODEL"
#                     confidence = 0.0
#             except Exception as err:
#                 # log et continuer
#                 print(f"⚠️ Erreur prediction pour pair ({e1}, {e2}): {err}")
#                 relation_pred = "ERROR"
#                 confidence = 0.0

#             results.append({
#                 "entity_1": e1,
#                 "entity_2": e2,
#                 "start_1": pos1[0] if pos1 else None,
#                 "end_1": pos1[1] if pos1 else None,
#                 "start_2": pos2[0] if pos2 else None,
#                 "end_2": pos2[1] if pos2 else None,
#                 "SDP": sdp,
#                 "relation_predite": relation_pred,
#                 "confidence": confidence
#             })

#     return results


# # ============================================================================
# # Fonctions de compatibilité et utilitaires pour l'application Flask
# # ============================================================================

# def extract_features_for_prediction(text: str, entity1: str, entity2: str, sdp: List[str]) -> str:
#     """
#     Construit la feature string pour la prédiction (compatible avec TF-IDF).
    
#     Args:
#         text: Texte original
#         entity1: Première entité
#         entity2: Deuxième entité
#         sdp: Shortest Dependency Path (liste de tokens)
        
#     Returns:
#         String de features combinant le texte, entités et SDP
#     """
#     sdp_str = " ".join(sdp) if isinstance(sdp, list) else str(sdp)
#     feature_str = f"{text} {entity1} {entity2} {sdp_str}"
#     return feature_str.lower()


# def extract_entities_from_text(text: str) -> Tuple[List[str], List[Tuple[int, int, str]]]:
#     """
#     Extrait les entités nommées d'un texte en utilisant SpaCy NER.
    
#     Args:
#         text: Texte à analyser
        
#     Returns:
#         Tuple contenant:
#         - Liste des entités trouvées (textes)
#         - Liste des tuples (start_idx, end_idx, label) pour chaque entité
#     """
#     if nlp is None:
#         return [], []
    
#     doc = nlp(text)
#     entities = []
#     entity_positions = []
    
#     for ent in doc.ents:
#         entities.append(ent.text)
#         entity_positions.append((ent.start_char, ent.end_char, ent.label_))
    
#     return entities, entity_positions


# def extract_annotated_entities(text: str) -> Tuple[Optional[str], Optional[str], str]:
#     """
#     Extrait les entités annotées avec <e1>...</e1> et <e2>...</e2>.
    
#     Args:
#         text: Texte avec annotations
        
#     Returns:
#         Tuple (entity1, entity2, cleaned_text)
#     """
#     e1_pattern = r'<e1>(.*?)</e1>'
#     e2_pattern = r'<e2>(.*?)</e2>'
    
#     e1_match = re.search(e1_pattern, text)
#     e2_match = re.search(e2_pattern, text)
    
#     entity1 = e1_match.group(1) if e1_match else None
#     entity2 = e2_match.group(1) if e2_match else None
    
#     # Nettoyer le texte en enlevant les annotations
#     cleaned_text = re.sub(r'<e1>|</e1>|<e2>|</e2>', '', text)
    
#     return entity1, entity2, cleaned_text


# def init_neo4j_connection(uri: str = "bolt://localhost:7687", 
#                           user: str = "neo4j", 
#                           password: str = "jtxeBhrpu-VEoWMt4_f6errn7pnJKHUNLRc1Yb6C4dI") -> Optional[Graph]:
#     """
#     Initialise la connexion à Neo4j.
    
#     Args:
#         uri: URI de connexion Neo4j
#         user: Nom d'utilisateur
#         password: Mot de passe
        
#     Returns:
#         Objet Graph Neo4j ou None en cas d'erreur
#     """
#     try:
#         graph = Graph(uri, auth=(user, password))
#         # Tester la connexion
#         graph.run("RETURN 1")
#         return graph
#     except Exception as e:
#         print(f"⚠️  Erreur de connexion à Neo4j: {e}")
#         print("   Assurez-vous que Neo4j est démarré et que les identifiants sont corrects.")
#         return None


# def add_relation_to_graph(graph: Graph, entity1: str, entity2: str, 
#                          relation: str, text: str = "") -> bool:
#     """
#     Ajoute une relation au graphe Neo4j.
    
#     Args:
#         graph: Objet Graph Neo4j
#         entity1: Première entité
#         entity2: Deuxième entité
#         relation: Relation prédite
#         text: Texte source (optionnel)
        
#     Returns:
#         True si succès, False sinon
#     """
#     try:
#         # Créer ou obtenir les nœuds d'entités
#         node1 = Node("Entity", name=entity1)
#         node2 = Node("Entity", name=entity2)
        
#         # Utiliser merge pour éviter les doublons
#         graph.merge(node1, "Entity", "name")
#         graph.merge(node2, "Entity", "name")
        
#         # Créer la relation
#         rel = Relationship(node1, relation.upper(), node2, source_text=text)
#         graph.merge(rel)
        
#         return True
#     except Exception as e:
#         print(f"Erreur lors de l'ajout au graphe: {e}")
#         return False


# def get_all_relations_from_graph(graph: Graph) -> List[Dict]:
#     """
#     Récupère toutes les relations du graphe Neo4j.
    
#     Args:
#         graph: Objet Graph Neo4j
        
#     Returns:
#         Liste de dictionnaires avec les informations des relations
#     """
#     try:
#         query = """
#         MATCH (e1:Entity)-[r]->(e2:Entity)
#         RETURN e1.name as entity1, type(r) as relation, e2.name as entity2, r.source_text as text
#         ORDER BY e1.name, e2.name
#         """
#         result = graph.run(query).data()
#         return result
#     except Exception as e:
#         print(f"Erreur lors de la récupération du graphe: {e}")
#         return []


# def clear_neo4j_database(graph: Graph) -> bool:
#     """
#     Vide complètement la base de données Neo4j en supprimant tous les nœuds et relations.
    
#     Args:
#         graph: Objet Graph Neo4j
        
#     Returns:
#         True si succès, False sinon
#     """
#     try:
#         # Supprimer tous les nœuds et relations
#         query = "MATCH (n) DETACH DELETE n"
#         graph.run(query)
#         print("✅ Base de données Neo4j vidée avec succès")
#         return True
#     except Exception as e:
#         print(f"❌ Erreur lors du vidage de la base de données: {e}")
#         return False


# def process_text_for_all_relations(text: str, 
#                                    model_path: Optional[str] = None,
#                                    vectorizer_path: Optional[str] = None) -> Dict:
#     """
#     Traite un texte complet pour extraire TOUTES les relations entre toutes les paires d'entités.
#     Utilise la nouvelle fonction detect_entities_relations avec chargement automatique des modèles.
    
#     Args:
#         text: Texte à traiter
#         model_path: Chemin vers le modèle (par défaut: models/relation_model.pkl)
#         vectorizer_path: Chemin vers le vectorizer (par défaut: models/vectorizer.pkl)
        
#     Returns:
#         Dictionnaire avec les résultats contenant une liste de toutes les relations extraites
#     """
#     try:
#         if nlp is None:
#             return {
#                 "success": False,
#                 "error": "Modèle SpaCy non chargé. Vérifiez que 'en_core_web_sm' est installé."
#             }
        
#         # Vérifier si le texte contient des annotations
#         entity1, entity2, cleaned_text = extract_annotated_entities(text)
        
#         # Si annotations présentes, traiter comme une seule relation
#         if entity1 is not None and entity2 is not None:
#             # Charger les modèles
#             if model_path is None:
#                 utils_dir = os.path.dirname(os.path.abspath(__file__))
#                 model_path = os.path.join(utils_dir, "models", "relation_model.pkl")
#             if vectorizer_path is None:
#                 utils_dir = os.path.dirname(os.path.abspath(__file__))
#                 vectorizer_path = os.path.join(utils_dir, "models", "vectorizer.pkl")
            
#             if not os.path.exists(model_path) or not os.path.exists(vectorizer_path):
#                 return {
#                     "success": False,
#                     "error": f"Modèles non trouvés: {model_path} ou {vectorizer_path}"
#                 }
            
#             vectorizer = joblib.load(vectorizer_path)
#             model = joblib.load(model_path)
            
#             # Utiliser detect_entities_relations avec le texte annoté
#             results = detect_entities_relations(
#                 cleaned_text,
#                 vectorizer_svm=vectorizer,
#                 best_svm=model,
#                 min_sdp_len=1,
#                 max_sdp_len=12
#             )
            
#             # Filtrer pour ne garder que la paire annotée
#             filtered_results = [
#                 r for r in results 
#                 if (r["entity_1"].lower() == entity1.lower() and r["entity_2"].lower() == entity2.lower()) or
#                    (r["entity_1"].lower() == entity2.lower() and r["entity_2"].lower() == entity1.lower())
#             ]
            
#             if filtered_results:
#                 result = filtered_results[0]
#                 return {
#                     "success": True,
#                     "relations": [{
#                         "entity1": result["entity_1"],
#                         "entity2": result["entity_2"],
#                         "sdp": result["SDP"].split() if isinstance(result["SDP"], str) else result["SDP"],
#                         "relation": result["relation_predite"],
#                         "confidence": result["confidence"],
#                         "text": cleaned_text
#                     }],
#                     "text": cleaned_text
#                 }
#             else:
#                 return {
#                     "success": False,
#                     "error": f"Impossible de trouver une relation entre '{entity1}' et '{entity2}'"
#                 }
        
#         # Charger les modèles
#         if model_path is None:
#             utils_dir = os.path.dirname(os.path.abspath(__file__))
#             model_path = os.path.join(utils_dir, "models", "relation_model.pkl")
#         if vectorizer_path is None:
#             utils_dir = os.path.dirname(os.path.abspath(__file__))
#             vectorizer_path = os.path.join(utils_dir, "models", "vectorizer.pkl")
        
#         if not os.path.exists(model_path) or not os.path.exists(vectorizer_path):
#             return {
#                 "success": False,
#                 "error": f"Modèles non trouvés: {model_path} ou {vectorizer_path}"
#             }
        
#         vectorizer = joblib.load(vectorizer_path)
#         model = joblib.load(model_path)
        
#         # Utiliser detect_entities_relations pour détecter automatiquement toutes les relations
#         results = detect_entities_relations(
#             cleaned_text,
#             vectorizer_svm=vectorizer,
#             best_svm=model,
#             min_sdp_len=1,
#             max_sdp_len=12
#         )
        
#         if not results:
#             return {
#                 "success": False,
#                 "error": "Aucune relation pertinente n'a pu être extraite entre les entités détectées."
#             }
        
#         # Convertir le format de retour pour compatibilité avec app.py
#         relations = []
#         entities_found = set()
        
#         for result in results:
#             # Filtrer les relations non pertinentes
#             if result["relation_predite"] in {"UNKNOWN", "NO_MODEL", "ERROR"}:
#                 continue
#             if result["confidence"] < 0.30:  # Seuil de confiance minimum
#                 continue
            
#             relations.append({
#                 "entity1": result["entity_1"],
#                 "entity2": result["entity_2"],
#                 "sdp": result["SDP"].split() if isinstance(result["SDP"], str) else result["SDP"],
#                 "relation": result["relation_predite"],
#                 "confidence": result["confidence"],
#                 "text": cleaned_text
#             })
            
#             entities_found.add(result["entity_1"])
#             entities_found.add(result["entity_2"])
        
#         if not relations:
#             return {
#                 "success": False,
#                 "error": "Aucune relation pertinente n'a pu être extraite. Essayez d'augmenter le seuil de confiance ou d'annoter manuellement les entités."
#             }
        
#         # Trier les relations par confiance décroissante
#         relations.sort(key=lambda x: x.get("confidence", 0), reverse=True)
        
#         return {
#             "success": True,
#             "relations": relations,
#             "text": cleaned_text,
#             "entities_found": list(entities_found)
#         }
        
#     except ValueError as e:
#         return {
#             "success": False,
#             "error": str(e)
#         }
#     except Exception as e:
#         import traceback
#         error_msg = f"Erreur inattendue lors du traitement: {str(e)}"
#         print(error_msg)
#         print(traceback.format_exc())
#         return {
#             "success": False,
#             "error": error_msg
#         }


# def process_text_for_relation_extraction(text: str, 
#                                         model_path: Optional[str] = None,
#                                         vectorizer_path: Optional[str] = None) -> Dict:
#     """
#     Traite un texte complet pour l'extraction de relations (une seule relation).
#     Utilise process_text_for_all_relations et retourne la première relation.
    
#     Args:
#         text: Texte à traiter
#         model_path: Chemin vers le modèle (par défaut: models/relation_model.pkl)
#         vectorizer_path: Chemin vers le vectorizer (par défaut: models/vectorizer.pkl)
        
#     Returns:
#         Dictionnaire avec les résultats (entities, sdp, relation, confidence)
#     """
#     result = process_text_for_all_relations(text, model_path, vectorizer_path)
    
#     if result.get("success") and result.get("relations"):
#         # Retourner la première relation au format attendu
#         first_rel = result["relations"][0]
#         return {
#             "success": True,
#             "entity1": first_rel["entity1"],
#             "entity2": first_rel["entity2"],
#             "sdp": first_rel["sdp"],
#             "relation": first_rel["relation"],
#             "confidence": first_rel["confidence"],
#             "text": result.get("text", text)
#         }
#     else:
#         return result


# utils.py
# ============================================
# Relation Extraction utilities (SMiLER + SVM + SDP + NER + Postprocessing + Neo4j)
# ============================================

import os
import re
import itertools
from typing import Dict, List, Optional, Tuple

import pandas as pd
import numpy as np
from tqdm import tqdm
import spacy
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.metrics import classification_report
import joblib
from py2neo import Graph, Node, Relationship
from scipy.sparse import csr_matrix, hstack

# ---------------------------
# Global parameters
# ---------------------------
RANDOM_STATE = 42
TARGET_PER_CLASS = 2000
NEO4J_INSERT_LIMIT = 500

# ---------------------------
# Load spaCy (NER + parser)
# ---------------------------
try:
    nlp = spacy.load("en_core_web_sm")
except Exception:
    nlp = None
    print("⚠️ spaCy model 'en_core_web_sm' not loaded. Run: python -m spacy download en_core_web_sm")

# ---------------------------
# Text utilities
# ---------------------------
def clean_text(text: str) -> str:
    """Lowercase, remove non-alnum (except spaces), collapse multiple spaces."""
    if not isinstance(text, str):
        return ""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_annotated_entities(text: str) -> Tuple[Optional[str], Optional[str], str]:
    """Extract <e1>...</e1> and <e2>...</e2> annotations and return cleaned text."""
    if not isinstance(text, str):
        return None, None, ""

    e1_pattern = r"<e1>(.*?)</e1>"
    e2_pattern = r"<e2>(.*?)</e2>"

    e1_match = re.search(e1_pattern, text)
    e2_match = re.search(e2_pattern, text)

    entity1 = e1_match.group(1).strip() if e1_match else None
    entity2 = e2_match.group(1).strip() if e2_match else None

    cleaned_text = re.sub(r"</?e1>|</?e2>", "", text)
    return entity1, entity2, cleaned_text.strip()

# ---------------------------
# Dataset loader (expects files extracted locally)
# ---------------------------
def load_smiler(path: str):
    """
    Load SMiLER train TSV files (expected to be in `path`).
    Returns a cleaned DataFrame with columns: sentence, e1, e2, relation
    """
    f1 = os.path.join(path, "en_corpora_train.tsv")
    f2 = os.path.join(path, "en-full_corpora_train.tsv")
    if not os.path.exists(f1) or not os.path.exists(f2):
        raise FileNotFoundError(f"Expected SMiLER files not found in {path}")
    df1 = pd.read_csv(f1, sep="\t")
    df2 = pd.read_csv(f2, sep="\t")
    df = pd.concat([df1, df2], ignore_index=True)
    df = df[["text", "entity_1", "entity_2", "label"]].copy()
    df.columns = ["sentence", "e1", "e2", "relation"]
    df["sentence"] = df["sentence"].fillna("").astype(str).apply(clean_text)
    df["e1"] = df["e1"].fillna("").astype(str)
    df["e2"] = df["e2"].fillna("").astype(str)
    return df

# ---------------------------
# Balancing
# ---------------------------
def balance_dataset(df: pd.DataFrame, target_per_class: int = TARGET_PER_CLASS) -> pd.DataFrame:
    """Undersample/oversample each relation to target_per_class examples."""
    out = []
    for rel, g in df.groupby("relation"):
        if len(g) >= target_per_class:
            out.append(g.sample(target_per_class, random_state=RANDOM_STATE))
        else:
            out.append(g.sample(target_per_class, replace=True, random_state=RANDOM_STATE))
    df_bal = pd.concat(out, ignore_index=True)
    df_bal = df_bal.sample(frac=1, random_state=RANDOM_STATE).reset_index(drop=True)
    return df_bal

# ---------------------------
# SDP utilities (dependency path)
# ---------------------------
def find_token_for_entity(doc, entity_text: str):
    """Heuristic: match first token of the entity (case-insensitive)."""
    if not entity_text or not isinstance(entity_text, str):
        return None
    first = entity_text.split()[0].lower()
    for tok in doc:
        if tok.text.lower() == first:
            return tok
    return None

def shortest_dependency_path(doc, e1_text: str, e2_text: str):
    """
    Compute simple SDP between e1 and e2 by finding first token match and walking ancestors.
    Returns empty string if not found.
    """
    t1 = find_token_for_entity(doc, e1_text)
    t2 = find_token_for_entity(doc, e2_text)
    if t1 is None or t2 is None:
        return ""
    ancestors1 = [t1] + list(t1.ancestors)
    ancestors2 = [t2] + list(t2.ancestors)
    common = set(ancestors1) & set(ancestors2)
    if not common:
        return ""
    lca = list(common)[0]
    path1 = []
    tok = t1
    while tok != lca:
        path1.append(tok.text)
        tok = tok.head
    path1.append(lca.text)
    path2 = []
    tok = t2
    while tok != lca:
        path2.append(tok.text)
        tok = tok.head
    path2 = list(reversed(path2))
    return " ".join(path1 + path2)

def compute_sdp_column(df: pd.DataFrame, sentence_col="sentence", e1_col="e1", e2_col="e2") -> pd.DataFrame:
    """Compute SDP for every row and add columns 'SDP' and 'features'."""
    sdp_list = []
    for _, row in tqdm(df.iterrows(), total=len(df), desc="Compute SDP"):
        sent = row[sentence_col]
        try:
            doc = nlp(sent)
            sdp = shortest_dependency_path(doc, row[e1_col], row[e2_col])
        except Exception:
            sdp = ""
        sdp_list.append(sdp)
    df = df.copy()
    df["SDP"] = sdp_list
    df["features"] = (df[sentence_col] + " " + df[e1_col] + " " + df[e2_col] + " " + df["SDP"]).fillna("")
    return df

# ---------------------------
# Training: TF-IDF + LinearSVC
# ---------------------------
def train_and_save_svm(df: pd.DataFrame, model_path="svm_relation_model.pkl", vect_path="vectorizer_tfidf.pkl"):
    """
    Train LinearSVC with TF-IDF features, gridsearch on C, save model & vectorizer.
    Returns (best_model, vectorizer, X_test, y_test, meta_test)
    """
    X = df["features"]
    y = df["relation"]
    meta = df[["e1", "e2"]].reset_index(drop=True)

    X_train, X_test, y_train, y_test, meta_train, meta_test = train_test_split(
        X, y, meta, test_size=0.2, random_state=RANDOM_STATE, stratify=y
    )

    vectorizer = TfidfVectorizer(ngram_range=(1,2), min_df=3, stop_words="english")
    X_train_vec = vectorizer.fit_transform(X_train)
    X_test_vec = vectorizer.transform(X_test)

    params = {"C": [0.1, 1, 5]}
    model = LinearSVC(class_weight="balanced", max_iter=10000, random_state=RANDOM_STATE)

    grid = GridSearchCV(model, params, cv=3, scoring="f1_macro", n_jobs=-1, verbose=1)
    grid.fit(X_train_vec, y_train)
    best = grid.best_estimator_
    y_pred = best.predict(X_test_vec)

    print("Best params:", grid.best_params_)
    print(classification_report(y_test, y_pred, digits=3))

    joblib.dump(best, model_path)
    joblib.dump(vectorizer, vect_path)
    print(f"Saved model -> {model_path}, vectorizer -> {vect_path}")

    # return objects for interactive use
    return best, vectorizer, X_test_vec, y_test, meta_test

# ---------------------------
# NER helpers & type detection
# ---------------------------
def detect_type_spacy(entity: str):
    """
    Use spaCy NER to get a coarse type for an entity.
    Returns labels like PERSON, ORG, GPE, LOC, DATE, WORK_OF_ART, etc.
    Falls back to heuristics if spaCy finds nothing.
    """
    if not isinstance(entity, str) or entity.strip() == "":
        return "OTHER"
    try:
        doc = nlp(entity)
        for ent in doc.ents:
            return ent.label_  # return first entity label
    except Exception:
        pass
    # heuristic: if starts with uppercase -> likely PERSON/Proper noun
    if entity.split()[0].istitle():
        return "PERSON"
    return "OTHER"

# ---------------------------
# Post-processing rules (coherence)
# ---------------------------
def postprocess_relation(e1: str, e2: str, relation_pred: str):
    """
    Return either relation_pred or 'no_relation' if coherence rules fail.
    Rules cover the 36 relations you provided.
    """
    t1 = detect_type_spacy(e1)
    t2 = detect_type_spacy(e2)

    # Person-person relations
    if relation_pred in {"has-parent", "has-spouse", "has-sibling", "has-child"}:
        if not (t1 == "PERSON" and t2 == "PERSON"):
            return "no_relation"

    # Place / country
    if relation_pred == "birth-place" and t2 not in {"GPE", "LOC"}:
        return "no_relation"
    if relation_pred == "from-country" and t2 != "GPE":
        return "no_relation"
    if relation_pred == "has-nationality" and t2 != "GPE":
        return "no_relation"

    # Organization relations
    if relation_pred in {"headquarters"} and not (t1 == "ORG" and t2 == "GPE"):
        return "no_relation"
    if relation_pred in {"org-has-founder", "org-has-member", "org-leader"} and not (t1 == "ORG" and t2 == "PERSON"):
        return "no_relation"

    # Work of art / movies
    if relation_pred in {"movie-has-director", "starring", "has-author", "won-award"}:
        if not (t2 == "PERSON" or t1 in {"WORK_OF_ART", "OTHER"}):
            return "no_relation"

    # Time / date
    if relation_pred in {"invented-when", "event-year", "has-lifespan"} and t2 != "DATE":
        return "no_relation"

    # Product / org
    if relation_pred == "first-product" and t1 != "ORG":
        return "no_relation"
    if relation_pred == "has-edu" and t2 != "ORG":
        return "no_relation"
    if relation_pred == "is-member-of" and not (t1 == "PERSON" and t2 == "ORG"):
        return "no_relation"

    # location-related
    if relation_pred in {"is-where", "has-tourist-attraction"} and t2 not in {"GPE", "LOC", "FAC", "OTHER"}:
        return "no_relation"
    if relation_pred == "has-highest-mountain" and t2 != "LOC":
        return "no_relation"

    # numeric/other attributes - keep flexible (OTHER acceptable)
    if relation_pred in {"has-length", "has-height", "has-weight"}:
        # allow OTHER (measure) or numeric parsing - keep relation
        pass

    # occupation/genre/type - avoid person wrongly assigned
    if relation_pred in {"has-genre", "has-type"} and t2 == "PERSON":
        return "no_relation"
    if relation_pred == "has-occupation" and t2 not in {"ORG", "OTHER", "PERSON"}:
        return "no_relation"

    # post code / eats
    if relation_pred == "post-code" and t2 != "OTHER":
        return "no_relation"
    if relation_pred == "eats" and t2 == "PERSON":
        return "no_relation"

    # default: keep predicted relation
    return relation_pred

# ---------------------------
# Inference: entity detection, pair generation, prediction & postprocess
# ---------------------------
def extract_entity_pairs_from_text(text: str):
    """
    For each sentence:
      - get spaCy entities (if <2, fallback to capitalized tokens),
      - return all ordered permutations of entities (e1, e2) as candidate pairs.
    """
    doc = nlp(text)
    pairs = []
    for sent in doc.sents:
        sent_text = sent.text.strip()
        if not sent_text:
            continue
        ents = [ent.text for ent in sent.ents]
        # fallback heuristics
        if len(ents) < 2:
            caps = [tok.text for tok in sent if tok.text[0].isupper()]
            # preserve order and remove duplicates
            ents = list(dict.fromkeys(ents + caps))
        for e1, e2 in itertools.permutations(ents, 2):
            if e1.strip() and e2.strip() and e1 != e2:
                pairs.append((sent_text, e1, e2))
    return pairs

def predict_from_text(text: str, model, vectorizer, do_postprocess=True, min_confidence=0.0):
    """
    Predict relations for all entity pairs in `text`.
    Returns DataFrame with columns: sentence, e1, e2, sdp, predicted, filtered, confidence
    """
    pairs = extract_entity_pairs_from_text(text)
    results = []
    for sent_text, e1, e2 in pairs:
        clean = clean_text(sent_text)
        doc = nlp(clean)
        sdp = shortest_dependency_path(doc, e1, e2)
        features = f"{clean} {e1} {e2} {sdp}"
        X_vec = vectorizer.transform([features])

        # handle dimension mismatch if any (pad/truncate)
        expected = getattr(model, "n_features_in_", None)
        if expected is not None and X_vec.shape[1] != expected:
            if X_vec.shape[1] < expected:
                padding = csr_matrix((1, expected - X_vec.shape[1]))
                X_vec = hstack([X_vec, padding])
            else:
                X_vec = X_vec[:, :expected]

        pred = model.predict(X_vec)[0]

        # approximate confidence from decision_function (sigmoid)
        confidence = 0.0
        try:
            if hasattr(model, "decision_function"):
                df_val = model.decision_function(X_vec)
                # Multi-class: df_val is array -> take max
                if isinstance(df_val, np.ndarray):
                    if df_val.ndim == 1:
                        score_val = float(df_val)
                    else:
                        score_val = float(np.max(df_val))
                else:
                    score_val = float(df_val)
                confidence = 1.0 / (1.0 + np.exp(-score_val))
            elif hasattr(model, "predict_proba"):
                proba = model.predict_proba(X_vec)[0]
                confidence = float(np.max(proba))
        except Exception:
            confidence = 0.0

        filtered = postprocess_relation(e1, e2, pred) if do_postprocess else pred

        if confidence >= min_confidence:
            results.append({
                "sentence": sent_text,
                "e1": e1,
                "e2": e2,
                "sdp": sdp,
                "predicted": pred,
                "filtered": filtered,
                "confidence": float(confidence)
            })
    return pd.DataFrame(results)

# ---------------------------
# Neo4j helpers
# ---------------------------
def init_neo4j_connection(
    uri: Optional[str] = None,
    user: Optional[str] = None,
    password: Optional[str] = None,
) -> Optional[Graph]:
    """Initialise une connexion Neo4j en utilisant les variables d'environnement si nécessaire."""
    uri = uri or os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = user or os.getenv("NEO4J_USER", "neo4j")
    password = password or os.getenv("NEO4J_PASSWORD", "relation_extraction_password")

    try:
        graph = Graph(uri, auth=(user, password))
        graph.run("RETURN 1")
        print(f"✅ Connexion Neo4j réussie ({uri})")
        return graph
    except Exception as exc:
        print(f"⚠️ Échec de la connexion Neo4j ({uri}): {exc}")
        return None


def add_relation_to_graph(graph: Graph, entity1: str, entity2: str, relation: str, text: str = "") -> bool:
    """Ajoute (ou fusionne) une relation dans Neo4j."""
    if graph is None:
        return False

    try:
        node1 = Node("Entity", name=entity1)
        node2 = Node("Entity", name=entity2)
        graph.merge(node1, "Entity", "name")
        graph.merge(node2, "Entity", "name")
        rel = Relationship(node1, relation.upper(), node2, source_text=text)
        graph.merge(rel)
        return True
    except Exception as exc:
        print(f"⚠️ Erreur lors de l'ajout dans Neo4j: {exc}")
        return False


def get_all_relations_from_graph(graph: Graph) -> List[Dict[str, str]]:
    """Retourne toutes les relations stockées dans Neo4j."""
    if graph is None:
        return []

    query = """
    MATCH (e1:Entity)-[r]->(e2:Entity)
    RETURN e1.name as entity1, type(r) as relation, e2.name as entity2, r.source_text as text
    ORDER BY entity1, relation, entity2
    """
    try:
        return graph.run(query).data()
    except Exception as exc:
        print(f"⚠️ Erreur lors de la lecture Neo4j: {exc}")
        return []


def clear_neo4j_database(graph: Graph) -> bool:
    """Supprime tous les nœuds et relations."""
    if graph is None:
        return False
    try:
        graph.run("MATCH (n) DETACH DELETE n")
        return True
    except Exception as exc:
        print(f"⚠️ Erreur lors du vidage Neo4j: {exc}")
        return False

def insert_relations_to_neo4j(df_relations: pd.DataFrame, graph_obj: Graph, limit: int = NEO4J_INSERT_LIMIT):
    """Insert predicted relations (use 'filtered' column) into Neo4j."""
    if graph_obj is None:
        print("Graph object is None — skipping Neo4j insertion.")
        return
    if "filtered" not in df_relations.columns:
        print("DataFrame missing 'filtered' column. Use predict_from_text(...).")
        return

    df_valid = df_relations[df_relations["filtered"] != "no_relation"].drop_duplicates(subset=["e1", "filtered", "e2"]).head(limit)
    tx = graph_obj.begin()
    for _, row in df_valid.iterrows():
        ent1 = Node("Entity", name=str(row["e1"]))
        ent2 = Node("Entity", name=str(row["e2"]))
        tx.merge(ent1, "Entity", "name")
        tx.merge(ent2, "Entity", "name")
        rel = Relationship(ent1, str(row["filtered"]), ent2)
        tx.merge(rel, str(row["filtered"]), "name")
    tx.commit()
    print(f"✅ Inserted {len(df_valid)} relations into Neo4j.")

# ---------------------------
# Convenience: load model & vectorizer
# ---------------------------
def load_model_and_vectorizer(model_path="svm_relation_model.pkl", vect_path="vectorizer_tfidf.pkl"):
    if not os.path.exists(model_path) or not os.path.exists(vect_path):
        raise FileNotFoundError("Model or vectorizer file not found.")
    model = joblib.load(model_path)
    vect = joblib.load(vect_path)
    return model, vect


def _resolve_model_paths(
    model_path: Optional[str] = None,
    vectorizer_path: Optional[str] = None,
) -> Tuple[str, str]:
    """Trouve les chemins valides pour le modèle et le vectorizer."""
    base_dir = os.path.dirname(os.path.abspath(__file__))

    model_candidates = [
        model_path,
        os.path.join(base_dir, "models", "relation_model.pkl"),
        os.path.join(base_dir, "models", "svm_relation_model.pkl"),
    ]
    vectorizer_candidates = [
        vectorizer_path,
        os.path.join(base_dir, "models", "vectorizer.pkl"),
        os.path.join(base_dir, "models", "vectorizer_tfidf.pkl"),
    ]

    def pick(candidates: List[Optional[str]]) -> Optional[str]:
        for candidate in candidates:
            if candidate and os.path.exists(candidate):
                return candidate
        return None

    resolved_model = pick(model_candidates)
    resolved_vectorizer = pick(vectorizer_candidates)

    if not resolved_model or not resolved_vectorizer:
        raise FileNotFoundError(
            "Impossible de trouver les fichiers model/vectorizer dans le dossier 'models/'."
        )

    return resolved_model, resolved_vectorizer


def _format_relation_row(row: pd.Series) -> Dict[str, str]:
    return {
        "entity1": row["e1"],
        "entity2": row["e2"],
        "relation": row["filtered"],
        "sdp": row["sdp"].split() if isinstance(row["sdp"], str) else row["sdp"],
        "confidence": float(row.get("confidence", 0.0)),
        "text": row["sentence"],
    }


def process_text_for_all_relations(
    text: str,
    model_path: Optional[str] = None,
    vectorizer_path: Optional[str] = None,
    min_confidence: float = 0.3,
) -> Dict[str, object]:
    """Traite un texte et retourne toutes les relations détectées."""
    if not text or not text.strip():
        return {"success": False, "error": "Veuillez fournir un texte à analyser."}

    if nlp is None:
        return {
            "success": False,
            "error": "Le modèle SpaCy n'est pas chargé. Exécutez 'python -m spacy download en_core_web_sm'.",
        }

    annotated_e1, annotated_e2, cleaned_text = extract_annotated_entities(text)
    working_text = cleaned_text if (annotated_e1 or annotated_e2) else text

    try:
        resolved_model, resolved_vectorizer = _resolve_model_paths(model_path, vectorizer_path)
        model, vectorizer = load_model_and_vectorizer(resolved_model, resolved_vectorizer)
    except FileNotFoundError as exc:
        return {"success": False, "error": str(exc)}
    except Exception as exc:
        return {"success": False, "error": f"Erreur lors du chargement des modèles: {exc}"}

    try:
        predictions = predict_from_text(
            working_text,
            model=model,
            vectorizer=vectorizer,
            do_postprocess=True,
            min_confidence=0.0,
        )
    except Exception as exc:
        return {"success": False, "error": f"Erreur pendant la prédiction: {exc}"}

    if predictions.empty:
        return {"success": False, "error": "Aucune relation n'a pu être détectée."}

    relations: List[Dict[str, object]] = []
    seen_pairs = set()
    for _, row in predictions.iterrows():
        if row["filtered"] == "no_relation":
            continue
        if float(row.get("confidence", 0.0)) < min_confidence:
            continue
        if annotated_e1 and annotated_e2:
            cond = {
                row["e1"].strip().lower(),
                row["e2"].strip().lower(),
            } == {annotated_e1.lower(), annotated_e2.lower()}
            if not cond:
                continue
        key = (
            row["e1"].strip().lower(),
            row["filtered"].strip().lower(),
            row["e2"].strip().lower(),
            row.get("sdp", ""),
        )
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        relations.append(_format_relation_row(row))

    if not relations:
        return {"success": False, "error": "Aucune relation pertinente trouvée."}

    return {
        "success": True,
        "relations": relations,
        "text": working_text,
    }


def process_text_for_relation_extraction(
    text: str,
    model_path: Optional[str] = None,
    vectorizer_path: Optional[str] = None,
) -> Dict[str, object]:
    """Retourne uniquement la première relation extraite (pour compatibilité)."""
    result = process_text_for_all_relations(
        text,
        model_path=model_path,
        vectorizer_path=vectorizer_path,
    )

    if result.get("success") and result.get("relations"):
        first_rel = result["relations"][0]
        return {
            "success": True,
            "entity1": first_rel["entity1"],
            "entity2": first_rel["entity2"],
            "sdp": first_rel.get("sdp", []),
            "relation": first_rel["relation"],
            "confidence": first_rel.get("confidence", 0.0),
            "text": result.get("text", text),
        }

    return result
# End of utils.py
