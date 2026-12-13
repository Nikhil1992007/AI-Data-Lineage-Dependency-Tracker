"""
Routes for End-Sem Discrete Mathematics Analysis and Interactive Studios.
Exposes APIs for Warshall's Algorithm, Kahn's Topological Sort, Cycle Detection,
Reachability, Dependency Impact, What-If Simulation, Relation Analysis, and Set Operations.
"""

from flask import Blueprint, render_template, request, jsonify
from graph.graph_builder import GraphBuilder
from database.db import DatabaseManager
from advisor.change_advisor import build_change_advice, ALLOWED_CHANGE_TYPES

analysis_bp = Blueprint("analysis", __name__)

# =============================================================================
# HTML Page Views
# =============================================================================

@analysis_bp.route("/impact", methods=["GET"])
def impact_page():
    """Renders the Dependency Impact Analysis and What-If Simulation Studio."""
    components = DatabaseManager.get_all_components()
    pipelines = DatabaseManager.get_all_pipelines()
    return render_template("impact.html", components=components, pipelines=pipelines)

@analysis_bp.route("/algorithms", methods=["GET"])
def algorithms_page():
    """Renders the Discrete Mathematics Algorithms Lab (Warshall, Topological Sort, etc.)."""
    components = DatabaseManager.get_all_components()
    return render_template("algorithms.html", components=components)


@analysis_bp.route("/api/dashboard/summary", methods=["GET"])
def dashboard_summary_api():
    """Returns dashboard KPI summaries and recent changes for the minimal dashboard."""
    summary = DatabaseManager.get_dashboard_summary()
    return jsonify({"status": "success", "summary": summary}), 200


# =============================================================================
# REST API Endpoints
# =============================================================================

@analysis_bp.route("/api/reachability/<int:component_id>", methods=["GET"])
def reachability_api(component_id):
    """
    Computes all nodes reachable from component_id.
    Query param ?method=bfs (default) or ?method=dfs
    """
    method = request.args.get("method", "bfs").lower()
    if method not in ["bfs", "dfs"]:
        method = "bfs"

    result = GraphBuilder.get_node_reachability(component_id, method=method)
    if not result:
        return jsonify({"status": "error", "message": f"Component ID {component_id} not found."}), 404

    return jsonify({"status": "success", "data": result}), 200


@analysis_bp.route("/api/transitive-closure", methods=["GET"])
@analysis_bp.route("/api/warshall", methods=["GET"])
def warshall_api():
    """
    Executes manual Warshall's algorithm to compute the Transitive Closure Matrix R*.
    Optional query param ?steps=true (default: true)
    """
    steps_param = request.args.get("steps", "true").lower() == "true"
    result = GraphBuilder.compute_transitive_closure_warshall(track_intermediate=steps_param)
    return jsonify({"status": "success", "data": result}), 200


@analysis_bp.route("/api/topological-sort", methods=["GET"])
def topological_sort_api():
    """
    Executes manual Kahn's algorithm for linear pipeline execution ordering.
    Halts with explicit message if graph contains a cycle.
    """
    result = GraphBuilder.topological_sort_pipeline()
    status_code = 200 if result["success"] else 400
    return jsonify({"status": "success" if result["success"] else "cycle_detected", "data": result}), status_code


@analysis_bp.route("/api/cycles", methods=["GET"])
def cycles_api():
    """
    Detects circular dependencies in the graph using 3-color DFS.
    Returns cycle paths and pipeline implication notes.
    """
    result = GraphBuilder.detect_pipeline_cycles()
    return jsonify({"status": "success", "data": result}), 200


@analysis_bp.route("/api/impact/<int:component_id>", methods=["GET"])
def impact_api(component_id):
    """
    Computes direct, indirect, and unaffected downstream components for component_id.
    Query params: ?change_type=... & ?pipeline_id=...
    """
    change_type = request.args.get("change_type", "").strip()
    pipeline_id = request.args.get("pipeline_id")
    try:
        pid = int(pipeline_id) if pipeline_id else None
    except (ValueError, TypeError):
        pid = None

    result = GraphBuilder.perform_impact_analysis(component_id, change_type=change_type, pipeline_id=pid)
    if not result:
        return jsonify({"status": "error", "message": f"Component ID {component_id} not found."}), 404
    return jsonify({"status": "success", "data": result}), 200


