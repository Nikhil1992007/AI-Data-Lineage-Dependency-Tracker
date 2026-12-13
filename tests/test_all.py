"""
Unified Test Suite for AI Data Lineage & Dependency Tracker.
Discrete Mathematics Course Project.

Consolidates all verification scenarios:
1. Model inspection & sample pipeline initialization
2. NetworkX graph building & node details
3. Dependency validation rules (irreflexive, no duplicates)
4. Core UI routes (4 pages + redirects) and REST APIs
5. Manual graph algorithms (BFS, DFS, Warshall Transitive Closure, Kahn's Topological Sort, Cycle Detection)
6. Relation properties analysis & set operations
7. Graph impact analysis & in-memory what-if simulation
8. ML Change Advisor (Part B) - offline rule engine, severity levels, action plans, and API
"""

import os
import sys
import unittest

# Ensure project root is available in sys.path
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app import create_app
from database.db import DatabaseManager
from graph.graph_builder import GraphBuilder
from routes.model import inspect_model
from graph_algorithms.traversal import manual_bfs, manual_dfs
from graph_algorithms.warshall import run_warshall_algorithm
from graph_algorithms.topological_sort import kahns_topological_sort
from graph_algorithms.cycle_detection import detect_directed_cycles
from graph_algorithms.impact_analysis import (
    analyze_component_impact,
    simulate_what_if_failure,
    rank_critical_components
)
from graph_algorithms.relation_analysis import analyze_dependency_relation
from graph_algorithms.set_operations import perform_set_operations
from advisor.change_advisor import build_change_advice, ALLOWED_CHANGE_TYPES


