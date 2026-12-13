import os
from flask import Flask, render_template, jsonify, redirect
from config import Config
from database.db import DatabaseManager
from graph.graph_builder import GraphBuilder
from routes.components import components_bp
from routes.dependencies import dependencies_bp
from routes.graph import graph_bp
from routes.model import model_bp, inspect_model
from routes.analysis import analysis_bp
from routes.datasets import datasets_bp
from routes.pipelines import pipelines_bp

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config["MAX_CONTENT_LENGTH"] = Config.MAX_CONTENT_LENGTH

    # Ensure models and database directories exist
    os.makedirs(Config.MODEL_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(Config.SQLITE_DB_PATH), exist_ok=True)

    # Initialize Database Schema
    try:
        DatabaseManager.init_db()
    except Exception as db_init_err:
        print(f"[WARNING] Database initialization error: {db_init_err}")

    # Register Blueprints
    app.register_blueprint(components_bp)
    app.register_blueprint(dependencies_bp)
    app.register_blueprint(graph_bp)
    app.register_blueprint(model_bp)
    app.register_blueprint(analysis_bp)
    app.register_blueprint(datasets_bp)
    app.register_blueprint(pipelines_bp)

    # -------------------------------------------------------------------------
    # Core User Navigation Routes
    # 1. Dashboard  2. Datasets  3. Pipelines  4. Impact  5. History
    # -------------------------------------------------------------------------
    @app.route("/", methods=["GET"])
    @app.route("/dashboard", methods=["GET"])
    def dashboard():
        summary = DatabaseManager.get_dashboard_summary()
        db_status = DatabaseManager.get_status()
        model_info = inspect_model()
        return render_template(
            "dashboard.html",
            summary=summary,
            db_status=db_status,
            model_info=model_info
        )

    @app.route("/history", methods=["GET"])
    def history_page():
        changes = DatabaseManager.get_recent_changes(limit=50)
        pipelines = DatabaseManager.get_all_pipelines()
        return render_template("history.html", changes=changes, pipelines=pipelines)

    @app.route("/compare", methods=["GET"])
    def compare_page():
        return redirect("/pipelines?mode=compare")

    # -------------------------------------------------------------------------
    # API: Load Sample IBM Telco Pipeline
    # -------------------------------------------------------------------------
    @app.route("/api/sample-pipeline", methods=["POST"])
    def load_sample_pipeline_endpoint():
        try:
            result = DatabaseManager.load_sample_pipeline()
            return jsonify(result), 200
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 500

    # -------------------------------------------------------------------------
    # API: System / Database Diagnostics
    # -------------------------------------------------------------------------
    @app.route("/api/system/status", methods=["GET"])
    def system_status():
        db_status = DatabaseManager.get_status()
        model_info = inspect_model()
        return jsonify({
            "database": db_status,
            "model": {
                "status": model_info["status"],
                "filename": model_info["filename"],
                "path": model_info["path"]
            }
        }), 200

    return app

app = create_app()

if __name__ == "__main__":
    print("=" * 70)
    print(" AI Data Lineage & Dependency Tracker (Discrete Mathematics Project)")
    print(" Server starting on http://127.0.0.1:5000")
    print("=" * 70)
    app.run(host="127.0.0.1", port=5000, debug=True)
