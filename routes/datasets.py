"""
Dataset Management Routes
Provides page rendering and REST API endpoints for Dataset CRUD,
CSV file upload, preview, and schema profiling.
"""

import os
import json
import csv
import io
from flask import Blueprint, render_template, request, jsonify, current_app, redirect
from werkzeug.utils import secure_filename
from database.db import DatabaseManager
from config import Config
from graph.graph_builder import GraphBuilder
from advisor.change_advisor import build_change_advice

datasets_bp = Blueprint("datasets", __name__)


def _allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS


def _profile_csv(file_path):
    """Parse a CSV file and return row_count, column_count, column names, and preview rows."""
    try:
        rows_preview = []
        with open(file_path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            columns = reader.fieldnames or []
            for i, row in enumerate(reader):
                if i < 10:
                    rows_preview.append(dict(row))
                else:
                    break
            # Count all rows efficiently
            f.seek(0)
            row_count = sum(1 for _ in f) - 1  # subtract header
        return {
            "columns": columns,
            "row_count": max(row_count, 0),
            "column_count": len(columns),
            "preview_rows": rows_preview
        }
    except Exception as e:
        return {"columns": [], "row_count": 0, "column_count": 0, "preview_rows": [], "error": str(e)}


# =============================================================================
# HTML Page Views
# =============================================================================

@datasets_bp.route("/datasets", methods=["GET"])
def datasets_page():
    """Renders the standalone Datasets management and profiling page."""
    return render_template("datasets.html")


# =============================================================================
# REST API Endpoints
# =============================================================================

@datasets_bp.route("/api/datasets", methods=["GET"])
def get_datasets_api():
    """Returns all registered datasets with optional filters."""
    search = request.args.get("search", "").strip()
    source_filter = request.args.get("source", "").strip()
    status_filter = request.args.get("status", "").strip()
    version_filter = request.args.get("version", "").strip()
    try:
        datasets = DatabaseManager.get_all_datasets(
            search=search or None,
            source_filter=source_filter or None,
            status_filter=status_filter or None,
            version_filter=version_filter or None
        )
        # Parse columns_list JSON/string for each dataset
        for ds in datasets:
            cl = ds.get("columns_list", "") or ""
            if cl:
                ds["columns_list_parsed"] = [c.strip() for c in cl.split(",") if c.strip()]
            else:
                ds["columns_list_parsed"] = []
            # Format file_size nicely
            size_b = ds.get("file_size_bytes", 0) or 0
            if size_b >= 1024 * 1024:
                ds["file_size_display"] = f"{size_b / (1024*1024):.2f} MB"
            elif size_b >= 1024:
                ds["file_size_display"] = f"{size_b / 1024:.1f} KB"
            else:
                ds["file_size_display"] = f"{size_b} B"
        return jsonify({"status": "success", "count": len(datasets), "datasets": datasets}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@datasets_bp.route("/api/datasets/<int:dataset_id>", methods=["GET"])
def get_dataset_api(dataset_id):
    """Returns a single dataset record by ID."""
    try:
        ds = DatabaseManager.get_dataset_by_id(dataset_id)
        if not ds:
            return jsonify({"status": "error", "message": f"Dataset #{dataset_id} not found."}), 404
        cl = ds.get("columns_list", "") or ""
        ds["columns_list_parsed"] = [c.strip() for c in cl.split(",") if c.strip()]
        return jsonify({"status": "success", "dataset": ds}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@datasets_bp.route("/api/datasets/upload", methods=["POST"])
def upload_dataset_api():
    """
    Uploads a CSV file, profiles it, and registers it in the database.
    Form fields: dataset_name, description, source, version, status
    File field: file (CSV)
    """
    # Validate file presence
    if "file" not in request.files:
        return jsonify({"status": "error", "message": "No file part in request. Please attach a CSV file."}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"status": "error", "message": "No file selected."}), 400

    if not _allowed_file(file.filename):
        return jsonify({"status": "error", "message": "Only CSV files are supported."}), 400

    dataset_name = request.form.get("dataset_name", "").strip()
    if not dataset_name:
        # Default to filename without extension
        dataset_name = os.path.splitext(secure_filename(file.filename))[0].replace("_", " ").title()

    description = request.form.get("description", "").strip()
    source = request.form.get("source", "User Upload").strip()
    version = request.form.get("version", "1.0").strip()
    status = request.form.get("status", "Active").strip()
    base_dataset_id = request.form.get("base_dataset_id", "").strip()

    # Ensure uploads directory exists
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)

    safe_filename = secure_filename(file.filename)
    # Avoid overwriting — prefix with a unique timestamp
    import time
    unique_name = f"{int(time.time())}_{safe_filename}"
    save_path = os.path.join(Config.UPLOAD_FOLDER, unique_name)

    try:
        file.save(save_path)
    except Exception as e:
        return jsonify({"status": "error", "message": f"Failed to save file: {str(e)}"}), 500

    # Profile the CSV
    profile = _profile_csv(save_path)
    file_size = os.path.getsize(save_path)
    columns_list_str = ", ".join(profile["columns"])

    try:
        new_dataset_id, component_id = DatabaseManager.add_dataset(
            name=dataset_name,
            file_name=unique_name,
            file_path=save_path,
            file_size=file_size,
            row_count=profile["row_count"],
            col_count=profile["column_count"],
            columns_list=columns_list_str,
            description=description,
            source=source,
            version=version,
            status=status
        )

        comparison_result = None
        impact_result = None
        advice_result = None

        if base_dataset_id:
            try:
                base_id = int(base_dataset_id)
                base_ds = DatabaseManager.get_dataset_by_id(base_id)
                if base_ds:
                    cols_old = [c.strip() for c in (base_ds.get("columns_list") or "").split(",") if c.strip()]
                    cols_new = profile["columns"]

                    set_old = set(cols_old)
                    set_new = set(cols_new)

                    added_cols = [c for c in cols_new if c not in set_old]
                    removed_cols = [c for c in cols_old if c not in set_new]
                    common_cols = [c for c in cols_new if c in set_old]

                    row_diff = profile["row_count"] - (base_ds.get("row_count") or 0)
                    col_diff = len(cols_new) - len(cols_old)

                    comparison_result = {
                        "base_dataset": {
                            "id": base_ds["dataset_id"],
                            "name": base_ds["dataset_name"],
                            "version": base_ds.get("version", "1.0"),
                            "row_count": base_ds.get("row_count", 0),
                            "column_count": len(cols_old),
                            "columns": cols_old
                        },
                        "new_dataset": {
                            "id": new_dataset_id,
                            "name": dataset_name,
                            "version": version,
                            "row_count": profile["row_count"],
                            "column_count": len(cols_new),
                            "columns": cols_new
                        },
                        "added_columns": added_cols,
                        "removed_columns": removed_cols,
                        "common_columns": common_cols,
                        "added_columns_count": len(added_cols),
                        "removed_columns_count": len(removed_cols),
                        "row_count_diff": row_diff,
                        "column_count_diff": col_diff,
                        "has_schema_change": len(added_cols) > 0 or len(removed_cols) > 0
                    }

                    target_cid = base_ds.get("component_id")
                    if target_cid:
                        change_type = "Schema change" if (len(added_cols) > 0 or len(removed_cols) > 0) else "Data quality change"
                        change_desc = (
                            f"Uploaded upgraded version '{version}' for {base_ds.get('dataset_name')}. "
                            f"Added columns: {', '.join(added_cols) if added_cols else 'None'}; "
                            f"Removed columns: {', '.join(removed_cols) if removed_cols else 'None'}; "
                            f"Row delta: {row_diff:+d} rows."
                        )
                        impact = GraphBuilder.perform_impact_analysis(target_cid, change_type=change_type)
                        whatif = GraphBuilder.run_what_if_simulation(target_cid)
                        advice = build_change_advice(
                            impact=impact,
                            whatif=whatif,
                            change_type=change_type,
                            change_description=change_desc
                        )
                        impact_result = impact
                        advice_result = advice

                        # Auto-log component change for the pipeline review
                        pipe_info = DatabaseManager.get_pipeline_by_dataset_id(base_id)
                        pid = pipe_info["pipeline_id"] if pipe_info else None
                        DatabaseManager.log_component_change(
                            pipeline_id=pid,
                            component_id=target_cid,
                            component_name=base_ds["dataset_name"],
                            change_type=change_type,
                            change_description=change_desc,
                            impact_summary={
                                "direct_count": impact["metrics"]["direct_count"],
                                "indirect_count": impact["metrics"]["indirect_count"],
                                "total_affected_count": impact["metrics"]["total_affected_count"],
                                "severity": advice["severity"],
                                "affected_percentage": impact["metrics"]["affected_percentage"]
                            },
                            review_status="Requires Review"
                        )
            except Exception as comp_err:
                current_app.logger.warning(f"Version comparison error during upload: {comp_err}")

        return jsonify({
            "status": "success",
            "message": f"Dataset '{dataset_name}' uploaded and registered successfully.",
            "dataset_id": new_dataset_id,
            "component_id": component_id,
            "profile": {
                "row_count": profile["row_count"],
                "column_count": profile["column_count"],
                "columns": profile["columns"],
                "file_size_bytes": file_size,
                "preview_rows": profile["preview_rows"]
            },
            "comparison": comparison_result,
            "impact": impact_result,
            "advice": advice_result
        }), 201
    except Exception as e:
        # Clean up saved file if db insertion fails
        try:
            os.remove(save_path)
        except Exception:
            pass
        return jsonify({"status": "error", "message": str(e)}), 500


@datasets_bp.route("/api/datasets/<int:dataset_id>", methods=["PUT"])
def update_dataset_api(dataset_id):
    """Updates dataset metadata (name, description, source, version, status)."""
    data = request.get_json() or {}
    name = data.get("dataset_name", "").strip()
    description = data.get("description", "").strip()
    source = data.get("source", "Kaggle").strip()
    version = data.get("version", "1.0").strip()
    status = data.get("status", "Active").strip()

    if not name:
        return jsonify({"status": "error", "message": "Dataset Name is required."}), 400

    try:
        updated = DatabaseManager.update_dataset(
            dataset_id=dataset_id,
            name=name,
            description=description,
            source=source,
            version=version,
            status=status
        )
        return jsonify({"status": "success", "message": f"Dataset '{name}' updated successfully."}), 200
    except ValueError as ve:
        return jsonify({"status": "error", "message": str(ve)}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@datasets_bp.route("/api/datasets/<int:dataset_id>", methods=["DELETE"])
def delete_dataset_api(dataset_id):
    """Deletes a dataset and its associated pipeline component."""
    force = request.args.get("force", "false").lower() == "true"
    try:
        result = DatabaseManager.delete_dataset(dataset_id, force=force)
        if result.get("deleted"):
            return jsonify({"status": "success", "message": result["message"]}), 200
        else:
            # Has dependencies — warn the user
            status_code = 409 if result.get("has_dependencies") else 404
            return jsonify({"status": "warning", **result}), status_code
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@datasets_bp.route("/api/datasets/<int:dataset_id>/preview", methods=["GET"])
def preview_dataset_api(dataset_id):
    """Returns first N rows preview and column schema for a dataset."""
    n = min(int(request.args.get("rows", 20)), 100)
    try:
        ds = DatabaseManager.get_dataset_by_id(dataset_id)
        if not ds:
            return jsonify({"status": "error", "message": f"Dataset #{dataset_id} not found."}), 404

        file_path = ds.get("file_path", "")
        if not file_path or not os.path.exists(file_path):
            # Return metadata-only preview from stored columns
            cl = ds.get("columns_list", "") or ""
            cols = [c.strip() for c in cl.split(",") if c.strip()]
            return jsonify({
                "status": "success",
                "file_available": False,
                "columns": cols,
                "row_count": ds.get("row_count", 0),
                "column_count": ds.get("column_count", 0),
                "preview_rows": [],
                "message": "CSV file not available on disk. Showing metadata only."
            }), 200

        rows_preview = []
        with open(file_path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            columns = reader.fieldnames or []
            for i, row in enumerate(reader):
                if i >= n:
                    break
                rows_preview.append(dict(row))

        return jsonify({
            "status": "success",
            "file_available": True,
            "dataset_name": ds.get("dataset_name", ""),
            "columns": columns,
            "row_count": ds.get("row_count", 0),
            "column_count": ds.get("column_count", 0),
            "preview_rows": rows_preview
        }), 200

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@datasets_bp.route("/api/datasets/compare", methods=["POST"])
def compare_datasets_api():
    """
    Compares two datasets or dataset versions.
    Accepts JSON: {"dataset_a_id": <int>, "dataset_b_id": <int>}
    Detects added/removed columns, row count changes, and basic differences.
    """
    data = request.get_json() or {}
    id_a = data.get("dataset_a_id")
    id_b = data.get("dataset_b_id")

    if not id_a or not id_b:
        return jsonify({"status": "error", "message": "Both dataset_a_id and dataset_b_id are required."}), 400

    try:
        ds_a = DatabaseManager.get_dataset_by_id(int(id_a))
        ds_b = DatabaseManager.get_dataset_by_id(int(id_b))
        if not ds_a or not ds_b:
            return jsonify({"status": "error", "message": "One or both datasets not found."}), 404

        cols_a = [c.strip() for c in (ds_a.get("columns_list") or "").split(",") if c.strip()]
        cols_b = [c.strip() for c in (ds_b.get("columns_list") or "").split(",") if c.strip()]

        set_a = set(cols_a)
        set_b = set(cols_b)

        added_cols = [c for c in cols_b if c not in set_a]
        removed_cols = [c for c in cols_a if c not in set_b]
        common_cols = [c for c in cols_b if c in set_a]

        row_diff = (ds_b.get("row_count") or 0) - (ds_a.get("row_count") or 0)
        col_diff = len(cols_b) - len(cols_a)
        size_diff = (ds_b.get("file_size_bytes") or 0) - (ds_a.get("file_size_bytes") or 0)

        # Graph impact and change advice calculation
        impact_data = None
        advice_data = None

        target_cid = ds_a.get("component_id")
        if target_cid:
            change_type = "Schema change" if (len(added_cols) > 0 or len(removed_cols) > 0) else "Data quality change"
            change_desc = (
                f"Dataset comparison between {ds_a.get('dataset_name')} v{ds_a.get('version', '1.0')} "
                f"and {ds_b.get('dataset_name')} v{ds_b.get('version', '2.0')}. "
                f"Added columns: {', '.join(added_cols) if added_cols else 'None'}; "
                f"Removed columns: {', '.join(removed_cols) if removed_cols else 'None'}; "
                f"Row delta: {row_diff:+d} rows."
            )
            try:
                impact = GraphBuilder.perform_impact_analysis(target_cid, change_type=change_type)
                whatif = GraphBuilder.run_what_if_simulation(target_cid)
                advice = build_change_advice(
                    impact=impact,
                    whatif=whatif,
                    change_type=change_type,
                    change_description=change_desc
                )
                impact_data = impact
                advice_data = advice
            except Exception as graph_err:
                current_app.logger.warning(f"Impact computation error in dataset comparison: {graph_err}")

        return jsonify({
            "status": "success",
            "dataset_a": {
                "id": ds_a["dataset_id"],
                "name": ds_a["dataset_name"],
                "version": ds_a.get("version", "1.0"),
                "row_count": ds_a.get("row_count", 0),
                "column_count": len(cols_a),
                "columns": cols_a
            },
            "dataset_b": {
                "id": ds_b["dataset_id"],
                "name": ds_b["dataset_name"],
                "version": ds_b.get("version", "1.0"),
                "row_count": ds_b.get("row_count", 0),
                "column_count": len(cols_b),
                "columns": cols_b
            },
            "comparison": {
                "added_columns": added_cols,
                "removed_columns": removed_cols,
                "common_columns": common_cols,
                "added_columns_count": len(added_cols),
                "removed_columns_count": len(removed_cols),
                "row_count_diff": row_diff,
                "column_count_diff": col_diff,
                "file_size_diff_bytes": size_diff,
                "has_schema_change": len(added_cols) > 0 or len(removed_cols) > 0
            },
            "impact": impact_data,
            "advice": advice_data
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
