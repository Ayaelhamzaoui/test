"""
Application Flask pour l'extraction de relations entre entités
avec visualisation de graphe Neo4j.
"""

import os
import tempfile
from typing import Dict, Any, List, Optional

from flask import (
    Flask,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for
)
from markupsafe import Markup
from pyvis.network import Network

from utils import (
    add_relation_to_graph,
    get_all_relations_from_graph,
    init_neo4j_connection,
    process_text_for_relation_extraction,
    process_text_for_all_relations,
    clear_neo4j_database,
)


def create_app() -> Flask:
    """Factory pour créer l'application Flask."""
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key")
    return app


app = create_app()


def get_default_neo4j_credentials() -> Dict[str, str]:
    """Retourne les identifiants Neo4j par défaut (variables d'env ou défauts)."""
    return {
        "uri": os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        "user": os.getenv("NEO4J_USER", "neo4j"),
        "password": os.getenv("NEO4J_PASSWORD", "password"),
    }


def store_neo4j_credentials(uri: str, user: str, password: str) -> None:
    """Stocke les identifiants Neo4j en session."""
    session["neo4j_credentials"] = {"uri": uri, "user": user, "password": password}


def clear_neo4j_credentials() -> None:
    """Supprime les identifiants Neo4j de la session."""
    session.pop("neo4j_credentials", None)
    g._neo4j_graph = None  # type: ignore[attr-defined]


def get_neo4j_graph() -> Optional[Any]:
    """Retourne une connexion Neo4j fonctionnelle si les identifiants sont disponibles."""
    credentials = session.get("neo4j_credentials")
    if not credentials:
        return None

    graph = getattr(g, "_neo4j_graph", None)
    if graph is None:
        graph = init_neo4j_connection(
            credentials["uri"], credentials["user"], credentials["password"]
        )
        g._neo4j_graph = graph  # type: ignore[attr-defined]
    return graph


def build_pyvis_network(relations: List[Dict[str, Any]], height: str = "600px") -> Optional[str]:
    """Construit une visualisation PyVis et retourne le HTML embarqué."""
    if not relations:
        return None

    try:
        net = Network(
            height=height,
            width="100%",
            bgcolor="#1a1a2e",
            font_color="white",
            directed=True,
        )

        entities = set()
        edges_count = 0
        for rel in relations:
            entity1 = rel.get("entity1")
            entity2 = rel.get("entity2")
            relation = rel.get("relation", "UNKNOWN")

            if entity1:
                entities.add(entity1)
                net.add_node(entity1, label=entity1, color="#e74c3c", shape="box", font={"size": 16})
            if entity2:
                entities.add(entity2)
                net.add_node(entity2, label=entity2, color="#3498db", shape="box", font={"size": 16})

            if entity1 and entity2:
                # Utiliser une couleur différente pour UNKNOWN
                edge_color = "#e67e22" if relation == "UNKNOWN" else "#2ecc71"
                net.add_edge(entity1, entity2, label=relation, color=edge_color, arrows="to", width=3, font={"size": 14})
                edges_count += 1
        
        print(f"Graphe PyVis: {len(entities)} nœuds, {edges_count} arêtes")
        
        # Vérifier qu'on a au moins un nœud et une arête
        if len(entities) == 0 or edges_count == 0:
            print(f"⚠️  Graphe vide: {len(entities)} nœuds, {edges_count} arêtes")
            return None

        net.set_options(
            """
                    {
                      "physics": {
                        "enabled": true,
                        "barnesHut": {
                          "gravitationalConstant": -2000,
                          "centralGravity": 0.1,
                          "springLength": 200,
                          "springConstant": 0.04
                        }
              },
              "interaction": {
                "hover": true,
                "tooltipDelay": 200
              }
            }
            """
        )

        # Sauvegarder dans un fichier temporaire et lire le contenu
        fd, html_path = tempfile.mkstemp(suffix=".html")
        os.close(fd)
        try:
            net.save_graph(html_path)
            with open(html_path, "r", encoding="utf-8") as html_file:
                html_content = html_file.read()
        finally:
            try:
                os.remove(html_path)
            except OSError:
                pass
        
        # PyVis génère un HTML complet, on peut l'utiliser tel quel dans srcdoc
        # Mais on peut aussi extraire et nettoyer si nécessaire
        return html_content
            
    except Exception as e:
        print(f"Erreur lors de la construction du graphe PyVis: {e}")
        import traceback
        traceback.print_exc()
        return None


