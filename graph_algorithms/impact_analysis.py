"""
Advanced Dependency Impact Analysis, What-If Simulation, and Critical Components Ranking.
Operates on the directed dependency graph to assess change propagation and component failure risks.
Discrete Mathematics Course Project.
"""

from collections import deque
from graph_algorithms.traversal import manual_bfs, find_directed_path
from graph_algorithms.cycle_detection import detect_directed_cycles


def _get_failure_mode(comp_type, comp_name, change_type=""):
    """Generates specific failure mode description for an affected component."""
    type_map = {
        "Dataset": f"'{comp_name}' (Dataset) schema mismatch, unvalidated columns, or row volume discrepancy.",
        "Data Cleaning": f"'{comp_name}' (Data Cleaning) type-casting or null imputation produces unexpected NaNs or silent record drops.",
        "Feature Engineering": f"'{comp_name}' (Feature Engineering) transformers encounter unexpected columns, mismatched tensor dimensions, or unmapped categorical levels.",
        "Processed Dataset": f"'{comp_name}' (Processed Dataset) partition matrices have corrupted feature alignments or shape discrepancies between train and test splits.",
        "ML Model": f"'{comp_name}' (ML Model) receives malformed feature vectors, resulting in prediction degradation, shape errors, or silent defaults.",
        "API": f"'{comp_name}' (API) inference endpoint fails schema parsing or throws 500 serialization errors when serving predictions.",
        "Application": f"'{comp_name}' (Application) dashboard displays stale predictions, broken KPI metrics, or alert anomalies.",
        "Data Source": f"'{comp_name}' (Data Source) upstream connection dropped or extraction payload changed."
    }
    return type_map.get(comp_type, f"'{comp_name}' ({comp_type}) encounters unexpected upstream payload structure.")


def _get_check_item(comp_type, comp_name, change_type=""):
    """Generates specific validation check for an affected component."""
    check_map = {
        "Dataset": f"Validate raw schema: assert column presence, types, and non-empty batch counts.",
        "Data Cleaning": f"Assert null imputation boundaries, data type casts, and record retention counts.",
        "Feature Engineering": f"Verify feature vector dimensions, scaler parameter ranges, and categorical encoding maps.",
        "Processed Dataset": f"Check matrix split ratios (80/20 train/test), tensor shapes, and column alignment.",
        "ML Model": f"Run inference benchmark: compare ROC-AUC, F1-score, and latency against production baseline.",
        "API": f"Execute OpenAPI contract tests and verify /predict JSON response payloads with edge cases.",
        "Application": f"Verify end-to-end telemetry, retention alert banners, and customer churn probability score cards.",
        "Data Source": f"Validate upstream data source schema contract and ingest connectivity."
    }
    return check_map.get(comp_type, f"Verify '{comp_name}' input/output contract against upstream stage.")


def _get_action_recommendation(comp_type, comp_name, change_type=""):
    """Generates actionable recommendation for an affected component."""
    action_map = {
        "Dataset": f"Update dataset documentation and re-profile schema metadata.",
        "Data Cleaning": f"Update cleaning logic and re-execute sanitization pipeline on fresh inputs.",
        "Feature Engineering": f"Re-fit encoders and normalizers; update feature registry to align with upstream changes.",
        "Processed Dataset": f"Re-materialize processed matrices and verify partition splits before downstream consumption.",
        "ML Model": f"Retrain or re-validate model estimator against freshly materialized features.",
        "API": f"Update API input validation schema and verify route compatibility (/v1 vs /v2).",
        "Application": f"Run smoke tests on CRM dashboard and confirm real-time predictions render correctly.",
        "Data Source": f"Update pipeline ingestion adapter and alert data provider."
    }
    return action_map.get(comp_type, f"Test and re-certify '{comp_name}' before promoting to production.")


