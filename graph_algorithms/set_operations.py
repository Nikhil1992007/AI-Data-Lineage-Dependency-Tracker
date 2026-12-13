"""
Set Theory Operations on Pipeline Components.
Demonstrates mathematical sets, subsets, unions, intersections, set differences,
and complements using live components from the database.
"""

def perform_set_operations(components):
    """
    Partitions components into formal mathematical sets by type,
    then evaluates standard set algebra operations.
    
    Parameters:
        components (list of dict): List of components {component_id, component_name, component_type, ...}
        
    Returns:
        dict: Defined sets and computed operations with component details.
    """
    comp_map = {c["component_id"]: c["component_name"] for c in components}
    type_map = {c["component_id"]: c["component_type"] for c in components}
    all_ids = set(c["component_id"] for c in components)

    # 1. Mathematical Sets Definitions
    # Universe V: All components
    set_V = all_ids

    # D: Datasets (raw datasets, data sources, processed datasets)
    set_D = set(c["component_id"] for c in components if c["component_type"] in ["Dataset", "Processed Dataset", "Data Source"])

    # M: ML Models
    set_M = set(c["component_id"] for c in components if c["component_type"] == "ML Model")

    # A: APIs
    set_A = set(c["component_id"] for c in components if c["component_type"] == "API")

    # P: Pipeline Processing Transformations (Cleaning, Feature Engineering)
    set_P = set(c["component_id"] for c in components if c["component_type"] in ["Data Cleaning", "Feature Engineering"])

    # App: Consumer Applications
    set_App = set(c["component_id"] for c in components if c["component_type"] == "Application")

    # Helper to serialize sets into human-readable objects
    def format_set(id_set):
        return [
            {
                "id": cid,
                "name": comp_map.get(cid, str(cid)),
                "type": type_map.get(cid, "Unknown")
            }
            for cid in sorted(id_set, key=lambda x: comp_map.get(x, str(x)))
        ]

    base_sets = {
        "V": {
            "name": "Universe Set (V)",
            "symbol": "V",
            "description": "Set of all pipeline stages/components registered in MySQL",
            "cardinality": len(set_V),
            "elements": format_set(set_V)
        },
        "D": {
            "name": "Dataset Components (D)",
            "symbol": "D",
            "description": "Raw datasets, partitioned feature sets, and data stores",
            "cardinality": len(set_D),
            "elements": format_set(set_D)
        },
        "M": {
            "name": "ML Model Components (M)",
            "symbol": "M",
            "description": "Trained machine learning models and estimators (including ibm.pkl)",
            "cardinality": len(set_M),
            "elements": format_set(set_M)
        },
        "A": {
            "name": "API Components (A)",
            "symbol": "A",
            "description": "REST API services exposing models and data endpoints",
            "cardinality": len(set_A),
            "elements": format_set(set_A)
        },
        "P": {
            "name": "Processing Pipeline Stages (P)",
            "symbol": "P",
            "description": "Data cleaning, transformation, and feature engineering stages",
            "cardinality": len(set_P),
            "elements": format_set(set_P)
        },
        "App": {
            "name": "Application Components (App)",
            "symbol": "App",
            "description": "End-user client applications, dashboards, and CRM tools",
            "cardinality": len(set_App),
            "elements": format_set(set_App)
        }
    }

    # 2. Mathematical Set Operations
    # Union D U M
    union_D_M = set_D | set_M
    # Intersection D n M
    inter_D_M = set_D & set_M
    # Difference D - M
    diff_D_M = set_D - set_M
    # Union M U A
    union_M_A = set_M | set_A
    # Union P U M
    union_P_M = set_P | set_M
    # Intersection P n D
    inter_P_D = set_P & set_D
    # Complement of M in V: V \ M
    comp_M = set_V - set_M
    # Symmetric Difference D XOR M: (D \ M) U (M \ D)
    symm_diff_D_M = set_D ^ set_M

    operations = [
        {
            "operation": "D ∪ M",
            "name": "Union: Datasets ∪ Models",
            "formula": "{ x | x ∈ D ∨ x ∈ M }",
            "cardinality": len(union_D_M),
            "description": "All stages that are either a data store or a machine learning model.",
            "elements": format_set(union_D_M)
        },
        {
            "operation": "D ∩ M",
            "name": "Intersection: Datasets ∩ Models",
            "formula": "{ x | x ∈ D ∧ x ∈ M }",
            "cardinality": len(inter_D_M),
            "description": "Components that are simultaneously a dataset and an ML model (mutually disjoint in a well-architected pipeline).",
            "elements": format_set(inter_D_M)
        },
        {
            "operation": "D \\ M",
            "name": "Set Difference: Datasets − Models",
            "formula": "{ x | x ∈ D ∧ x ∉ M }",
            "cardinality": len(diff_D_M),
            "description": "Data assets excluding any model artifacts.",
            "elements": format_set(diff_D_M)
        },
        {
            "operation": "M ∪ A",
            "name": "Union: Models ∪ APIs",
            "formula": "{ x | x ∈ M ∨ x ∈ A }",
            "cardinality": len(union_M_A),
            "description": "Serving infrastructure components: models and API endpoints.",
            "elements": format_set(union_M_A)
        },
        {
            "operation": "P ∪ M",
            "name": "Union: Preprocessing ∪ Models",
            "formula": "{ x | x ∈ P ∨ x ∈ M }",
            "cardinality": len(union_P_M),
            "description": "Transformations and model scoring stages in the machine learning core.",
            "elements": format_set(union_P_M)
        },
        {
            "operation": "P ∩ D",
            "name": "Intersection: Preprocessing ∩ Datasets",
            "formula": "{ x | x ∈ P ∧ x ∈ D }",
            "cardinality": len(inter_P_D),
            "description": "Components categorized as both transformation and storage (disjoint by taxonomy).",
            "elements": format_set(inter_P_D)
        },
        {
            "operation": "V \\ M",
            "name": "Complement: V \\ M (Non-Model Components)",
            "formula": "{ x | x ∈ V ∧ x ∉ M }",
            "cardinality": len(comp_M),
            "description": "All pipeline components except machine learning models.",
            "elements": format_set(comp_M)
        },
        {
            "operation": "D ⊕ M",
            "name": "Symmetric Difference: D ⊕ M",
            "formula": "(D \\ M) ∪ (M \\ D)",
            "cardinality": len(symm_diff_D_M),
            "description": "Components that are strictly datasets or strictly models, but not both.",
            "elements": format_set(symm_diff_D_M)
        }
    ]

    return {
        "base_sets": base_sets,
        "operations": operations
    }
