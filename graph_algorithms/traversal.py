"""
Manual Graph Traversal Algorithms: BFS and DFS
Implemented from scratch without relying on external traversal library black boxes.
Used to compute reachability sets and directed path sequences.
"""

from collections import deque

def manual_bfs(adj_list, start_node):
    """
    Manual Breadth-First Search (BFS) traversal from start_node.
    
    Parameters:
        adj_list (dict): Adjacency list representation {u: [v1, v2, ...]}
        start_node (int or str): Starting component ID
        
    Returns:
        dict: {
            "reachable_nodes": list of nodes reachable from start_node (excluding start_node itself),
            "traversal_order": list of nodes in the order they were visited,
            "levels": dict mapping node -> distance/level from start_node,
            "parents": dict mapping node -> predecessor in BFS tree
        }
    """
    if start_node not in adj_list:
        return {
            "reachable_nodes": [],
            "traversal_order": [],
            "levels": {},
            "parents": {}
        }

    visited = set([start_node])
    queue = deque([start_node])
    traversal_order = []
    levels = {start_node: 0}
    parents = {start_node: None}

    while queue:
        current = queue.popleft()
        if current != start_node:
            traversal_order.append(current)

        for neighbor in adj_list.get(current, []):
            if neighbor not in visited:
                visited.add(neighbor)
                parents[neighbor] = current
                levels[neighbor] = levels[current] + 1
                queue.append(neighbor)

    reachable = [n for n in visited if n != start_node]
    return {
        "reachable_nodes": reachable,
        "traversal_order": traversal_order,
        "levels": levels,
        "parents": parents
    }


def manual_dfs(adj_list, start_node):
    """
    Manual Depth-First Search (DFS) traversal from start_node.
    
    Parameters:
        adj_list (dict): Adjacency list representation {u: [v1, v2, ...]}
        start_node (int or str): Starting component ID
        
    Returns:
        dict: {
            "reachable_nodes": list of nodes reachable from start_node (excluding start_node),
            "traversal_order": list of nodes in DFS discovery order
        }
    """
    if start_node not in adj_list:
        return {
            "reachable_nodes": [],
            "traversal_order": []
        }

    visited = set()
    traversal_order = []

    def dfs_visit(u):
        visited.add(u)
        if u != start_node:
            traversal_order.append(u)
        for v in adj_list.get(u, []):
            if v not in visited:
                dfs_visit(v)

    dfs_visit(start_node)

    reachable = [n for n in visited if n != start_node]
    return {
        "reachable_nodes": reachable,
        "traversal_order": traversal_order
    }


def find_directed_path(adj_list, start_node, target_node):
    """
    Finds a directed path from start_node to target_node using BFS parent pointers.
    
    Returns:
        list of nodes on the path [start_node, ..., target_node], or empty list if unreachable.
    """
    if start_node == target_node:
        return [start_node]

    bfs_result = manual_bfs(adj_list, start_node)
    parents = bfs_result["parents"]

    if target_node not in parents:
        return []

    path = []
    curr = target_node
    while curr is not None:
        path.append(curr)
        curr = parents[curr]

    path.reverse()
    return path