@analysis_bp.route("/api/what-if", methods=["POST"])
def what_if_api():
    """
    In-memory simulation of component knockout.
    Accepts JSON: {"component_id": <int>, "pipeline_id": <int, optional>}
    """
    data = request.get_json() or {}
    component_id = data.get("component_id")
    pipeline_id = data.get("pipeline_id")

    if component_id is None:
        return jsonify({"status": "error", "message": "component_id is required in JSON body."}), 400

    try:
        cid = int(component_id)
        pid = int(pipeline_id) if pipeline_id else None
    except (ValueError, TypeError):
        return jsonify({"status": "error", "message": "component_id must be an integer."}), 400

    result = GraphBuilder.run_what_if_simulation(cid, pipeline_id=pid)
    if not result:
        return jsonify({"status": "error", "message": f"Component ID {cid} not found."}), 404

    return jsonify({"status": "success", "data": result}), 200


@analysis_bp.route("/api/what-if/extended", methods=["POST"])
def extended_what_if_api():
    """
    Extended What-If simulation supporting:
    - component_failure / component_knockout
    - component_removal
    - component_change
    - dependency_removal
    - dependency_addition
    Operates strictly in-memory without modifying the database.
    """
    data = request.get_json() or {}
    pipeline_id = data.get("pipeline_id")
    try:
        pid = int(pipeline_id) if pipeline_id else None
    except (ValueError, TypeError):
        pid = None

    result = GraphBuilder.run_extended_what_if(data, pipeline_id=pid)
    if not result or result.get("status") == "error":
        msg = result.get("message") if result else "Simulation failed."
        return jsonify({"status": "error", "message": msg}), 400

    return jsonify({"status": "success", "simulation": result}), 200


@analysis_bp.route("/api/changes", methods=["GET"])
def get_changes_api():
    """Returns recorded component changes for audit and review."""
    pipeline_id = request.args.get("pipeline_id")
    status = request.args.get("status")
    limit = min(int(request.args.get("limit", 20)), 100)

    try:
        pid = int(pipeline_id) if pipeline_id else None
    except (ValueError, TypeError):
        pid = None

    changes = DatabaseManager.get_recent_changes(limit=limit, pipeline_id=pid, review_status=status)
    return jsonify({"status": "success", "count": len(changes), "changes": changes}), 200


