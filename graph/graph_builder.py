"""
Graph Builder Module
Constructs a Directed Graph G = (V, E) using NetworkX from the database components and dependencies.
Integrates manual Discrete Mathematics algorithms for Warshall Transitive Closure,
Kahn's Topological Sort, Cycle Detection, and Impact Analysis.
"""

import networkx as nx
from database.db import DatabaseManager
from graph_algorithms.traversal import manual_bfs, manual_dfs, find_directed_path
from graph_algorithms.warshall import run_warshall_algorithm
from graph_algorithms.topological_sort import kahns_topological_sort
from graph_algorithms.cycle_detection import detect_directed_cycles
from graph_algorithms.impact_analysis import (
    analyze_component_impact,
    simulate_what_if_failure,
    simulate_extended_what_if,
    rank_critical_components
)
from graph_algorithms.relation_analysis import analyze_dependency_relation
from graph_algorithms.set_operations import perform_set_operations


class GraphBuilder:
    @classmethod
    def build_digraph(cls, pipeline_id=None):
        """
        Constructs a NetworkX DiGraph G = (V, E) from components and dependencies.
        - Vertices (V): Components (filtered by pipeline_id if provided).
        - Edges (E): Dependencies, where edge (u, v) signifies that component v depends on component u.
        """
        G = nx.DiGraph()

        components = DatabaseManager.get_all_components(pipeline_id=pipeline_id)
        dependencies = DatabaseManager.get_all_dependencies(pipeline_id=pipeline_id)

        # Add Nodes to Graph
        for comp in components:
            cid = comp["component_id"]
            G.add_node(
                cid,
                id=cid,
                name=comp["component_name"],
                type=comp["component_type"],
                description=comp.get("description", "") or "",
                owner=comp.get("owner", "") or "Data Science Team",
                status=comp.get("status", "Active") or "Active",
                pipeline_id=comp.get("pipeline_id")
            )

        # Add Directed Edges to Graph
        for dep in dependencies:
            src = dep["source_component_id"]
            dest = dep["destination_component_id"]
            if G.has_node(src) and G.has_node(dest):
                G.add_edge(
                    src,
                    dest,
                    id=f"e_{dep['dependency_id']}",
                    dependency_id=dep["dependency_id"],
                    description=dep.get("description", "") or "",
                    source_name=dep.get("source_name", ""),
                    destination_name=dep.get("destination_name", "")
                )

        return G

    @classmethod
    def get_raw_graph_data(cls, pipeline_id=None):
        """Helper to extract node lists, name/type maps, and edge tuples."""
        components = DatabaseManager.get_all_components(pipeline_id=pipeline_id)
        dependencies = DatabaseManager.get_all_dependencies(pipeline_id=pipeline_id)

        node_ids = [c["component_id"] for c in components]
        node_names = {c["component_id"]: c["component_name"] for c in components}
        node_types = {c["component_id"]: c["component_type"] for c in components}
        
        valid_id_set = set(node_ids)
        edges = [
            (d["source_component_id"], d["destination_component_id"])
            for d in dependencies
            if d["source_component_id"] in valid_id_set and d["destination_component_id"] in valid_id_set
        ]

        return {
            "components": components,
            "dependencies": dependencies,
            "node_ids": node_ids,
            "node_names": node_names,
            "node_types": node_types,
            "edges": edges
        }

    @classmethod
    def get_graph_data(cls, pipeline_id=None):
        """
        Returns full graph statistics, Cytoscape.js elements, and Discrete Mathematics mappings.
        """
        G = cls.build_digraph(pipeline_id=pipeline_id)
        raw = cls.get_raw_graph_data(pipeline_id=pipeline_id)

        total_nodes = G.number_of_nodes()
        total_edges = G.number_of_edges()

        # In-degree d^-(v) and Out-degree d^+(v)
        in_degrees = {n: G.in_degree(n) for n in G.nodes()}
        out_degrees = {n: G.out_degree(n) for n in G.nodes()}

        # Source Nodes (In-degree = 0) and Sink Nodes (Out-degree = 0)
        source_nodes = [
            {"id": n, "name": G.nodes[n]["name"], "type": G.nodes[n]["type"]}
            for n, deg in in_degrees.items() if deg == 0
        ]
        sink_nodes = [
            {"id": n, "name": G.nodes[n]["name"], "type": G.nodes[n]["type"]}
            for n, deg in out_degrees.items() if deg == 0
        ]

        # Component Type Distribution
        type_counts = {}
        for n, data in G.nodes(data=True):
            ctype = data.get("type", "Unknown")
            type_counts[ctype] = type_counts.get(ctype, 0) + 1

        # ---------------------------------------------------------------------
        # Expanded End-Sem Discrete Mathematics Metrics
        # ---------------------------------------------------------------------
        # Graph Density: |E| / (|V| * (|V| - 1)) for directed graphs
        if total_nodes > 1:
            graph_density = round(total_edges / (total_nodes * (total_nodes - 1)), 4)
        else:
            graph_density = 0.0

        # Average Degree: |E| / |V|
        avg_degree = round(total_edges / max(1, total_nodes), 2)

        # Number of Weakly Disconnected Components
        if total_nodes > 0:
            try:
                disconnected_components_count = nx.number_weakly_connected_components(G)
            except Exception:
                disconnected_components_count = 1
        else:
            disconnected_components_count = 0

        # Cycle Detection
        cycle_info = detect_directed_cycles(raw["node_ids"], raw["node_names"], raw["edges"])

        # Max Downstream Impact & Max Dependency Depth
        adj_dict = {nid: list(G.successors(nid)) for nid in G.nodes()}
        max_downstream_impact = 0
        max_dependency_depth = 0

        for n in G.nodes():
            bfs_res = manual_bfs(adj_dict, n)
            reach_count = len(bfs_res["reachable_nodes"])
            if reach_count > max_downstream_impact:
                max_downstream_impact = reach_count
            depth = max(bfs_res["levels"].values()) if bfs_res["levels"] else 0
            if depth > max_dependency_depth:
                max_dependency_depth = depth

        # ---------------------------------------------------------------------
        # Cytoscape.js Elements Formatting
        # ---------------------------------------------------------------------
        elements = {"nodes": [], "edges": []}

        for n, data in G.nodes(data=True):
            direct_deps = [
                {"id": pred, "name": G.nodes[pred]["name"], "type": G.nodes[pred]["type"]}
                for pred in G.predecessors(n)
            ]
            direct_dependents = [
                {"id": succ, "name": G.nodes[succ]["name"], "type": G.nodes[succ]["type"]}
                for succ in G.successors(n)
            ]

            elements["nodes"].append({
                "data": {
                    "id": str(n),
                    "numeric_id": n,
                    "label": data["name"],
                    "name": data["name"],
                    "type": data["type"],
                    "description": data["description"],
                    "owner": data["owner"],
                    "status": data["status"],
                    "in_degree": in_degrees.get(n, 0),
                    "out_degree": out_degrees.get(n, 0),
                    "direct_dependencies": direct_deps,
                    "direct_dependents": direct_dependents
                }
            })

        for u, v, data in G.edges(data=True):
            elements["edges"].append({
                "data": {
                    "id": data.get("id", f"e_{u}_{v}"),
                    "source": str(u),
                    "target": str(v),
                    "description": data.get("description", ""),
                    "source_name": data.get("source_name", G.nodes[u]["name"]),
                    "destination_name": data.get("destination_name", G.nodes[v]["name"])
                }
            })

        # ---------------------------------------------------------------------
        # Discrete Mathematics Formalism
        # ---------------------------------------------------------------------
        dm_formalism = {
            "vertex_set_symbol": "V",
            "vertex_count": total_nodes,
            "vertices_list": [G.nodes[n]["name"] for n in G.nodes()],
            "edge_set_symbol": "E = R",
            "edge_count": total_edges,
            "relation_description": "Binary relation R on V: (u, v) in R iff v directly depends on u",
            "relations_list": [
                f"({G.nodes[u]['name']}, {G.nodes[v]['name']})"
                for u, v in G.edges()
            ]
        }

        return {
            "stats": {
                "total_nodes": total_nodes,
                "total_edges": total_edges,
                "source_nodes": source_nodes,
                "sink_nodes": sink_nodes,
                "source_count": len(source_nodes),
                "sink_count": len(sink_nodes),
                "type_counts": type_counts,
                # New End-Sem Metrics
                "graph_density": graph_density,
                "average_degree": avg_degree,
                "max_downstream_impact": max_downstream_impact,
                "max_dependency_depth": max_dependency_depth,
                "cycles_count": cycle_info["cycles_count"],
                "has_cycle": cycle_info["has_cycle"],
                "disconnected_components_count": disconnected_components_count
            },
            "elements": elements,
            "discrete_math": dm_formalism
        }

    @classmethod
    def get_node_details(cls, node_id, pipeline_id=None):
        """Fetches detailed dependency information for a specific selected component."""
        try:
            node_id = int(node_id)
        except (ValueError, TypeError):
            return None

        G = cls.build_digraph(pipeline_id=pipeline_id)
        if not G.has_node(node_id):
            return None

        data = G.nodes[node_id]
        in_deg = G.in_degree(node_id)
        out_deg = G.out_degree(node_id)

        direct_dependencies = [
            {
                "component_id": pred,
                "component_name": G.nodes[pred]["name"],
                "component_type": G.nodes[pred]["type"]
            }
            for pred in G.predecessors(node_id)
        ]

        direct_dependents = [
            {
                "component_id": succ,
                "component_name": G.nodes[succ]["name"],
                "component_type": G.nodes[succ]["type"]
            }
            for succ in G.successors(node_id)
        ]

        return {
            "component_id": node_id,
            "component_name": data["name"],
            "component_type": data["type"],
            "description": data["description"],
            "owner": data["owner"],
            "status": data["status"],
            "in_degree": in_deg,
            "out_degree": out_deg,
            "direct_dependencies": direct_dependencies,
            "direct_dependents": direct_dependents
        }

    # =========================================================================
    # END-SEM DISCRETE MATHEMATICS ALGORITHM INTEGRATIONS
    # =========================================================================

    @classmethod
    def compute_transitive_closure_warshall(cls, track_intermediate=True, pipeline_id=None):
        """Computes Transitive Closure Matrix using manual Warshall's Algorithm."""
        raw = cls.get_raw_graph_data(pipeline_id=pipeline_id)
        return run_warshall_algorithm(
            raw["node_ids"],
            raw["node_names"],
            raw["edges"],
            track_intermediate=track_intermediate
        )

    @classmethod
    def topological_sort_pipeline(cls, pipeline_id=None):
        """Computes valid linear execution sequence using manual Kahn's algorithm."""
        raw = cls.get_raw_graph_data(pipeline_id=pipeline_id)
        return kahns_topological_sort(
            raw["node_ids"],
            raw["node_names"],
            raw["edges"]
        )

    @classmethod
    def detect_pipeline_cycles(cls, pipeline_id=None):
        """Detects circular dependencies using 3-color DFS recursion stack."""
        raw = cls.get_raw_graph_data(pipeline_id=pipeline_id)
        return detect_directed_cycles(
            raw["node_ids"],
            raw["node_names"],
            raw["edges"]
        )

    @classmethod
    def perform_impact_analysis(cls, component_id, change_type="", pipeline_id=None):
        """Computes direct, indirect, and unaffected downstream components."""
        try:
            component_id = int(component_id)
        except (ValueError, TypeError):
            return None
        raw = cls.get_raw_graph_data(pipeline_id=pipeline_id)
        return analyze_component_impact(
            raw["node_ids"],
            raw["node_names"],
            raw["node_types"],
            raw["edges"],
            component_id,
            change_type=change_type
        )

    @classmethod
    def run_what_if_simulation(cls, component_id, pipeline_id=None):
        """Simulates in-memory component knockout and target availability."""
        try:
            component_id = int(component_id)
        except (ValueError, TypeError):
            return None
        raw = cls.get_raw_graph_data(pipeline_id=pipeline_id)
        return simulate_what_if_failure(
            raw["node_ids"],
            raw["node_names"],
            raw["node_types"],
            raw["edges"],
            component_id
        )

    @classmethod
    def run_extended_what_if(cls, spec, pipeline_id=None):
        """Simulates component changes, removal, knockout, or dependency changes in-memory."""
        raw = cls.get_raw_graph_data(pipeline_id=pipeline_id)
        return simulate_extended_what_if(
            raw["node_ids"],
            raw["node_names"],
            raw["node_types"],
            raw["edges"],
            spec
        )

    @classmethod
    def get_critical_components(cls, pipeline_id=None):
        """Ranks components by their Project-defined Downstream Impact Measure."""
        raw = cls.get_raw_graph_data(pipeline_id=pipeline_id)
        return rank_critical_components(
            raw["node_ids"],
            raw["node_names"],
            raw["node_types"],
            raw["edges"]
        )

    @classmethod
    def analyze_relation_properties(cls, pipeline_id=None):
        """Evaluates Reflexivity, Irreflexivity, Symmetry, Antisymmetry, Transitivity of R."""
        raw = cls.get_raw_graph_data(pipeline_id=pipeline_id)
        return analyze_dependency_relation(
            raw["node_ids"],
            raw["node_names"],
            raw["edges"]
        )

    @classmethod
    def analyze_set_operations(cls, pipeline_id=None):
        """Demonstrates Set Theory operations on components partitioned by type."""
        raw = cls.get_raw_graph_data(pipeline_id=pipeline_id)
        return perform_set_operations(raw["components"])

    @classmethod
    def get_node_reachability(cls, component_id, method="bfs", pipeline_id=None):
        """Manual BFS or DFS reachability from component_id."""
        try:
            component_id = int(component_id)
        except (ValueError, TypeError):
            return None

        raw = cls.get_raw_graph_data(pipeline_id=pipeline_id)
        if component_id not in raw["node_ids"]:
            return None

        adj_dict = {nid: [] for nid in raw["node_ids"]}
        for s, d in raw["edges"]:
            if s in adj_dict and d in adj_dict:
                adj_dict[s].append(d)

        if method.lower() == "dfs":
            res = manual_dfs(adj_dict, component_id)
        else:
            res = manual_bfs(adj_dict, component_id)

        reachable_objects = [
            {
                "id": nid,
                "name": raw["node_names"].get(nid, str(nid)),
                "type": raw["node_types"].get(nid, "Unknown"),
                "path_from_source": [raw["node_names"].get(p, str(p)) for p in find_directed_path(adj_dict, component_id, nid)]
            }
            for nid in res["reachable_nodes"]
        ]

        return {
            "source_component": {
                "id": component_id,
                "name": raw["node_names"].get(component_id, str(component_id)),
                "type": raw["node_types"].get(component_id, "Unknown")
            },
            "method_used": method.upper(),
            "total_reachable": len(reachable_objects),
            "reachable_components": reachable_objects,
            "traversal_order": [raw["node_names"].get(nid, str(nid)) for nid in res["traversal_order"]]
        }
