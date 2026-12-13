"""
Manual Directed Graph Cycle Detection using 3-Color DFS.
Identifies circular dependencies and extracts the exact cycle path sequence.
"""

WHITE = 0  # Unvisited
GRAY = 1   # In current DFS recursion stack (active ancestor)
BLACK = 2  # Fully explored

def detect_directed_cycles(node_ids, node_names, edges):
    """
    Detects directed cycles using 3-Color Depth-First Search.
    
    Parameters:
        node_ids (list): List of component IDs
        node_names (dict): Mapping from ID to component name
        edges (list): Directed edges (source_id, destination_id)
        
    Returns:
        dict: {
            "has_cycle": bool,
            "cycles": list of list of node names forming cycle paths,
            "cycle_node_ids": list of all unique node IDs participating in cycles,
            "message": status description,
            "pipeline_implication": explanation of why cycles break pipelines
        }
    """
    name_map = node_names if isinstance(node_names, dict) else {nid: str(nid) for nid in node_ids}
    adj_list = {nid: [] for nid in node_ids}
    for src, dst in edges:
        if src in adj_list and dst in adj_list:
            adj_list[src].append(dst)

    color = {nid: WHITE for nid in node_ids}
    parent = {nid: None for nid in node_ids}
    cycles_found = []
    cycle_nodes_set = set()

    def dfs(u, path_stack):
        color[u] = GRAY
        path_stack.append(u)

        for v in adj_list[u]:
            if color[v] == GRAY:
                # Back-edge detected: u -> v where v is currently in recursion stack!
                # Extract cycle path from v up to u, then back to v
                try:
                    idx = path_stack.index(v)
                    cycle_nodes = path_stack[idx:] + [v]
                    cycle_names = [name_map.get(node, str(node)) for node in cycle_nodes]
                    cycles_found.append({
                        "cycle_path_ids": cycle_nodes,
                        "cycle_path_names": cycle_names,
                        "cycle_string": " -> ".join(cycle_names)
                    })
                    for cn in cycle_nodes:
                        cycle_nodes_set.add(cn)
                except ValueError:
                    pass
            elif color[v] == WHITE:
                parent[v] = u
                dfs(v, path_stack)

        path_stack.pop()
        color[u] = BLACK

    for node in node_ids:
        if color[node] == WHITE:
            dfs(node, [])

    has_cycle = len(cycles_found) > 0

    implication = (
        "In production data and machine learning pipelines, a directed dependency graph MUST form a "
        "Directed Acyclic Graph (DAG). If a cycle exists (e.g., A -> B -> C -> A), no valid execution "
        "order can be established because component A requires C, C requires B, and B requires A. "
        "This leads to circular wait, deadlocks, and infinite loops in automated pipeline runners."
    )

    if has_cycle:
        msg = f"⚠ Dependency Cycle Detected! Found {len(cycles_found)} circular dependency loop(s)."
    else:
        msg = "✓ No cycles detected. The dependency graph is a valid Directed Acyclic Graph (DAG)."

    return {
        "has_cycle": has_cycle,
        "cycles_count": len(cycles_found),
        "cycles": cycles_found,
        "cycle_node_ids": list(cycle_nodes_set),
        "message": msg,
        "pipeline_implication": implication
    }