@analysis_bp.route("/api/changes", methods=["POST"])
def record_change_api():
    """
    Records a component change, automatically computes downstream impact,
    and logs it for engineering review.
    Accepts JSON: {component_id, pipeline_id, change_type, change_description}
    """
    data = request.get_json() or {}
    component_id = data.get("component_id")
    pipeline_id = data.get("pipeline_id")
    change_type = data.get("change_type", "Schema change").strip()
    change_desc = data.get("change_description", "").strip()

    if not component_id:
        return jsonify({"status": "error", "message": "component_id is required."}), 400

    try:
        cid = int(component_id)
        comp = DatabaseManager.get_component_by_id(cid)
        if not comp:
            return jsonify({"status": "error", "message": f"Component ID {cid} not found."}), 404

        pid = int(pipeline_id) if pipeline_id else comp.get("pipeline_id")

        # Run impact analysis
        impact = GraphBuilder.perform_impact_analysis(cid, change_type=change_type, pipeline_id=pid)
        advice = build_change_advice(impact, change_type=change_type, change_description=change_desc)

        impact_summary = {
            "direct_count": impact["metrics"]["direct_count"],
            "indirect_count": impact["metrics"]["indirect_count"],
            "total_affected_count": impact["metrics"]["total_affected_count"],
            "severity": advice["severity"],
            "affected_percentage": impact["metrics"]["affected_percentage"]
        }

        change_id = DatabaseManager.log_component_change(
            pipeline_id=pid,
            component_id=cid,
            component_name=comp["component_name"],
            change_type=change_type,
            change_description=change_desc,
            impact_summary=impact_summary,
            review_status="Requires Review"
        )

        return jsonify({
            "status": "success",
            "message": f"Change recorded for '{comp['component_name']}'. Review required.",
            "change_id": change_id,
            "impact": impact,
            "advice": advice
        }), 201

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@analysis_bp.route("/api/changes/<int:change_id>/review", methods=["PUT"])
def review_change_api(change_id):
    """Updates review status of a recorded component change ('Reviewed', 'Applied', 'Requires Review')."""
    data = request.get_json() or {}
    status = data.get("review_status", "Reviewed").strip()
    try:
        updated = DatabaseManager.update_change_status(change_id, status)
        if not updated:
            return jsonify({"status": "error", "message": f"Change ID {change_id} not found."}), 404
        return jsonify({"status": "success", "message": f"Change #{change_id} marked as '{status}'."}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# =============================================================================
# Change Advisor REST Endpoint (Part B)
# =============================================================================

@analysis_bp.route("/api/change-advice", methods=["POST"])
def change_advice_api():
    """
    Generates structured ML Engineering change advice based on pipeline graph impact.
    Accepts JSON body: {component_id, change_type, change_description, pipeline_id, log_change}
    """
    data = request.get_json() or {}
    component_id = data.get("component_id")
    pipeline_id = data.get("pipeline_id")
    change_type = data.get("change_type", "Schema change")
    change_description = data.get("change_description", "").strip()
    log_change = data.get("log_change", False)

    if component_id is None:
        return jsonify({"status": "error", "message": "component_id is required in JSON body."}), 400

    try:
        cid = int(component_id)
        pid = int(pipeline_id) if pipeline_id else None
    except (ValueError, TypeError):
        return jsonify({"status": "error", "message": "component_id must be an integer."}), 400

    # 1. Compute graph-based impact analysis
    impact = GraphBuilder.perform_impact_analysis(cid, change_type=change_type, pipeline_id=pid)
    if not impact:
        return jsonify({"status": "error", "message": f"Component ID {cid} not found."}), 404

    # 2. Run what-if failure simulation
    whatif = GraphBuilder.run_what_if_simulation(cid, pipeline_id=pid)

    # 3. Call change advisor engine
    try:
        advice = build_change_advice(
            impact=impact,
            whatif=whatif,
            change_type=change_type,
            change_description=change_description
        )

        # Optionally log change for review
        change_id = None
        if log_change:
            comp_name = impact["target_component"]["name"]
            summary = {
                "direct_count": impact["metrics"]["direct_count"],
                "indirect_count": impact["metrics"]["indirect_count"],
                "total_affected_count": impact["metrics"]["total_affected_count"],
                "severity": advice["severity"],
                "affected_percentage": impact["metrics"]["affected_percentage"]
            }
            change_id = DatabaseManager.log_component_change(
                pipeline_id=pid,
                component_id=cid,
                component_name=comp_name,
                change_type=change_type,
                change_description=change_description,
                impact_summary=summary,
                review_status="Requires Review"
            )

        return jsonify({
            "status": "success",
            "severity": advice["severity"],
            "severity_reason": advice["severity_reason"],
            "impact_summary": advice["impact_summary"],
            "silent_failures": advice["silent_failures"],
            "action_plan": advice["action_plan"],
            "prioritized_action_plan": advice.get("prioritized_action_plan", []),
            "validation_checks": advice["validation_checks"],
            "rollback_plan": advice["rollback_plan"],
            "prevention": advice["prevention"],
            "llm_advice": advice["llm_advice"],
            "detailed_affected_components": advice.get("detailed_affected_components", []),
            "unaffected_components": advice.get("unaffected_components", []),
            "disclaimer": advice.get("disclaimer", ""),
            "change_id": change_id,
            "data": advice
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500




