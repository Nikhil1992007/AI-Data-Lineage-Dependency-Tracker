"""
Manual Implementation of Kahn's Algorithm for Topological Sorting.
Computes a linear execution order of vertices in a Directed Acyclic Graph (DAG).
Detects cycles and halts if graph is non-DAG.
"""

from collections import deque

def kahns_topological_sort(node_ids, node_names, edges):
    """
    Executes Kahn's algorithm manually from first principles.
    
    Parameters:
        node_ids (list): List of component IDs
        node_names (dict): Mapping from ID to component name
        edges (list): Directed edges (source_id, destination_id)
        
    Returns:
        dict: {
            "success": True or False,
            "order": list of {id, name},
            "steps": list of execution steps for viva explanation,
            "message": status description
        }
    """
    name_map = node_names if isinstance(node_names, dict) else {nid: str(nid) for nid in node_ids}
    total_nodes = len(node_ids)

    if total_nodes == 0:
        return {
            "success": True,
            "order": [],
            "steps": [],
            "message": "Graph is empty."
        }

    # 1. Initialize in-degree dictionary and adjacency list
    in_degree = {nid: 0 for nid in node_ids}
    adj_list = {nid: [] for nid in node_ids}

    for src, dst in edges:
        if src in in_degree and dst in in_degree:
            adj_list[src].append(dst)
            in_degree[dst] += 1

    # 2. Find all vertices with in-degree 0
    queue = deque([nid for nid in node_ids if in_degree[nid] == 0])
    
    topological_order = []
    steps = []
    step_num = 1

    initial_zero_in_degree = [name_map.get(nid, str(nid)) for nid in queue]
    steps.append({
        "step": step_num,
        "action": "Find Initial Zero In-Degree Vertices (Root Sources)",
        "queue_contents": initial_zero_in_degree,
        "description": f"Found {len(queue)} component(s) with in-degree = 0: {', '.join(initial_zero_in_degree) if initial_zero_in_degree else 'None'}"
    })

    # 3. Process the queue
    while queue:
        curr = queue.popleft()
        curr_name = name_map.get(curr, str(curr))
        topological_order.append({"id": curr, "name": curr_name})

        freed_neighbors = []
        for neighbor in adj_list[curr]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)
                freed_neighbors.append(name_map.get(neighbor, str(neighbor)))

        step_num += 1
        steps.append({
            "step": step_num,
            "action": f"Process '{curr_name}'",
            "enqueued_components": freed_neighbors,
            "description": f"Processed '{curr_name}'. Decremented downstream dependencies. Enqueued: {', '.join(freed_neighbors) if freed_neighbors else 'None'}"
        })

    # 4. Check if topological sort was successful
    if len(topological_order) != total_nodes:
        unresolved_count = total_nodes - len(topological_order)
        unresolved_nodes = [name_map.get(nid, str(nid)) for nid, deg in in_degree.items() if deg > 0]
        return {
            "success": False,
            "order": [],
            "steps": steps,
            "cycle_detected": True,
            "unresolved_components": unresolved_nodes,
            "message": "Topological sorting is not possible because the dependency graph contains a cycle."
        }

    return {
        "success": True,
        "order": topological_order,
        "steps": steps,
        "cycle_detected": False,
        "message": "Valid Pipeline Execution Order computed successfully."
    }