def build_single_relation_graph(entity1: str, entity2: str, relation: str, height: str = "400px") -> Optional[str]:
    """Construit un graphe PyVis pour une seule relation."""
    relation_dict = [{"entity1": entity1, "entity2": entity2, "relation": relation}]
    return build_pyvis_network(relation_dict, height=height)


def get_options_state() -> Dict[str, bool]:
    """Retourne l'état des options d'affichage depuis la session."""
    defaults = {"show_sdp": True, "show_confidence": True, "auto_add_to_graph": True}
    stored = session.get("options", {})
    defaults.update({k: bool(v) for k, v in stored.items()})
    return defaults


def update_options_state(form: Dict[str, str]) -> Dict[str, bool]:
    """Met à jour les options en session en fonction du formulaire soumis."""
    options = {
        "show_sdp": form.get("show_sdp") == "on",
        "show_confidence": form.get("show_confidence") == "on",
        "auto_add_to_graph": form.get("auto_add_to_graph") == "on",
    }
    session["options"] = options
    return options


@app.before_request
def reset_graph_cache() -> None:
    """Réinitialise le cache Neo4j dans g avant chaque requête."""
    if hasattr(g, "_neo4j_graph"):
        return
    g._neo4j_graph = None  # type: ignore[attr-defined]


@app.route("/", methods=["GET", "POST"])
def index():
    default_creds = get_default_neo4j_credentials()
    last_result = session.get("last_result")
    options = get_options_state()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "connect":
            uri = request.form.get("neo4j_uri", default_creds["uri"])
            user = request.form.get("neo4j_user", default_creds["user"])
            password = request.form.get("neo4j_password", default_creds["password"])

            graph = init_neo4j_connection(uri, user, password)
            if graph:
                store_neo4j_credentials(uri, user, password)
                g._neo4j_graph = graph  # type: ignore[attr-defined]
                flash("Connexion à Neo4j réussie ✅", "success")
            else:
                clear_neo4j_credentials()
                flash("Échec de la connexion à Neo4j ❌", "danger")

            return redirect(url_for("index"))

        if action == "disconnect":
            clear_neo4j_credentials()
            flash("Déconnexion de Neo4j effectuée.", "info")
            return redirect(url_for("index"))

        if action == "clear":
            graph = get_neo4j_graph()
            if graph:
                if clear_neo4j_database(graph):
                    # Vider aussi le graphe HTML de la session
                    session.pop("graph_html", None)
                    flash("Base de données Neo4j vidée avec succès ✅", "success")
                else:
                    flash("Erreur lors du vidage de la base de données ❌", "danger")
            else:
                flash("Aucune connexion Neo4j active. Impossible de vider la base.", "warning")
            return redirect(url_for("index"))

        if action == "extract":
            text_input = request.form.get("text_input", "").strip()
            options = update_options_state(request.form)

            if not text_input:
                flash("Veuillez saisir un texte à analyser.", "warning")
                return redirect(url_for("index"))

            # Conserver le texte dans la session
            session["last_text_input"] = text_input

            # Utiliser la nouvelle fonction pour extraire toutes les relations
            result = process_text_for_all_relations(text_input)
            if result.get("success"):
                session["last_result"] = result
                relations_count = len(result.get("relations", []))
                flash(f"{relations_count} relation(s) extraite(s) avec succès ✅", "success")

                if options["auto_add_to_graph"]:
                    graph = get_neo4j_graph()
                    if graph:
                        added_count = 0
                        for rel in result.get("relations", []):
                            added = add_relation_to_graph(
                                graph,
                                rel["entity1"],
                                rel["entity2"],
                                rel["relation"],
                                rel["text"],
                            )
                            if added:
                                added_count += 1
                        
                        if added_count > 0:
                            flash(
                                f"{added_count} relation(s) ajoutée(s) au graphe Neo4j ✅",
                                "success",
                            )
                        else:
                            flash(
                                "Erreur lors de l'ajout des relations au graphe Neo4j.",
                                "danger",
                            )
                    else:
                        flash(
                            "Aucune connexion Neo4j active. Impossible d'ajouter les relations.",
                            "warning",
                        )
            else:
                flash(result.get("error", "Erreur inconnue lors du traitement."), "danger")
                session.pop("last_result", None)

            return redirect(url_for("index"))

    credentials = session.get("neo4j_credentials", default_creds)
    neo4j_connected = get_neo4j_graph() is not None
    
    # Récupérer le texte de la session
    last_text_input = session.get("last_text_input", "")
    
    # Générer le graphe pour toutes les relations extraites si disponible
    relation_graph_html = None
    if last_result:
        # Vérifier si c'est un dict ou un objet avec attributs
        if isinstance(last_result, dict):
            success = last_result.get("success", False)
            relations_list = last_result.get("relations", [])
        else:
            success = getattr(last_result, "success", False)
            relations_list = getattr(last_result, "relations", [])
        
        # Générer le graphe avec toutes les relations
        if success and relations_list:
            try:
                # Convertir la liste de relations au format attendu par build_pyvis_network
                relations_for_graph = []
                for rel in relations_list:
                    if isinstance(rel, dict):
                        relations_for_graph.append({
                            "entity1": rel.get("entity1", ""),
                            "entity2": rel.get("entity2", ""),
                            "relation": rel.get("relation", "UNKNOWN")
                        })
                    else:
                        relations_for_graph.append({
                            "entity1": getattr(rel, "entity1", ""),
                            "entity2": getattr(rel, "entity2", ""),
                            "relation": getattr(rel, "relation", "UNKNOWN")
                        })
                
                print(f"Génération du graphe avec {len(relations_for_graph)} relation(s)")
                relation_graph_html = build_pyvis_network(relations_for_graph, height="500px")
                if relation_graph_html:
                    print("Graphe généré avec succès")
                    # Stocker le HTML dans la session pour la route /graph_html
                    session["graph_html"] = relation_graph_html
                else:
                    print("Avertissement: build_pyvis_network a retourné None")
                    session.pop("graph_html", None)
            except Exception as e:
                print(f"Erreur lors de la génération du graphe: {e}")
                import traceback
                traceback.print_exc()
                relation_graph_html = None
        else:
            print(f"Conditions non remplies pour générer le graphe: success={success}, relations_count={len(relations_list) if relations_list else 0}")

    # Utiliser une URL au lieu du HTML direct pour éviter les problèmes d'encodage
    graph_url = url_for("graph_html") if relation_graph_html else None
    
    return render_template(
        "index.html",
        credentials=credentials,
        neo4j_connected=neo4j_connected,
        options=options,
        last_result=last_result,
        last_text_input=last_text_input,
        graph_url=graph_url,
    )


@app.route("/graph", methods=["GET", "POST"])
def graph_view():
    graph = get_neo4j_graph()
    relations: List[Dict[str, Any]] = []
    graph_html: Optional[str] = None

    if graph:
        relations = get_all_relations_from_graph(graph)
        if relations:
            graph_html = build_pyvis_network(relations)
            if graph_html:
                session["graph_html"] = graph_html
                graph_url = url_for("graph_html")
            else:
                graph_url = None
        else:
            flash("Aucune relation trouvée dans Neo4j pour le moment.", "info")
            graph_url = None
    else:
        flash(
            "Veuillez vous connecter à Neo4j depuis la page d'accueil avant de consulter le graphe.",
            "warning",
        )
        graph_url = None

    return render_template(
        "graph.html",
        relations=relations,
        graph_url=graph_url,
    )


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/graph_html")
def graph_html():
    """Route pour servir le HTML du graphe depuis la session."""
    graph_html = session.get("graph_html")
    if graph_html:
        return graph_html, 200, {"Content-Type": "text/html; charset=utf-8"}
    return "<html><body><p>Aucun graphe disponible.</p></body></html>", 404


@app.route("/healthz")
def healthcheck():
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=True)

