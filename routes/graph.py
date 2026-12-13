from flask import Blueprint, render_template, request, jsonify
from graph.graph_builder import GraphBuilder

graph_bp = Blueprint("graph", __name__)

@graph_bp.route("/graph", methods=["GET"])
def graph_page():
    return render_template("graph.html")

@graph_bp.route("/api/graph", methods=["GET"])
def get_graph_data_api():
    pipeline_id = request.args.get("pipeline_id")
    try:
        pid = int(pipeline_id) if pipeline_id else None
    except (ValueError, TypeError):
        pid = None

    try:
        data = GraphBuilder.get_graph_data(pipeline_id=pid)
        return jsonify({
            "status": "success",
            "data": data
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@graph_bp.route("/api/graph/node/<int:node_id>", methods=["GET"])
def get_node_details_api(node_id):
    pipeline_id = request.args.get("pipeline_id")
    try:
        pid = int(pipeline_id) if pipeline_id else None
    except (ValueError, TypeError):
        pid = None

    try:
        node_details = GraphBuilder.get_node_details(node_id, pipeline_id=pid)
        if not node_details:
            return jsonify({"status": "error", "message": f"Component ID {node_id} not found in graph."}), 404
        return jsonify({
            "status": "success",
            "node": node_details
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
