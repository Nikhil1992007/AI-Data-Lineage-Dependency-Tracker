# AI Data Lineage & Dependency Tracker

A full-stack Flask application modeling data and machine learning pipelines as directed graphs $G = (V, E)$ to track dataset-to-application lineage, version pipeline evolutions, compare before/after snapshots, analyze downstream impact, and generate engineering change recommendations.

---

## 1. Discrete Mathematics Mappings

| Mathematical Concept | Pipeline Implementation | Formal Definition |
| :--- | :--- | :--- |
| **Set Theory ($V$)** | Pipeline Components | $V = D \cup P \cup M \cup A$ (Datasets, Cleaning, Feature Engineering, Models, APIs, Apps) |
| **Binary Relation ($R$)** | Direct Dependencies | $(u, v) \in R \subseteq V \times V \iff \text{"Stage } v \text{ depends on stage } u\text{"}$ |
| **Transitive Closure ($R^*$)** | Impact Radius / Reachability | $u R^* v \iff \exists \text{ path from } u \text{ to } v$ (**Warshall's Algorithm**) |
| **Topological Sort** | Pipeline Execution Order | Linear ordering $\pi$ where $(u, v) \in R \implies \pi(u) < \pi(v)$ (**Kahn's Algorithm**) |
| **Cycle Detection** | Circular Dependency Check | Directed cycle finding using **3-Color DFS** (White=Unvisited, Gray=Visiting, Black=Done) |

### Relation Properties of $R$
- **Irreflexive**: $\forall v \in V, (v, v) \notin R$ (a component cannot depend on itself).
- **Asymmetric / Antisymmetric**: $(u, v) \in R \implies (v, u) \notin R$ (valid pipelines are DAGs).
- **Non-Transitive directly**: Direct dependencies capture single-hop links; multi-hop reachability is computed via $R^*$.

---

## 2. Quick Setup & Run

### Prerequisites
- Python 3.10+
- SQLite (built-in default; MySQL optional via `USE_MYSQL=true`)

### Installation & Launch
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the Flask application (starts on http://127.0.0.1:5000)
python app.py

# 3. Run automated tests
python -m pytest tests/
```

> **Note on `ibm.pkl`**: Place an optional pre-trained model file at `models/ibm.pkl` (see [models/README.md](models/README.md)). If absent, all dataset, pipeline, graph, and impact analysis features continue to operate normally.

---

## 3. Core Application Features

1. **Dashboard (`/`)**: Clean KPI summary (Datasets, Pipelines, Components, Changes Requiring Review), quick actions, and recent change activity.
2. **Datasets (`/datasets`)**: Upload CSV datasets, inspect schema/previews, upgrade to new dataset versions (with automatic schema diff, downstream impact detection, and recommended actions), and jump directly to a pipeline graph.
3. **Pipelines & Version Comparison (`/pipelines`)**: Independent per-dataset pipelines, interactive Cytoscape graph editor (Start from Scratch or Generate Basic Template), immutable version snapshots (`v1`, `v2`, ...), and side-by-side **Compare Pipelines** view highlighting added (green), removed (red), modified (yellow), and unchanged (grey) stages.
4. **Change & Impact Analysis Studio (`/impact`)**: Select any component and change type to identify directly affected vs. indirectly affected vs. unaffected components, view a tailored **ML Change Advisor** action plan and validation checklist, and run non-destructive **What-If Simulations** (failure, removal, change, dependency add/remove).
5. **Change History (`/history`)**: Audit log of recorded component changes and review status updates.
6. **Interactive Graph (`/graph`) & Algorithms Lab (`/algorithms`)**: Pipeline-scoped Cytoscape DAG visualization with zoom/pan controls and step-by-step Warshall, Kahn's Topological Sort, 3-Color DFS Cycle Detection, and Set Operations demonstrations.
