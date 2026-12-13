from flask import Blueprint, render_template, request, jsonify
from database.db import DatabaseManager
from config import Config

components_bp = Blueprint("components", __name__)

@components_bp.route("/components", methods=["GET"])
def components_page():
    return render_template("components.html", component_types=Config.COMPONENT_TYPES)

@components_bp.route("/api/components", methods=["GET"])
def get_components_api():
    search = request.args.get("search", "").strip()
    type_filter = request.args.get("type", "").strip()
    try:
        comps = DatabaseManager.get_all_components(search=search, type_filter=type_filter)
        return jsonify({
            "status": "success",
            "count": len(comps),
            "components": comps
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@components_bp.route("/api/components/<int:component_id>", methods=["GET"])
def get_single_component_api(component_id):
    try:
        comp = DatabaseManager.get_component_by_id(component_id)
        if not comp:
            return jsonify({"status": "error", "message": f"Component ID {component_id} not found."}), 404
        return jsonify({"status": "success", "component": comp}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@components_bp.route("/api/components", methods=["POST"])
def add_component_api():
    data = request.get_json() or {}
    name = data.get("component_name", "").strip()
    comp_type = data.get("component_type", "").strip()
    description = data.get("description", "").strip()
    owner = data.get("owner", "Data Science Team").strip()
    status = data.get("status", "Active").strip()

    if not name:
        return jsonify({"status": "error", "message": "Component Name is required."}), 400
    if not comp_type:
        return jsonify({"status": "error", "message": "Component Type is required."}), 400
    if comp_type not in Config.COMPONENT_TYPES:
        return jsonify({
            "status": "error",
            "message": f"Invalid Component Type '{comp_type}'. Allowed types: {', '.join(Config.COMPONENT_TYPES)}"
        }), 400

    try:
        new_id = DatabaseManager.add_component(
            name=name,
            comp_type=comp_type,
            description=description,
            owner=owner or "Data Science Team",
            status=status or "Active"
        )
        return jsonify({
            "status": "success",
            "message": f"Component '{name}' created successfully.",
            "component_id": new_id
        }), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@components_bp.route("/api/components/<int:component_id>", methods=["PUT"])
def update_component_api(component_id):
    data = request.get_json() or {}
    name = data.get("component_name", "").strip()
    comp_type = data.get("component_type", "").strip()
    description = data.get("description", "").strip()
    owner = data.get("owner", "Data Science Team").strip()
    status = data.get("status", "Active").strip()

    if not name:
        return jsonify({"status": "error", "message": "Component Name is required."}), 400
    if not comp_type:
        return jsonify({"status": "error", "message": "Component Type is required."}), 400
    if comp_type not in Config.COMPONENT_TYPES:
        return jsonify({
            "status": "error",
            "message": f"Invalid Component Type '{comp_type}'. Allowed types: {', '.join(Config.COMPONENT_TYPES)}"
        }), 400

    try:
        updated = DatabaseManager.update_component(
            component_id=component_id,
            name=name,
            comp_type=comp_type,
            description=description,
            owner=owner,
            status=status
        )
        if not updated:
            return jsonify({"status": "error", "message": f"Component ID {component_id} not found."}), 404
        return jsonify({
            "status": "success",
            "message": f"Component '{name}' updated successfully."
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@components_bp.route("/api/components/<int:component_id>", methods=["DELETE"])
def delete_component_api(component_id):
    try:
        deleted = DatabaseManager.delete_component(component_id)
        if not deleted:
            return jsonify({"status": "error", "message": f"Component ID {component_id} not found."}), 404
        return jsonify({
            "status": "success",
            "message": f"Component ID {component_id} and associated dependencies deleted successfully."
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