class TestAllLineageFeatures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.client = cls.app.test_client()
        # Initialize SQLite database and populate 7-stage pipeline
        DatabaseManager.init_db()
        DatabaseManager.load_sample_pipeline()

    # =========================================================================
    # 1. Base Model & Sample Pipeline Population
    # =========================================================================
    def test_01_model_inspection_safe(self):
        """Verify model inspection handles presence or absence of ibm.pkl gracefully."""
        info = inspect_model()
        self.assertIn(info["status"], ["Not Found", "Loaded"])
        if info["status"] == "Not Found":
            self.assertEqual(
                info["message"],
                "ML model not found. Please place ibm.pkl inside the models folder."
            )

    def test_02_sample_7_stage_pipeline_population(self):
        """Test populating the sample pipelines."""
        result = DatabaseManager.load_sample_pipeline()
        self.assertEqual(result["status"], "success")
        self.assertGreaterEqual(result.get("components_count", 0), 7)

        comps = DatabaseManager.get_all_components()
        comp_names = [c["component_name"] for c in comps]
        expected_stages = [
            "Customer Churn Dataset",
            "Data Cleaning",
            "Feature Engineering",
            "Feature Scaling",
            "ML Model",
            "Prediction API",
            "Application"
        ]
        for stage in expected_stages:
            self.assertIn(stage, comp_names, f"Missing expected stage: {stage}")

        deps = DatabaseManager.get_all_dependencies()
        self.assertGreaterEqual(len(deps), 6)

    # =========================================================================
    # 2. Graph Construction & Node Inspection
    # =========================================================================
    def test_03_networkx_graph_builder(self):
        """Verify NetworkX DiGraph creation, in-degrees, out-degrees, sources, and sinks."""
        graph_data = GraphBuilder.get_graph_data()
        stats = graph_data["stats"]
        elements = graph_data["elements"]

        self.assertGreaterEqual(stats["total_nodes"], 7)
        self.assertGreaterEqual(stats["total_edges"], 6)
        self.assertGreaterEqual(len(elements["nodes"]), 7)
        self.assertGreaterEqual(len(elements["edges"]), 6)

        # Source node has in-degree = 0 (root dataset)
        source_names = [s["name"] for s in stats["source_nodes"]]
        self.assertIn("Customer Churn Dataset", source_names)

        # Sink node has out-degree = 0 (end consumer application)
        sink_names = [s["name"] for s in stats["sink_nodes"]]
        self.assertIn("Application", sink_names)

    def test_04_node_detail_inspection(self):
        """Verify direct dependencies and dependents inspection for Feature Engineering."""
        comps = DatabaseManager.get_all_components()
        fe_comp = next((c for c in comps if c["component_name"] == "Feature Engineering"), None)
        self.assertIsNotNone(fe_comp)

        details = GraphBuilder.get_node_details(fe_comp["component_id"])
        self.assertIsNotNone(details)
        self.assertEqual(details["in_degree"], 1)
        self.assertEqual(details["out_degree"], 1)

        dep_names = [d["component_name"] for d in details["direct_dependencies"]]
        self.assertIn("Data Cleaning", dep_names)

        dependent_names = [d["component_name"] for d in details["direct_dependents"]]
        self.assertIn("Feature Scaling", dependent_names)

    def test_05_dependency_validation_rules(self):
        """Verify self-dependency and duplicate dependency prevention."""
        comps = DatabaseManager.get_all_components()
        cid = comps[0]["component_id"]

        # Rule 1: Self-loop rejection
        with self.assertRaises(ValueError):
            DatabaseManager.add_dependency(cid, cid, "Self loop test")

        # Rule 2: Duplicate dependency rejection
        deps = DatabaseManager.get_all_dependencies()
        if deps:
            first_dep = deps[0]
            with self.assertRaises(ValueError):
                DatabaseManager.add_dependency(
                    first_dep["source_component_id"],
                    first_dep["destination_component_id"],
                    "Duplicate edge test"
                )

    # =========================================================================
    # 3. Core UI Routes & Redirects (4 Clean Pages)
    # =========================================================================
    def test_06_four_core_pages_and_redirects(self):
        """Verify the 5 main navigation sections respond with 200 and legacy pages redirect cleanly."""
        # The 5 primary sections + tools
        primary_pages = [
            "/",
            "/dashboard",
            "/datasets",
            "/pipelines",
            "/impact",
            "/history",
            "/graph",
            "/components",
            "/algorithms"
        ]
        for route in primary_pages:
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 200, f"Primary page GET {route} failed")

        # Legacy redirects: /dependencies -> /components, /model -> /components
        redirect_routes = ["/dependencies", "/model"]
        for r in redirect_routes:
            resp = self.client.get(r, follow_redirects=False)
            self.assertIn(resp.status_code, [301, 302], f"Expected redirect for {r}")

        # Core REST APIs
        apis = [
            "/api/components",
            "/api/dependencies",
            "/api/graph",
            "/api/model/status",
            "/api/system/status",
            "/api/dashboard/summary",
            "/api/pipelines",
            "/api/changes"
        ]
        for api in apis:
            resp = self.client.get(api)
            self.assertEqual(resp.status_code, 200, f"API GET {api} failed")

    # =========================================================================
    # 4. Manual Graph Algorithms & Scenarios
    # =========================================================================
    def test_07_linear_chain_reachability(self):
        """Test linear graph A -> B -> C -> D."""
        node_ids = [101, 102, 103, 104]
        node_names = {101: "A", 102: "B", 103: "C", 104: "D"}
        edges = [(101, 102), (102, 103), (103, 104)]
        adj = {101: [102], 102: [103], 103: [104], 104: []}

        bfs_res = manual_bfs(adj, 101)
        dfs_res = manual_dfs(adj, 101)
        self.assertEqual(set(bfs_res["reachable_nodes"]), {102, 103, 104})
        self.assertEqual(set(dfs_res["reachable_nodes"]), {102, 103, 104})

        warshall_res = run_warshall_algorithm(node_ids, node_names, edges, track_intermediate=False)
        closure = warshall_res["closure_matrix"]
        self.assertEqual(closure[0][1], 1)
        self.assertEqual(closure[0][2], 1)
        self.assertEqual(closure[0][3], 1)

    def test_08_diamond_branch_and_topological_sort(self):
        """Test diamond graph A -> B, A -> C, B -> D, C -> D."""
        node_ids = [1, 2, 3, 4]
        node_names = {1: "A", 2: "B", 3: "C", 4: "D"}
        edges = [(1, 2), (1, 3), (2, 4), (3, 4)]
        adj = {1: [2, 3], 2: [4], 3: [4], 4: []}

        bfs_res = manual_bfs(adj, 1)
        self.assertEqual(set(bfs_res["reachable_nodes"]), {2, 3, 4})

        topo_res = kahns_topological_sort(node_ids, node_names, edges)
        self.assertTrue(topo_res["success"])
        order_names = [item["name"] for item in topo_res["order"]]
        self.assertEqual(order_names[0], "A")
        self.assertEqual(order_names[-1], "D")

    def test_09_disconnected_and_cycle_handling(self):
        """Test disconnected components and cycle detection with 3-color DFS."""
        # Disconnected
        adj_disc = {1: [2], 2: [], 3: [4], 4: []}
        bfs_res = manual_bfs(adj_disc, 1)
        self.assertEqual(set(bfs_res["reachable_nodes"]), {2})
        self.assertNotIn(3, bfs_res["reachable_nodes"])

        # Cycle: A -> B -> C -> A
        cycle_nodes = [1, 2, 3]
        cycle_names = {1: "A", 2: "B", 3: "C"}
        cycle_edges = [(1, 2), (2, 3), (3, 1)]

        cycle_res = detect_directed_cycles(cycle_nodes, cycle_names, cycle_edges)
        self.assertTrue(cycle_res["has_cycle"])

        topo_res = kahns_topological_sort(cycle_nodes, cycle_names, cycle_edges)
        self.assertFalse(topo_res["success"])
        self.assertIn("cycle", topo_res["message"].lower())

    def test_10_single_node_and_empty_graph(self):
        """Test edge cases: single node and empty graph."""
        w_empty = run_warshall_algorithm([], {}, [])
        self.assertEqual(w_empty["closure_matrix"], [])

        topo_empty = kahns_topological_sort([], {}, [])
        self.assertTrue(topo_empty["success"])

        w_single = run_warshall_algorithm([1], {1: "Alone"}, [], track_intermediate=False)
        self.assertEqual(w_single["closure_matrix"], [[0]])

    def test_11_missing_component_404(self):
        """Querying non-existent component returns 404 cleanly."""
        resp1 = self.client.get("/api/reachability/999999")
        self.assertEqual(resp1.status_code, 404)
        resp2 = self.client.get("/api/impact/999999")
        self.assertEqual(resp2.status_code, 404)

    # =========================================================================
    # 5. Live Pipeline Verification (Algorithms, Impact, What-If)
    # =========================================================================
    def test_12_live_pipeline_analysis(self):
        """Verify Warshall, Kahn, cycles, impact, what-if, relation, and sets on live DB."""
        # Warshall
        w_res = GraphBuilder.compute_transitive_closure_warshall(track_intermediate=True)
        self.assertGreater(len(w_res["closure_matrix"]), 0)

        # Kahn
        topo = GraphBuilder.topological_sort_pipeline()
        self.assertTrue(topo["success"])

        # Cycle check
        cycles = GraphBuilder.detect_pipeline_cycles()
        self.assertFalse(cycles["has_cycle"])

        # Impact for Data Cleaning
        comps = DatabaseManager.get_all_components()
        dc_comp = next((c for c in comps if c["component_name"] == "Data Cleaning"), None)
        self.assertIsNotNone(dc_comp)

        impact = GraphBuilder.perform_impact_analysis(dc_comp["component_id"])
        self.assertEqual(impact["metrics"]["direct_count"], 1)  # Feature Engineering
        self.assertGreaterEqual(impact["metrics"]["indirect_count"], 4)

        # What-If
        whatif = GraphBuilder.run_what_if_simulation(dc_comp["component_id"])
        self.assertGreaterEqual(whatif["downstream_broken_count"], 5)

        # Critical components
        critical = GraphBuilder.get_critical_components()
        self.assertGreaterEqual(len(critical), 7)
        self.assertIn("Customer Churn Dataset", [c["component_name"] for c in critical[:3]])

        # Relation properties
        rel = GraphBuilder.analyze_relation_properties()
        self.assertFalse(rel["is_equivalence_relation"])

        # Set analysis
        sets_res = GraphBuilder.analyze_set_operations()
        self.assertIn("D", sets_res["base_sets"])

    # =========================================================================
    # 6. Change Advisor Tests (Part B)
    # =========================================================================
    def test_13_advisor_dataset_schema_change_high_or_critical(self):
        """
        Verify advice for a Dataset schema change shows High or Critical severity
        in the 7-stage pipeline (all downstream nodes affected).
        """
        comps = DatabaseManager.get_all_components()
        dataset_comp = next((c for c in comps if c["component_name"] == "Customer Churn Dataset"), None)
        self.assertIsNotNone(dataset_comp, "Customer Churn Dataset component not found.")

        impact = GraphBuilder.perform_impact_analysis(dataset_comp["component_id"])
        whatif = GraphBuilder.run_what_if_simulation(dataset_comp["component_id"])

        advice = build_change_advice(
            impact=impact,
            whatif=whatif,
            change_type="Schema change",
            change_description="Renamed TotalCharges column to total_charges and cast MonthlyCharges to float32."
        )

        # Must be High or Critical severity
        self.assertIn(advice["severity"], ["High", "Critical"])
        self.assertIn("affected", advice["severity_reason"].lower())

        # Check silent failures generated
        self.assertGreater(len(advice["silent_failures"]), 0)

        # Check action plan is ordered by dependency depth (upstream first)
        plan = advice["action_plan"]
        self.assertGreaterEqual(len(plan), 6)
        # Step 1 must name the target dataset
        self.assertIn(dataset_comp["component_name"], plan[0])
        # Downstream steps must name real components (Data Cleaning, Feature Engineering, etc.)
        all_plan_text = " ".join(plan)
        self.assertIn("Data Cleaning", all_plan_text)
        self.assertIn("Feature Engineering", all_plan_text)

        # Validation checks must exist
        self.assertGreater(len(advice["validation_checks"]), 0)
        self.assertTrue(any("schema" in check.lower() for check in advice["validation_checks"]))

        # Rollback and prevention must exist
        self.assertTrue(len(advice["rollback_plan"]) > 0)
        self.assertGreater(len(advice["prevention"]), 0)

    def test_14_advisor_application_node_low_severity(self):
        """
        Verify advice for the final Application node shows Low severity
        (sink node: 0 downstream components depend on it).
        """
        comps = DatabaseManager.get_all_components()
        app_comp = next((c for c in comps if c["component_name"] == "Application"), None)
        self.assertIsNotNone(app_comp, "Application component not found.")

        impact = GraphBuilder.perform_impact_analysis(app_comp["component_id"])
        whatif = GraphBuilder.run_what_if_simulation(app_comp["component_id"])

        advice = build_change_advice(
            impact=impact,
            whatif=whatif,
            change_type="API contract change",
            change_description="Updated frontend color palette and CRM retention alert cards."
        )

        # Must be Low severity
        self.assertEqual(advice["severity"], "Low")
        self.assertEqual(advice["impact_summary"]["total_affected_count"], 0)
        self.assertEqual(len(advice["action_plan"]), 1)
        self.assertIn(app_comp["component_name"], advice["action_plan"][0])

    def test_15_change_advice_api_endpoint(self):
        """Verify POST /api/change-advice responds with 200 and expected schema."""
        comps = DatabaseManager.get_all_components()
        model_comp = next((c for c in comps if c["component_name"] == "ML Model"), None)
        self.assertIsNotNone(model_comp)

        payload = {
            "component_id": model_comp["component_id"],
            "change_type": "Model retrained",
            "change_description": "Retrained Random Forest on latest month data; updated max_depth parameter."
        }

        resp = self.client.post("/api/change-advice", json=payload)
        self.assertEqual(resp.status_code, 200)

        data = resp.get_json()
        self.assertEqual(data["status"], "success")
        self.assertIn("severity", data)
        self.assertIn(data["severity"], ["Low", "Medium", "High", "Critical"])
        self.assertIn("severity_reason", data)
        self.assertIn("silent_failures", data)
        self.assertIsInstance(data["silent_failures"], list)
        self.assertIn("action_plan", data)
        self.assertIsInstance(data["action_plan"], list)
        self.assertIn("validation_checks", data)
        self.assertIsInstance(data["validation_checks"], list)
        self.assertIn("rollback_plan", data)
        self.assertIn("prevention", data)
        self.assertIsInstance(data["prevention"], list)

        # Invalid component_id handling
        bad_resp = self.client.post("/api/change-advice", json={"component_id": 999999})
        self.assertEqual(bad_resp.status_code, 404)

        # Missing component_id handling
        missing_resp = self.client.post("/api/change-advice", json={})
        self.assertEqual(missing_resp.status_code, 400)

    # =========================================================================
    # 7. Final Implementation Requirements - 8 Comprehensive Scenarios
    # =========================================================================

    def test_16_scenario_1_pipeline_creation(self):
        """Scenario 1: Pipeline Creation - create dataset, create pipeline, add stages, save version."""
        # 1. Register a new dataset
        ds_id = DatabaseManager.insert_dataset(
            dataset_name="Scenario 1 Churn Dataset",
            file_name="churn_alpha.csv",
            file_path="uploads/churn_alpha.csv",
            row_count=5000,
            column_count=18,
            column_names=["customerID", "gender", "tenure", "MonthlyCharges", "Churn"],
            summary_stats={"row_count": 5000, "column_count": 18}
        )
        self.assertIsNotNone(ds_id)

        # 2. Create pipeline associated with dataset
        pipe_id = DatabaseManager.create_pipeline(
            pipeline_name="Scenario 1 Churn Pipeline",
            dataset_id=ds_id,
            description="End-to-end churn tracking pipeline for Scenario 1"
        )
        self.assertIsNotNone(pipe_id)

        # 3. Add components to this pipeline
        c1 = DatabaseManager.add_component("Raw Churn Ingest", "Dataset", "Raw batch file", pipeline_id=pipe_id)
        c2 = DatabaseManager.add_component("Churn Imputation", "Data Cleaning", "Fill missing total charges", pipeline_id=pipe_id)
        c3 = DatabaseManager.add_component("Tenure Encoding", "Feature Engineering", "One-hot encode tenure", pipeline_id=pipe_id)
        c4 = DatabaseManager.add_component("Churn Classifier", "ML Model", "Gradient boosted trees", pipeline_id=pipe_id)

        # 4. Add dependencies
        d1 = DatabaseManager.add_dependency(c1, c2, "Raw data to cleaner", pipeline_id=pipe_id)
        d2 = DatabaseManager.add_dependency(c2, c3, "Clean data to features", pipeline_id=pipe_id)
        d3 = DatabaseManager.add_dependency(c3, c4, "Features to model", pipeline_id=pipe_id)

        # 5. Snapshot original v1
        snap_v1 = DatabaseManager.save_pipeline_version(
            pipe_id,
            change_notes="Initial baseline pipeline v1 created"
        )
        self.assertEqual(snap_v1["version_number"], 1)

        # 6. Verify persistence
        pipe = DatabaseManager.get_pipeline_by_id(pipe_id)
        self.assertEqual(pipe["pipeline_name"], "Scenario 1 Churn Pipeline")
        self.assertEqual(pipe["current_version"], 1)

        comps = DatabaseManager.get_pipeline_components(pipe_id)
        self.assertEqual(len(comps), 4)

        deps = DatabaseManager.get_pipeline_dependencies(pipe_id)
        self.assertEqual(len(deps), 3)

    def test_17_scenario_2_multiple_pipelines_isolation(self):
        """Scenario 2: Multiple Pipelines Isolation - Churn vs Sales remain strictly separated."""
        # Create Churn Dataset & Pipeline
        ds_churn = DatabaseManager.insert_dataset("Customer Churn Set", "churn.csv", "uploads/churn.csv", 1000, 10, ["id", "churn"])
        pipe_churn = DatabaseManager.create_pipeline("Customer Churn Flow", ds_churn, "Churn pipeline")
        cc1 = DatabaseManager.add_component("Churn Dataset", "Dataset", pipeline_id=pipe_churn)
        cc2 = DatabaseManager.add_component("Churn Cleaning", "Data Cleaning", pipeline_id=pipe_churn)
        cc3 = DatabaseManager.add_component("Churn Model", "ML Model", pipeline_id=pipe_churn)
        DatabaseManager.add_dependency(cc1, cc2, "Ingest", pipeline_id=pipe_churn)
        DatabaseManager.add_dependency(cc2, cc3, "Train", pipeline_id=pipe_churn)

        # Create Sales Dataset & Pipeline
        ds_sales = DatabaseManager.insert_dataset("Sales Orders Set", "sales.csv", "uploads/sales.csv", 2000, 12, ["order_id", "revenue"])
        pipe_sales = DatabaseManager.create_pipeline("Sales Forecasting Flow", ds_sales, "Sales pipeline")
        sc1 = DatabaseManager.add_component("Sales Dataset", "Dataset", pipeline_id=pipe_sales)
        sc2 = DatabaseManager.add_component("Sales Feature Gen", "Feature Engineering", pipeline_id=pipe_sales)
        sc3 = DatabaseManager.add_component("Forecasting Model", "ML Model", pipeline_id=pipe_sales)
        DatabaseManager.add_dependency(sc1, sc2, "Featurize", pipeline_id=pipe_sales)
        DatabaseManager.add_dependency(sc2, sc3, "Forecast", pipeline_id=pipe_sales)

        # Verify Isolation
        churn_comps = DatabaseManager.get_pipeline_components(pipe_churn)
        churn_names = {c["component_name"] for c in churn_comps}
        self.assertEqual(churn_names, {"Churn Dataset", "Churn Cleaning", "Churn Model"})

        sales_comps = DatabaseManager.get_pipeline_components(pipe_sales)
        sales_names = {c["component_name"] for c in sales_comps}
        self.assertEqual(sales_names, {"Sales Dataset", "Sales Feature Gen", "Forecasting Model"})

        # Zero intersection
        self.assertEqual(len(churn_names.intersection(sales_names)), 0)

        # Graph builder filtered by pipeline returns only that pipeline's nodes
        churn_graph = GraphBuilder.get_graph_data(pipeline_id=pipe_churn)
        self.assertEqual(churn_graph["stats"]["total_nodes"], 3)
        self.assertEqual(churn_graph["stats"]["total_edges"], 2)

    def test_18_scenario_3_component_change_reachability(self):
        """Scenario 3: Component Change - Feature Engineering change identifies direct & indirect dependents."""
        # Create pipeline: Dataset -> Cleaning -> Features -> Scaling -> Model -> API -> App
        ds_id = DatabaseManager.insert_dataset("Reachability Set", "r.csv", "uploads/r.csv", 100, 5, ["a", "b"])
        pid = DatabaseManager.create_pipeline("Reachability Flow", ds_id)
        c_data = DatabaseManager.add_component("R_Dataset", "Dataset", pipeline_id=pid)
        c_clean = DatabaseManager.add_component("R_Cleaning", "Data Cleaning", pipeline_id=pid)
        c_feat = DatabaseManager.add_component("R_Feature_Engineering", "Feature Engineering", pipeline_id=pid)
        c_scale = DatabaseManager.add_component("R_Feature_Scaling", "Feature Engineering", pipeline_id=pid)
        c_model = DatabaseManager.add_component("R_ML_Model", "ML Model", pipeline_id=pid)
        c_api = DatabaseManager.add_component("R_Prediction_API", "API", pipeline_id=pid)
        c_app = DatabaseManager.add_component("R_Application", "Application", pipeline_id=pid)

        DatabaseManager.add_dependency(c_data, c_clean, "1", pipeline_id=pid)
        DatabaseManager.add_dependency(c_clean, c_feat, "2", pipeline_id=pid)
        DatabaseManager.add_dependency(c_feat, c_scale, "3", pipeline_id=pid)
        DatabaseManager.add_dependency(c_scale, c_model, "4", pipeline_id=pid)
        DatabaseManager.add_dependency(c_model, c_api, "5", pipeline_id=pid)
        DatabaseManager.add_dependency(c_api, c_app, "6", pipeline_id=pid)

        # Run impact analysis on R_Feature_Engineering
        impact = GraphBuilder.perform_impact_analysis(c_feat, change_type="New or removed features", pipeline_id=pid)
        self.assertIsNotNone(impact)

        # Direct (depth 1): R_Feature_Scaling
        direct_names = [c["name"] for c in impact["directly_affected"]]
        self.assertEqual(direct_names, ["R_Feature_Scaling"])

        # Indirect (depth >= 2): R_ML_Model, R_Prediction_API, R_Application
        indirect_names = [c["name"] for c in impact["indirectly_affected"]]
        self.assertIn("R_ML_Model", indirect_names)
        self.assertIn("R_Prediction_API", indirect_names)
        self.assertIn("R_Application", indirect_names)

        # Unaffected: R_Dataset, R_Cleaning
        unaffected_names = [c["name"] for c in impact["unaffected"]]
        self.assertIn("R_Dataset", unaffected_names)
        self.assertIn("R_Cleaning", unaffected_names)

        # Verify the 5 structured explanations exist on every affected component
        for comp in impact["directly_affected"] + impact["indirectly_affected"]:
            self.assertTrue(len(comp["why_affected"]) > 0)
            self.assertTrue(len(comp["connecting_dependency"]) > 0)
            self.assertTrue(len(comp["what_could_go_wrong"]) > 0)
            self.assertTrue(len(comp["what_should_be_checked"]) > 0)
            self.assertTrue(len(comp["recommended_action"]) > 0)

        # Reachability disclaimer must be explicit
        self.assertIn("does not prove", impact["disclaimer"].lower())

    def test_19_scenario_4_pipeline_comparison(self):
        """Scenario 4: Pipeline Comparison - v1 vs v2 with added Feature Scaling clearly diffed."""
        ds_id = DatabaseManager.insert_dataset("Diff Test Set", "d.csv", "uploads/d.csv", 100, 5, ["x", "y"])
        pid = DatabaseManager.create_pipeline("Diff Flow", ds_id)

        # v1: Dataset -> Cleaning -> Features -> Model -> API
        v1_comps = [
            {"name": "D_Dataset", "type": "Dataset"},
            {"name": "D_Cleaning", "type": "Data Cleaning"},
            {"name": "D_Features", "type": "Feature Engineering"},
            {"name": "D_Model", "type": "ML Model"},
            {"name": "D_API", "type": "API"}
        ]
        v1_deps = [
            {"source_name": "D_Dataset", "destination_name": "D_Cleaning"},
            {"source_name": "D_Cleaning", "destination_name": "D_Features"},
            {"source_name": "D_Features", "destination_name": "D_Model"},
            {"source_name": "D_Model", "destination_name": "D_API"}
        ]
        snap_v1 = DatabaseManager.save_pipeline_version(pid, v1_comps, v1_deps, "Baseline v1")
        self.assertEqual(snap_v1["version_number"], 1)

        # v2: Insert Feature Scaling between Features and Model
        v2_comps = [
            {"name": "D_Dataset", "type": "Dataset"},
            {"name": "D_Cleaning", "type": "Data Cleaning"},
            {"name": "D_Features", "type": "Feature Engineering"},
            {"name": "D_Feature_Scaling", "type": "Feature Engineering"},
            {"name": "D_Model", "type": "ML Model"},
            {"name": "D_API", "type": "API"}
        ]
        v2_deps = [
            {"source_name": "D_Dataset", "destination_name": "D_Cleaning"},
            {"source_name": "D_Cleaning", "destination_name": "D_Features"},
            {"source_name": "D_Features", "destination_name": "D_Feature_Scaling"},
            {"source_name": "D_Feature_Scaling", "destination_name": "D_Model"},
            {"source_name": "D_Model", "destination_name": "D_API"}
        ]
        snap_v2 = DatabaseManager.save_pipeline_version(pid, v2_comps, v2_deps, "Added Feature Scaling v2")
        self.assertEqual(snap_v2["version_number"], 2)

        # Compare v1 vs v2
        diff = DatabaseManager.compare_pipeline_versions(pid, 1, 2)
        self.assertEqual(diff["status"], "success")

        # Added components: D_Feature_Scaling
        added_comp_names = [c["name"] for c in diff["diff"]["components"]["added"]]
        self.assertEqual(added_comp_names, ["D_Feature_Scaling"])

        # Removed components: None
        self.assertEqual(len(diff["diff"]["components"]["removed"]), 0)

        # Unchanged components: 5
        unchanged_names = [c["name"] for c in diff["diff"]["components"]["unchanged"]]
        self.assertEqual(set(unchanged_names), {"D_Dataset", "D_Cleaning", "D_Features", "D_Model", "D_API"})

        # Added dependencies: Features -> Scaling, Scaling -> Model
        added_deps = [(d["source_name"], d["destination_name"]) for d in diff["diff"]["dependencies"]["added"]]
        self.assertIn(("D_Features", "D_Feature_Scaling"), added_deps)
        self.assertIn(("D_Feature_Scaling", "D_Model"), added_deps)

        # Removed dependencies: Features -> Model
        removed_deps = [(d["source_name"], d["destination_name"]) for d in diff["diff"]["dependencies"]["removed"]]
        self.assertIn(("D_Features", "D_Model"), removed_deps)

    def test_20_scenario_5_component_removal_impact(self):
        """Scenario 5: Component Removal - removing stage identifies broken downstream & retains v1 snapshot."""
        ds_id = DatabaseManager.insert_dataset("Removal Set", "rem.csv", "uploads/rem.csv", 100, 3, ["a"])
        pid = DatabaseManager.create_pipeline("Removal Flow", ds_id)
        c1 = DatabaseManager.add_component("Rem_Dataset", "Dataset", pipeline_id=pid)
        c2 = DatabaseManager.add_component("Rem_Cleaning", "Data Cleaning", pipeline_id=pid)
        c3 = DatabaseManager.add_component("Rem_Model", "ML Model", pipeline_id=pid)
        DatabaseManager.add_dependency(c1, c2, "Step 1", pipeline_id=pid)
        DatabaseManager.add_dependency(c2, c3, "Step 2", pipeline_id=pid)

        # Save v1
        snap_v1 = DatabaseManager.save_pipeline_version(pid, change_notes="Initial v1 before removal")
        self.assertEqual(snap_v1["version_number"], 1)

        # Simulate component removal of c2
        sim = GraphBuilder.run_extended_what_if({
            "action": "component_removal",
            "component_id": c2
        }, pipeline_id=pid)
        self.assertEqual(sim["action_applied"], "component_removal")
        broken_names = [b["name"] for b in sim["downstream_broken_components"]]
        self.assertIn("Rem_Model", broken_names)

        # Verify that v1 snapshot is preserved and immutable
        v1_data = DatabaseManager.get_pipeline_version(pid, 1)
        self.assertIsNotNone(v1_data)
        self.assertEqual(len(v1_data["components"]), 3)
        self.assertEqual(len(v1_data["dependencies"]), 2)

    def test_21_scenario_6_change_recommendations_action_plan(self):
        """Scenario 6: Intelligent Change Recommendations - specific advice for ML Model & API + ordered plan."""
        comps = DatabaseManager.get_all_components()
        fe_comp = next((c for c in comps if c["component_name"] == "Feature Engineering"), None)
        self.assertIsNotNone(fe_comp)

        impact = GraphBuilder.perform_impact_analysis(fe_comp["component_id"], change_type="New or removed features")
        advice = build_change_advice(
            impact=impact,
            change_type="New or removed features",
            change_description="Added customer tenure category and removed an old feature."
        )

        # Action plan must have ordered steps 1..N
        prioritized = advice["prioritized_action_plan"]
        self.assertGreaterEqual(len(prioritized), 4)
        priorities = [item["priority"] for item in prioritized]
        self.assertEqual(priorities, list(range(1, len(priorities) + 1)))

        # Detailed affected components must cover ML Model and API
        affected_types = {c["type"] for c in advice["detailed_affected_components"]}
        self.assertIn("ML Model", affected_types)
        self.assertIn("API", affected_types)

        # Model advice must mention feature alignment / validation
        all_actions_text = " ".join([item["action"] + " " + item.get("detail", "") for item in prioritized])
        self.assertTrue("feature" in all_actions_text.lower() or "model" in all_actions_text.lower())

        # Advisory only disclaimer
        self.assertTrue(len(advice["disclaimer"]) > 0)

    def test_22_scenario_7_what_if_in_memory_simulation(self):
        """Scenario 7: What-If Simulation - strictly in-memory without altering database."""
        comps_before = DatabaseManager.get_all_components()
        deps_before = DatabaseManager.get_all_dependencies()
        initial_comp_count = len(comps_before)
        initial_dep_count = len(deps_before)

        # Run multiple what-if simulations
        target_cid = comps_before[1]["component_id"]
        sim1 = GraphBuilder.run_extended_what_if({
            "action": "component_failure",
            "component_id": target_cid
        })
        self.assertEqual(sim1["action_applied"], "component_failure")

        sim2 = GraphBuilder.run_extended_what_if({
            "action": "dependency_addition",
            "source_id": comps_before[0]["component_id"],
            "destination_id": comps_before[-1]["component_id"]
        })
        self.assertEqual(sim2["action_applied"], "dependency_addition")

        # Verify DB counts are completely unchanged
        comps_after = DatabaseManager.get_all_components()
        deps_after = DatabaseManager.get_all_dependencies()
        self.assertEqual(len(comps_after), initial_comp_count, "Database components altered during simulation!")
        self.assertEqual(len(deps_after), initial_dep_count, "Database dependencies altered during simulation!")

    def test_23_scenario_8_discrete_math_features_preserved(self):
        """Scenario 8: Discrete Mathematics Features - relations, graphs, BFS/DFS, Warshall, Kahn, cycles, sets."""
        # 1. Warshall Transitive Closure R*
        warshall = GraphBuilder.compute_transitive_closure_warshall(track_intermediate=False)
        self.assertIn("closure_matrix", warshall)
        self.assertIn("new_transitive_edges", warshall)

        # 2. Kahn's Algorithm & Topological Sort
        topo = GraphBuilder.topological_sort_pipeline()
        self.assertTrue(topo["success"])
        self.assertGreaterEqual(len(topo["order"]), 7)

        # 3. Cycle Detection
        cycles = GraphBuilder.detect_pipeline_cycles()
        self.assertFalse(cycles["has_cycle"])

        # 4. Relations Analysis (irreflexive, asymmetric, transitive closure)
        rel = GraphBuilder.analyze_relation_properties()
        self.assertIn("properties", rel)
        irreflexive_prop = next(p for p in rel["properties"] if p["property"] == "Irreflexive")
        self.assertTrue(irreflexive_prop["holds"])

        # 5. Set Operations on Lineage Subsets
        sets = GraphBuilder.analyze_set_operations()
        self.assertIn("base_sets", sets)
        self.assertIn("operations", sets)
        op_names = [op.get("operation", "") for op in sets["operations"]]
        self.assertTrue(any("∪" in name or "union" in name.lower() for name in op_names))

    def test_24_exact_three_sample_pipelines_and_comparison(self):
        """Strict requirement: exactly 3 sample pipelines, before/after versions, and diff comparison."""
        DatabaseManager.seed_exact_demo_data(reset=True)
        pipelines = DatabaseManager.get_all_pipelines()
        self.assertEqual(len(pipelines), 3, "Must have strictly 3 sample pipelines maximum!")

        p_names = {p["pipeline_name"]: p for p in pipelines}
        self.assertIn("Customer Churn Pipeline", p_names)
        self.assertIn("Sales Forecasting Pipeline", p_names)
        self.assertIn("IoT Sensor Pipeline", p_names)

        # Sample 1: Customer Churn (v1 & v2)
        p1 = p_names["Customer Churn Pipeline"]
        vers1 = DatabaseManager.get_pipeline_versions(p1["pipeline_id"])
        self.assertEqual(len(vers1), 2)
        comp1 = DatabaseManager.compare_pipeline_versions(p1["pipeline_id"], 1, 2)
        added1 = [c["name"] for c in comp1["diff"]["added_components"]]
        self.assertIn("Feature Scaling", added1)

        # Sample 2: Sales Forecasting (v1 & v2)
        p2 = p_names["Sales Forecasting Pipeline"]
        vers2 = DatabaseManager.get_pipeline_versions(p2["pipeline_id"])
        self.assertEqual(len(vers2), 2)
        comp2 = DatabaseManager.compare_pipeline_versions(p2["pipeline_id"], 1, 2)
        added2 = [c["name"] for c in comp2["diff"]["added_components"]]
        self.assertIn("Forecast API", added2)

        # Sample 3: IoT Sensor Pipeline (v1 only)
        p3 = p_names["IoT Sensor Pipeline"]
        vers3 = DatabaseManager.get_pipeline_versions(p3["pipeline_id"])
        self.assertEqual(len(vers3), 1, "IoT Sensor Pipeline must have exactly one version (no v2)")


if __name__ == "__main__":
    unittest.main(verbosity=2)