def analyze_component_impact(node_ids, node_names, node_types, edges, target_node_id, change_type=""):
    """
    Computes direct, indirect, and unaffected downstream components for a selected component.
    Explains for each affected component:
    1. Why it may be affected
    2. Connecting dependency
    3. What could go wrong
    4. What should be checked
    5. Recommended action
    
    Parameters:
        node_ids (list): List of component IDs
        node_names (dict): Mapping from ID to component name
        node_types (dict): Mapping from ID to component type
        edges (list): Directed edges (source_id, destination_id)
        target_node_id (int): Component whose impact is being evaluated
        change_type (str, optional): Category of change
        
    Returns:
        dict: Full impact metrics, breakdown of directly affected, indirectly affected, and unaffected components.
    """
    if target_node_id not in node_ids:
        return None

    adj_list = {nid: [] for nid in node_ids}
    for src, dst in edges:
        if src in adj_list and dst in adj_list:
            adj_list[src].append(dst)

    # 1. Direct dependents (immediate out-neighbors: target -> v)
    direct_ids = set(adj_list.get(target_node_id, []))

    # 2. Run manual BFS to find all reachable nodes and their distance/depth
    bfs_result = manual_bfs(adj_list, target_node_id)
    all_reachable_ids = set(bfs_result["reachable_nodes"])
    levels = bfs_result["levels"]

    # 3. Indirect dependents = all reachable minus direct dependents
    indirect_ids = all_reachable_ids - direct_ids

    # 4. Unaffected components = all pipeline nodes except target and reachable
    unaffected_ids = set(node_ids) - {target_node_id} - all_reachable_ids

    total_affected_count = len(all_reachable_ids)
    total_components = len(node_ids)
    
    # Calculate impact percentage relative to all other components
    max_possible_affected = max(1, total_components - 1)
    affected_percentage = round((total_affected_count / max_possible_affected) * 100, 1)

    # Maximum dependency propagation depth
    max_depth = max([levels.get(nid, 0) for nid in all_reachable_ids], default=0)

    target_name = node_names.get(target_node_id, str(target_node_id))
    target_type = node_types.get(target_node_id, "Unknown")

    # Helper to format detailed component impact object
    def format_comp(nid, is_direct=False):
        cname = node_names.get(nid, str(nid))
        ctype = node_types.get(nid, "Unknown")
        depth = levels.get(nid, 1)
        path_ids = find_directed_path(adj_list, target_node_id, nid)
        path_names = [node_names.get(p, str(p)) for p in path_ids]

        if is_direct:
            why = f"Directly consumes data or artifacts produced by '{target_name}' via edge ({target_name} -> {cname})."
            conn_dep = f"{target_name} -> {cname}"
        else:
            prev_node = path_names[-2] if len(path_names) >= 2 else target_name
            why = f"Indirectly relies on '{target_name}' across {depth} dependency hop(s) via path: {' -> '.join(path_names)}."
            conn_dep = f"{prev_node} -> {cname}"

        return {
            "id": nid,
            "name": cname,
            "type": ctype,
            "depth": depth,
            "is_direct": is_direct,
            "path": path_names,
            "connecting_dependency": conn_dep,
            "why_affected": why,
            "what_could_go_wrong": _get_failure_mode(ctype, cname, change_type),
            "what_should_be_checked": _get_check_item(ctype, cname, change_type),
            "recommended_action": _get_action_recommendation(ctype, cname, change_type)
        }

    direct_components = sorted([format_comp(nid, is_direct=True) for nid in direct_ids], key=lambda x: x["name"])
    indirect_components = sorted([format_comp(nid, is_direct=False) for nid in indirect_ids], key=lambda x: (x["depth"], x["name"]))

    unaffected_components = sorted([
        {
            "id": nid,
            "name": node_names.get(nid, str(nid)),
            "type": node_types.get(nid, "Unknown"),
            "status": "Unaffected",
            "reason": f"Component is located upstream or on an isolated branch with no directed path from '{target_name}'."
        }
        for nid in unaffected_ids
    ], key=lambda x: x["name"])

    disclaimer = (
        "Graph reachability identifies potentially affected components based on dependency topology. "
        "It does not prove that components are actually broken. Validation checks are recommended to confirm integrity."
    )

    return {
        "target_component": {
            "id": target_node_id,
            "name": target_name,
            "type": target_type
        },
        "metrics": {
            "direct_count": len(direct_ids),
            "indirect_count": len(indirect_ids),
            "unaffected_count": len(unaffected_ids),
            "total_affected_count": total_affected_count,
            "total_pipeline_components": total_components,
            "affected_percentage": affected_percentage,
            "max_propagation_depth": max_depth
        },
        "directly_affected": direct_components,
        "indirectly_affected": indirect_components,
        "unaffected": unaffected_components,
        "directly_affected_ids": list(direct_ids),
        "indirectly_affected_ids": list(indirect_ids),
        "unaffected_ids": list(unaffected_ids),
        "all_affected_ids": list(all_reachable_ids),
        "disclaimer": disclaimer
    }


