"""
Pipeline Management & Version History Routes.
Provides page rendering and REST API endpoints for:
- Independent pipelines per dataset
- Interactive pipeline creation (Scratch vs. Generated Basic Pipeline)
- Immutable version snapshot tracking (v1, v2...)
- Before & After pipeline version comparison
"""

import json
from flask import Blueprint, render_template, request, jsonify
from database.db import DatabaseManager
from graph.graph_builder import GraphBuilder
from config import Config

pipelines_bp = Blueprint("pipelines", __name__)


# =============================================================================
# HTML Page Views
# =============================================================================

@pipelines_bp.route("/pipelines", methods=["GET"])
def pipelines_page():
    """Renders the dedicated Pipelines Hub with List, Editor, and Version Compare tabs."""
    pipelines = DatabaseManager.get_all_pipelines()
    datasets = DatabaseManager.get_all_datasets()
    initial_pipe_id = request.args.get("id")
    initial_mode = request.args.get("mode", "list")
    
    return render_template(
        "pipelines.html",
        pipelines=pipelines,
        datasets=datasets,
        component_types=Config.COMPONENT_TYPES,
        initial_pipe_id=initial_pipe_id,
        initial_mode=initial_mode
    )


# =============================================================================
# REST API Endpoints
# =============================================================================

