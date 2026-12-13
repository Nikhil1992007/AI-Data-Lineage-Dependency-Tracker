"""
Manual Implementation of Warshall's Algorithm for Transitive Closure.
Computes the Reachability Matrix R* from the Boolean Adjacency Matrix W^(0).
Does NOT call external library algorithms.
"""

def build_adjacency_matrix(node_ids, edges):
    """
    Builds the initial Boolean adjacency matrix W^(0).
    
    Parameters:
        node_ids (list): List of component IDs
        edges (list of tuples): Directed edges (source_id, destination_id)
        
    Returns:
        tuple: (node_to_idx, idx_to_node, matrix)
    """
    n = len(node_ids)
    node_to_idx = {nid: idx for idx, nid in enumerate(node_ids)}
    idx_to_node = {idx: nid for idx, nid in enumerate(node_ids)}

    # Initialize n x n matrix with 0s
    matrix = [[0 for _ in range(n)] for _ in range(n)]

    for src, dst in edges:
        if src in node_to_idx and dst in node_to_idx:
            i = node_to_idx[src]
            j = node_to_idx[dst]
            matrix[i][j] = 1

    return node_to_idx, idx_to_node, matrix


def run_warshall_algorithm(node_ids, node_names, edges, track_intermediate=True):
    """
    Executes Warshall's algorithm manually from first principles.
    
    Formula:
        W^(k)[i][j] = W^(k-1)[i][j] OR (W^(k-1)[i][k] AND W^(k-1)[k][j])
        
    Parameters:
        node_ids (list): List of unique component IDs
        node_names (dict or list): Mapping from ID to human-readable component name
        edges (list): Directed edges (source_id, dest_id)
        track_intermediate (bool): Whether to record intermediate step matrices W^(k)
        
    Returns:
        dict: {
            "node_ids": node_ids,
            "node_names": [node_names.get(nid, str(nid)) for nid in node_ids],
            "initial_matrix": W^(0),
            "closure_matrix": W^(n),
            "intermediate_steps": list of steps,
            "new_transitive_edges": list of indirect dependencies,
            "explanation": formal mathematical text
        }
    """
    n = len(node_ids)
    if n == 0:
        return {
            "node_ids": [],
            "node_names": [],
            "initial_matrix": [],
            "closure_matrix": [],
            "intermediate_steps": [],
            "new_transitive_edges": [],
            "explanation": "Graph is empty; matrix is 0x0."
        }

    name_map = node_names if isinstance(node_names, dict) else {nid: str(nid) for nid in node_ids}
    node_to_idx, idx_to_node, W = build_adjacency_matrix(node_ids, edges)

    # Deep copy for initial matrix
    initial_matrix = [row[:] for row in W]
    intermediate_steps = []

    # Warshall's Algorithm: Iterate over intermediate vertices k from 0 to n-1
    for k in range(n):
        k_node_id = idx_to_node[k]
        k_node_name = name_map.get(k_node_id, f"Node {k_node_id}")
        newly_added_in_step = []

        # Previous matrix state W^(k-1)
        prev_matrix = [row[:] for row in W]

        for i in range(n):
            for j in range(n):
                # Only evaluate if not already reachable
                if prev_matrix[i][j] == 0:
                    # If path exists from i to k AND from k to j
                    if prev_matrix[i][k] == 1 and prev_matrix[k][j] == 1:
                        W[i][j] = 1
                        newly_added_in_step.append({
                            "from_id": idx_to_node[i],
                            "from_name": name_map.get(idx_to_node[i], str(idx_to_node[i])),
                            "to_id": idx_to_node[j],
                            "to_name": name_map.get(idx_to_node[j], str(idx_to_node[j])),
                            "via": k_node_name
                        })

        if track_intermediate:
            intermediate_steps.append({
                "step": k + 1,
                "intermediate_vertex": k_node_name,
                "intermediate_id": k_node_id,
                "new_connections_count": len(newly_added_in_step),
                "new_connections": newly_added_in_step,
                "matrix_snapshot": [row[:] for row in W]
            })

    # Collect all indirect edges created by transitive closure (edges in W but not in W^(0))
    new_transitive_edges = []
    for i in range(n):
        for j in range(n):
            if initial_matrix[i][j] == 0 and W[i][j] == 1:
                new_transitive_edges.append({
                    "source_id": idx_to_node[i],
                    "source_name": name_map.get(idx_to_node[i], str(idx_to_node[i])),
                    "destination_id": idx_to_node[j],
                    "destination_name": name_map.get(idx_to_node[j], str(idx_to_node[j]))
                })

    explanation = (
        "Warshall's algorithm is a dynamic programming method for computing the Transitive Closure "
        "and Reachability Matrix R* of a directed graph. At iteration k, the entry W^(k)[i][j] is 1 "
        "if and only if there is a directed path from vertex v_i to vertex v_j whose intermediate "
        "vertices are all members of the subset {v_1, v_2, ..., v_k}. After n iterations, "
        "the resulting matrix W^(n) represents all directed reachability paths across the pipeline."
    )

    return {
        "node_ids": node_ids,
        "node_names": [name_map.get(nid, str(nid)) for nid in node_ids],
        "initial_matrix": initial_matrix,
        "closure_matrix": W,
        "intermediate_steps": intermediate_steps,
        "new_transitive_edges": new_transitive_edges,
        "total_new_edges": len(new_transitive_edges),
        "explanation": explanation
    }