def simulate_what_if_failure(node_ids, node_names, node_types, edges, knocked_out_node_id):
    """
    Simulates what happens if a component becomes unavailable or fails.
    Operates strictly in-memory without modifying database records.
    """
    if knocked_out_node_id not in node_ids:
        return None

    knocked_name = node_names.get(knocked_out_node_id, str(knocked_out_node_id))
    
    # 1. Evaluate downstream components affected by the knockout
    impact = analyze_component_impact(node_ids, node_names, node_types, edges, knocked_out_node_id)
    downstream_affected_ids = set(impact["all_affected_ids"])

    # 2. Build remaining in-memory graph without knocked_out_node_id
    surviving_nodes = [nid for nid in node_ids if nid != knocked_out_node_id]
    surviving_edges = [(s, d) for s, d in edges if s != knocked_out_node_id and d != knocked_out_node_id]

    surviving_adj = {nid: [] for nid in surviving_nodes}
    for s, d in surviving_edges:
        if s in surviving_adj and d in surviving_adj:
            surviving_adj[s].append(d)

    # 3. Check reachability of key milestone stages from remaining source nodes
    in_degrees = {nid: 0 for nid in surviving_nodes}
    for s, d in surviving_edges:
        if d in in_degrees:
            in_degrees[d] += 1

    surviving_sources = [nid for nid, deg in in_degrees.items() if deg == 0]
    
    reachable_from_sources = set()
    for src in surviving_sources:
        bfs_res = manual_bfs(surviving_adj, src)
        reachable_from_sources.add(src)
        reachable_from_sources.update(bfs_res["reachable_nodes"])

    milestone_targets = [
        {"key": "ibm_pkl", "label": "ibm.pkl (ML Model)", "match": "ibm.pkl"},
        {"key": "prediction_api", "label": "Prediction API", "match": "Prediction API"},
        {"key": "customer_app", "label": "Customer Application", "match": "Customer"}
    ]

    milestone_status = []
    for m in milestone_targets:
        target_id = next((nid for nid, name in node_names.items() if m["match"].lower() in name.lower()), None)
        if target_id is None:
            milestone_status.append({
                "label": m["label"],
                "exists": False,
                "reachable": False,
                "status_text": "Not Registered"
            })
        elif target_id == knocked_out_node_id:
            milestone_status.append({
                "label": m["label"],
                "exists": True,
                "reachable": False,
                "status_text": "Knocked Out Directly"
            })
        elif target_id in downstream_affected_ids:
            milestone_status.append({
                "label": m["label"],
                "exists": True,
                "reachable": False,
                "status_text": "Blocked by Upstream Failure"
            })
        else:
            milestone_status.append({
                "label": m["label"],
                "exists": True,
                "reachable": True,
                "status_text": "Operational (Reachable)"
            })

    return {
        "knocked_out_component": {
            "id": knocked_out_node_id,
            "name": knocked_name,
            "type": node_types.get(knocked_out_node_id, "Unknown")
        },
        "downstream_broken_count": len(downstream_affected_ids),
        "downstream_broken_components": impact["directly_affected"] + impact["indirectly_affected"],
        "milestone_availability": milestone_status,
        "impact_percentage": impact["metrics"]["affected_percentage"],
        "simulation_note": "In-memory simulation only. No database modifications occurred."
    }