@pipelines_bp.route("/api/pipelines", methods=["GET"])
def get_pipelines_api():
    """Returns all registered pipelines with optional dataset filtering."""
    dataset_id = request.args.get("dataset_id")
    try:
        did = int(dataset_id) if dataset_id else None
        pipelines = DatabaseManager.get_all_pipelines(dataset_id=did)
        return jsonify({"status": "success", "count": len(pipelines), "pipelines": pipelines}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@pipelines_bp.route("/api/pipelines", methods=["POST"])
def create_pipeline_api():
    """
    Creates a new independent pipeline for a dataset.
    Can start from scratch or with a generated basic pipeline template.
    Saves the initial version v1 snapshot immediately.
    """
    data = request.get_json() or {}
    dataset_id = data.get("dataset_id")
    pipeline_name = data.get("pipeline_name", "").strip()
    description = data.get("description", "").strip()
    components = data.get("components") or []
    dependencies = data.get("dependencies") or []
    notes = data.get("notes", "Initial pipeline creation (v1)")

    if not dataset_id:
        return jsonify({"status": "error", "message": "dataset_id is required."}), 400
    if not pipeline_name:
        return jsonify({"status": "error", "message": "pipeline_name is required."}), 400

    try:
        pipeline_id = DatabaseManager.create_pipeline(
            dataset_id=dataset_id,
            pipeline_name=pipeline_name,
            description=description
        )

        version_result = None
        if components:
            version_result = DatabaseManager.save_pipeline_version(
                pipeline_id=pipeline_id,
                components=components,
                dependencies=dependencies,
                notes=notes,
                created_by="User"
            )

        return jsonify({
            "status": "success",
            "message": f"Pipeline '{pipeline_name}' created successfully.",
            "pipeline_id": pipeline_id,
            "version": version_result
        }), 201

    except ValueError as ve:
        return jsonify({"status": "error", "message": str(ve)}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@pipelines_bp.route("/api/pipelines/<int:pipeline_id>", methods=["GET"])
def get_single_pipeline_api(pipeline_id):
    """Returns pipeline details, active components, dependencies, versions, and graph elements."""
    try:
        pipe = DatabaseManager.get_pipeline_by_id(pipeline_id)
        if not pipe:
            return jsonify({"status": "error", "message": f"Pipeline #{pipeline_id} not found."}), 404

        comps = DatabaseManager.get_all_components(pipeline_id=pipeline_id)
        deps = DatabaseManager.get_all_dependencies(pipeline_id=pipeline_id)
        versions = DatabaseManager.get_pipeline_versions(pipeline_id)
        graph_data = GraphBuilder.get_graph_data(pipeline_id=pipeline_id)

        return jsonify({
            "status": "success",
            "pipeline": pipe,
            "components": comps,
            "dependencies": deps,
            "versions": versions,
            "graph": graph_data
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@pipelines_bp.route("/api/pipelines/<int:pipeline_id>", methods=["PUT"])
def update_pipeline_api(pipeline_id):
    """
    Updates a pipeline.
    If components or dependencies are provided, creates a new version snapshot (e.g. v2, v3)
    preserving previous snapshots and recording the diff.
    """
    data = request.get_json() or {}
    name = data.get("pipeline_name")
    description = data.get("description")
    status = data.get("status")
    components = data.get("components")
    dependencies = data.get("dependencies")
    notes = data.get("notes", "Pipeline configuration update")

    try:
        if name or description or status:
            DatabaseManager.update_pipeline_metadata(pipeline_id, name, description, status)

        version_res = None
        if components is not None:
            version_res = DatabaseManager.save_pipeline_version(
                pipeline_id=pipeline_id,
                components=components,
                dependencies=dependencies or [],
                notes=notes,
                created_by="User"
            )

        return jsonify({
            "status": "success",
            "message": f"Pipeline #{pipeline_id} updated successfully.",
            "version_result": version_res
        }), 200
    except ValueError as ve:
        return jsonify({"status": "error", "message": str(ve)}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@pipelines_bp.route("/api/pipelines/<int:pipeline_id>", methods=["DELETE"])
def delete_pipeline_api(pipeline_id):
    """Deletes a pipeline and its associated versions and components."""
    try:
        deleted = DatabaseManager.delete_pipeline(pipeline_id)
        if not deleted:
            return jsonify({"status": "error", "message": f"Pipeline #{pipeline_id} not found."}), 404
        return jsonify({"status": "success", "message": f"Pipeline #{pipeline_id} deleted successfully."}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@pipelines_bp.route("/api/pipelines/<int:pipeline_id>/versions", methods=["GET"])
def get_pipeline_versions_api(pipeline_id):
    """Returns version history list for a pipeline."""
    try:
        versions = DatabaseManager.get_pipeline_versions(pipeline_id)
        return jsonify({"status": "success", "count": len(versions), "versions": versions}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@pipelines_bp.route("/api/pipelines/<int:pipeline_id>/versions/<int:version_number>", methods=["GET"])
def get_pipeline_version_snapshot_api(pipeline_id, version_number):
    """Returns a specific snapshot version of a pipeline."""
    try:
        ver = DatabaseManager.get_pipeline_version(pipeline_id, version_number)
        if not ver:
            return jsonify({"status": "error", "message": f"Version {version_number} not found."}), 404
        return jsonify({"status": "success", "version": ver}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@pipelines_bp.route("/api/pipelines/<int:pipeline_id>/compare", methods=["POST"])
@pipelines_bp.route("/api/pipelines/compare", methods=["POST"])
def compare_pipeline_versions_api(pipeline_id=None):
    """
    Compares two saved versions of a pipeline side by side.
    Categorizes components and dependencies into:
    - Added (Green)
    - Removed (Red)
    - Modified (Yellow)
    - Unchanged (Grey)
    """
    data = request.get_json() or {}
    pid = pipeline_id or data.get("pipeline_id")
    version_a = data.get("version_a")
    version_b = data.get("version_b")

    if not pid:
        return jsonify({"status": "error", "message": "pipeline_id is required."}), 400
    if version_a is None or version_b is None:
        return jsonify({"status": "error", "message": "Both version_a and version_b are required."}), 400

    try:
        comp_res = DatabaseManager.compare_pipeline_versions(
            pipeline_id=int(pid),
            version_a_num=int(version_a),
            version_b_num=int(version_b)
        )
        return jsonify({"status": "success", "comparison": comp_res}), 200
    except ValueError as ve:
        return jsonify({"status": "error", "message": str(ve)}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@pipelines_bp.route("/api/pipelines/template", methods=["GET"])
def get_pipeline_template_api():
    """
    Generates standard starting template:
    Dataset -> Data Cleaning -> Feature Engineering -> Processed Dataset -> ML Model -> API -> Application
    Optionally customized with dataset_name if provided.
    """
    ds_name = request.args.get("dataset_name", "").strip() or "Raw Dataset"
    ds_id = request.args.get("dataset_id")
    
    if ds_id:
        try:
            ds = DatabaseManager.get_dataset_by_id(int(ds_id))
            if ds:
                ds_name = ds["dataset_name"]
        except Exception:
            pass

    template_components = [
        {"temp_id": 1, "component_name": ds_name, "component_type": "Dataset", "description": f"Root tabular data records for {ds_name}", "owner": "Data Ops", "status": "Active"},
        {"temp_id": 2, "component_name": "Data Cleaning", "component_type": "Data Cleaning", "description": "Handles null imputation, whitespace trimming, and type normalization", "owner": "Data Engineer", "status": "Active"},
        {"temp_id": 3, "component_name": "Feature Engineering", "component_type": "Feature Engineering", "description": "One-hot encodings, numerical scalers, and predictive feature interactions", "owner": "ML Ops Team", "status": "Active"},
        {"temp_id": 4, "component_name": "Processed Dataset", "component_type": "Processed Dataset", "description": "Standardized partition matrix partitioned into 80/20 train/test splits", "owner": "ML Ops Team", "status": "Active"},
        {"temp_id": 5, "component_name": "ML Model", "component_type": "ML Model", "description": "Trained Machine Learning classification or regression estimator", "owner": "Data Science Team", "status": "Active"},
        {"temp_id": 6, "component_name": "Prediction API", "component_type": "API", "description": "REST API inference endpoint exposing /predict route", "owner": "Backend Team", "status": "Active"},
        {"temp_id": 7, "component_name": "Application", "component_type": "Application", "description": "Client enterprise dashboard and operational monitoring interface", "owner": "Product Team", "status": "Active"}
    ]

    template_dependencies = [
        {"source_name": ds_name, "destination_name": "Data Cleaning", "source_temp_id": 1, "dest_temp_id": 2, "description": "Data Cleaning consumes raw dataset records"},
        {"source_name": "Data Cleaning", "destination_name": "Feature Engineering", "source_temp_id": 2, "dest_temp_id": 3, "description": "Feature Engineering transforms cleaned data"},
        {"source_name": "Feature Engineering", "destination_name": "Processed Dataset", "source_temp_id": 3, "dest_temp_id": 4, "description": "Processed matrix materialized from features"},
        {"source_name": "Processed Dataset", "destination_name": "ML Model", "source_temp_id": 4, "dest_temp_id": 5, "description": "ML Model trained on processed tensors"},
        {"source_name": "ML Model", "destination_name": "Prediction API", "source_temp_id": 5, "dest_temp_id": 6, "description": "Prediction API serves inferences from trained model"},
        {"source_name": "Prediction API", "destination_name": "Application", "source_temp_id": 6, "dest_temp_id": 7, "description": "Application displays predictions from API"}
    ]

    return jsonify({
        "status": "success",
        "template_name": "Standard 7-Stage ML Pipeline",
        "components": template_components,
        "dependencies": template_dependencies
    }), 200
