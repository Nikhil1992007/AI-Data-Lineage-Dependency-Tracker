from flask import Blueprint, render_template, request, jsonify, redirect
from database.db import DatabaseManager

dependencies_bp = Blueprint("dependencies", __name__)

@dependencies_bp.route("/dependencies", methods=["GET"])
def dependencies_page():
    return redirect("/components#dependencies")

@dependencies_bp.route("/api/dependencies", methods=["GET"])
def get_dependencies_api():
    try:
        deps = DatabaseManager.get_all_dependencies()
        return jsonify({
            "status": "success",
            "count": len(deps),
            "dependencies": deps
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@dependencies_bp.route("/api/dependencies", methods=["POST"])
def add_dependency_api():
    data = request.get_json() or {}
    source_id = data.get("source_component_id")
    destination_id = data.get("destination_component_id")
    description = data.get("description", "").strip()

    if source_id is None or destination_id is None:
        return jsonify({
            "status": "error",
            "message": "Both Source Component and Destination Component are required."
        }), 400

    try:
        new_dep_id = DatabaseManager.add_dependency(
            source_id=source_id,
            dest_id=destination_id,
            description=description
        )
        return jsonify({
            "status": "success",
            "message": "Dependency established successfully.",
            "dependency_id": new_dep_id
        }), 201
    except ValueError as ve:
        # Validation error (self-dependency, duplicate, not found)
        return jsonify({"status": "error", "message": str(ve)}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@dependencies_bp.route("/api/dependencies/<int:dependency_id>", methods=["DELETE"])
def delete_dependency_api(dependency_id):
    try:
        deleted = DatabaseManager.delete_dependency(dependency_id)
        if not deleted:
            return jsonify({
                "status": "error",
                "message": f"Dependency ID {dependency_id} not found."
            }), 404
        return jsonify({
            "status": "success",
            "message": f"Dependency ID {dependency_id} deleted successfully."
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