def simulate_extended_what_if(node_ids, node_names, node_types, edges, spec):
    """
    Extends what-if simulation to support:
    - component_failure / component_knockout
    - component_removal
    - component_change
    - dependency_removal
    - dependency_addition
    Operates strictly in-memory without modifying the database.
    """
    sim_type = spec.get("simulation_type") or spec.get("action") or "component_failure"

    if sim_type in ["component_failure", "component_knockout"]:
        target_id = spec.get("component_id") or spec.get("target_node_id")
        res = simulate_what_if_failure(node_ids, node_names, node_types, edges, target_id)
        if res:
            res["action_applied"] = sim_type
        return res

    elif sim_type == "component_removal":
        target_id = spec.get("component_id") or spec.get("target_node_id")
        if target_id not in node_ids:
            return {"status": "error", "message": f"Component ID {target_id} not found."}
        
        target_name = node_names.get(target_id, str(target_id))
        target_type = node_types.get(target_id, "Unknown")

        # Baseline impact
        impact = analyze_component_impact(node_ids, node_names, node_types, edges, target_id)

        # Removed edges
        removed_edges = [
            {"source_id": s, "dest_id": d, "source_name": node_names.get(s), "dest_name": node_names.get(d)}
            for s, d in edges if s == target_id or d == target_id
        ]

        return {
            "simulation_type": "component_removal",
            "action_applied": "component_removal",
            "target_component": {"id": target_id, "name": target_name, "type": target_type},
            "downstream_broken_count": len(impact["all_affected_ids"]),
            "downstream_broken_components": impact["directly_affected"] + impact["indirectly_affected"],
            "incident_dependencies_removed": removed_edges,
            "incident_dependencies_count": len(removed_edges),
            "simulation_note": f"Simulating removal of '{target_name}'. In-memory only; pipeline unchanged."
        }

    elif sim_type == "component_change":
        target_id = spec.get("component_id") or spec.get("target_node_id")
        change_type = spec.get("change_type", "Schema change")
        change_desc = spec.get("change_description", "")
        if target_id not in node_ids:
            return {"status": "error", "message": f"Component ID {target_id} not found."}

        impact = analyze_component_impact(node_ids, node_names, node_types, edges, target_id, change_type=change_type)
        return {
            "simulation_type": "component_change",
            "action_applied": "component_change",
            "target_component": impact["target_component"],
            "change_type": change_type,
            "change_description": change_desc,
            "metrics": impact["metrics"],
            "directly_affected": impact["directly_affected"],
            "indirectly_affected": impact["indirectly_affected"],
            "unaffected": impact["unaffected"],
            "simulation_note": f"Simulating change '{change_type}' on '{impact['target_component']['name']}'. In-memory only."
        }

    elif sim_type == "dependency_removal":
        src_id = spec.get("source_component_id") or spec.get("source_id")
        dst_id = spec.get("destination_component_id") or spec.get("destination_id")
        edge_exists = (src_id, dst_id) in edges
        if not edge_exists:
            return {"status": "error", "message": f"Dependency ({src_id} -> {dst_id}) does not exist in graph."}

        new_edges = [(s, d) for s, d in edges if not (s == src_id and d == dst_id)]
        src_name = node_names.get(src_id, str(src_id))
        dst_name = node_names.get(dst_id, str(dst_id))

        # Check reachability from destination node in modified graph
        adj_mod = {nid: [] for nid in node_ids}
        for s, d in new_edges:
            adj_mod[s].append(d)

        bfs_dst = manual_bfs(adj_mod, dst_id)
        broken_path_desc = f"Downstream dependency chain broken at edge ({src_name} -> {dst_name})."

        return {
            "simulation_type": "dependency_removal",
            "action_applied": "dependency_removal",
            "removed_edge": {
                "source_id": src_id,
                "source_name": src_name,
                "dest_id": dst_id,
                "dest_name": dst_name
            },
            "downstream_nodes_isolated": [node_names.get(nid, str(nid)) for nid in bfs_dst["reachable_nodes"]],
            "notes": broken_path_desc,
            "simulation_note": "Simulating dependency removal. In-memory only; pipeline unchanged."
        }

    elif sim_type == "dependency_addition":
        src_id = spec.get("source_component_id") or spec.get("source_id")
        dst_id = spec.get("destination_component_id") or spec.get("destination_id")

        if src_id not in node_ids or dst_id not in node_ids:
            return {"status": "error", "message": "Source or destination component ID not found in graph."}

        if src_id == dst_id:
            return {"status": "error", "message": "Self-dependency is invalid: component cannot depend on itself."}

        src_name = node_names.get(src_id, str(src_id))
        dst_name = node_names.get(dst_id, str(dst_id))

        if (src_id, dst_id) in edges:
            return {"status": "error", "message": f"Dependency already exists: ({src_name} -> {dst_name})."}

        test_edges = edges + [(src_id, dst_id)]
        cycle_res = detect_directed_cycles(node_ids, node_names, test_edges)
        if cycle_res["has_cycle"]:
            return {
                "status": "error",
                "action_applied": "dependency_addition",
                "message": f"Simulated dependency ({src_name} -> {dst_name}) would introduce a circular dependency (Cycle: {cycle_res['cycles']})."
            }

        return {
            "simulation_type": "dependency_addition",
            "action_applied": "dependency_addition",
            "added_edge": {
                "source_id": src_id,
                "source_name": src_name,
                "dest_id": dst_id,
                "dest_name": dst_name
            },
            "cycle_check_passed": True,
            "notes": f"Simulated dependency ({src_name} -> {dst_name}) creates a valid DAG connection.",
            "simulation_note": "Simulating dependency addition. In-memory only; pipeline unchanged."
        }

        return {
            "simulation_type": "dependency_addition",
            "added_edge": {
                "source_id": src_id,
                "source_name": src_name,
                "dest_id": dst_id,
                "dest_name": dst_name
            },
            "would_create_cycle": cycle_res["has_cycle"],
            "cycle_details": cycle_res["cycle_paths"] if cycle_res["has_cycle"] else [],
            "simulation_note": "Simulating dependency addition. In-memory only; pipeline unchanged."
        }

    return {"status": "error", "message": f"Unsupported simulation type '{sim_type}'."}


def rank_critical_components(node_ids, node_names, node_types, edges):
    """
    Ranks components by their 'Project-defined Downstream Impact Measure'.
    Impact Measure = Total downstream reachable components.
    """
    adj_list = {nid: [] for nid in node_ids}
    for src, dst in edges:
        if src in adj_list and dst in adj_list:
            adj_list[src].append(dst)

    ranked_list = []
    for nid in node_ids:
        bfs_res = manual_bfs(adj_list, nid)
        downstream_count = len(bfs_res["reachable_nodes"])
        
        # Categorize Impact Level
        if downstream_count >= 4:
            level = "High"
            badge_class = "danger"
        elif downstream_count >= 2:
            level = "Medium"
            badge_class = "warning"
        else:
            level = "Low"
            badge_class = "success"

        ranked_list.append({
            "component_id": nid,
            "component_name": node_names.get(nid, str(nid)),
            "component_type": node_types.get(nid, "Unknown"),
            "downstream_count": downstream_count,
            "impact_level": level,
            "badge_class": badge_class
        })

    # Sort descending by downstream_count, then ascending by name
    ranked_list.sort(key=lambda x: (-x["downstream_count"], x["component_name"]))
    return ranked_list
