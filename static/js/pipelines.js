/**
 * Pipelines Management & Interactive Editor JavaScript
 * AI Data Lineage & Dependency Tracker
 */

"use strict";

let editorCy = null;
let currentPipelineId = null;
let editorNodes = [];
let editorEdges = [];
let selectedElement = null;
let allPipelines = [];

document.addEventListener("DOMContentLoaded", () => {
    initEditorCytoscape();

    // Check URL parameters for direct view/edit/compare
    const urlParams = new URLSearchParams(window.location.search);
    const pipeId = urlParams.get("id");
    const mode = urlParams.get("mode");
    const dsId = urlParams.get("dataset_id");

    if (pipeId) {
        if (mode === "edit" || mode === "view") {
            loadPipelineIntoEditor(parseInt(pipeId), mode === "edit");
        } else if (mode === "compare") {
            openCompareForPipeline(parseInt(pipeId));
        }
    } else if (mode === "create") {
        startNewPipeline(dsId);
    } else if (mode === "compare") {
        switchTab("compareTabBtn");
    }
});

function switchTab(tabBtnId) {
    const btn = document.getElementById(tabBtnId);
    if (btn) {
        const tab = new bootstrap.Tab(btn);
        tab.show();
    }
}

// ============================================================
// Cytoscape Canvas Initialization & Layout Engine
// ============================================================
function initEditorCytoscape() {
    const container = document.getElementById("editorCy");
    if (!container) return;

    editorCy = cytoscape({
        container: container,
        elements: [],
        wheelSensitivity: 0.15,
        minZoom: 0.2,
        maxZoom: 3.0,
        boxSelectionEnabled: false,
        style: [
            {
                selector: "node",
                style: {
                    "shape": "round-rectangle",
                    "width": 180,
                    "height": 54,
                    "corner-radius": 8,
                    "label": "data(name)",
                    "text-valign": "center",
                    "text-halign": "center",
                    "text-wrap": "wrap",
                    "text-max-width": 155,
                    "font-size": "11px",
                    "font-weight": "600",
                    "font-family": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
                    "color": "#ffffff",
                    "background-color": "#2563eb",
                    "border-width": 2,
                    "border-color": "#ffffff",
                    "shadow-blur": 6,
                    "shadow-color": "rgba(0,0,0,0.12)",
                    "shadow-offset-y": 2
                }
            },
            {
                selector: "node[type = 'Dataset']",
                style: { "background-color": "#0284c7", "border-color": "#0369a1" }
            },
            {
                selector: "node[type = 'Data Cleaning']",
                style: { "background-color": "#d97706", "border-color": "#b45309" }
            },
            {
                selector: "node[type = 'Feature Engineering']",
                style: { "background-color": "#7c3aed", "border-color": "#6d28d9" }
            },
            {
                selector: "node[type = 'Processed Dataset']",
                style: { "background-color": "#0d9488", "border-color": "#0f766e" }
            },
            {
                selector: "node[type = 'ML Model']",
                style: { "background-color": "#2563eb", "border-color": "#1d4ed8" }
            },
            {
                selector: "node[type = 'API']",
                style: { "background-color": "#db2777", "border-color": "#be185d" }
            },
            {
                selector: "node[type = 'Application']",
                style: { "background-color": "#059669", "border-color": "#047857" }
            },
            {
                selector: "node:selected",
                style: {
                    "border-width": 4,
                    "border-color": "#facc15",
                    "shadow-color": "#facc15",
                    "shadow-blur": 16
                }
            },
            {
                selector: "edge",
                style: {
                    "width": 2.5,
                    "line-color": "#94a3b8",
                    "target-arrow-color": "#94a3b8",
                    "target-arrow-shape": "triangle",
                    "curve-style": "bezier",
                    "arrow-scale": 1.2
                }
            },
            {
                selector: "edge:selected",
                style: {
                    "width": 4,
                    "line-color": "#2563eb",
                    "target-arrow-color": "#2563eb"
                }
            }
        ]
    });

    editorCy.on("select", "node, edge", (evt) => {
        selectedElement = evt.target;
        const btnDel = document.getElementById("btnDeleteSelected");
        if (btnDel) btnDel.disabled = false;
    });

    editorCy.on("unselect", "node, edge", () => {
        selectedElement = null;
        const btnDel = document.getElementById("btnDeleteSelected");
        if (btnDel) btnDel.disabled = true;
    });
}

/**
 * Universal layout runner: Left-to-Right DAG alignment with collision avoidance
 */
function runGraphLayout(cyInstance, direction = "LR") {
    if (!cyInstance || cyInstance.elements().length === 0) return;

    let dagreSuccess = false;
    try {
        const layout = cyInstance.layout({
            name: "dagre",
            rankDir: direction,
            nodeSep: 65,
            rankSep: 110,
            padding: 40,
            animate: true,
            animationDuration: 250,
            fit: true
        });
        if (layout && typeof layout.run === "function") {
            layout.run();
            dagreSuccess = true;
        }
    } catch (e) {
        dagreSuccess = false;
    }

    if (!dagreSuccess) {
        runTopologicalLayout(cyInstance, direction);
    }
}

/**
 * Custom Topological BFS DAG layout guaranteeing zero node overlap and clean LR flow
 */
function runTopologicalLayout(cyInstance, direction = "LR") {
    const nodes = cyInstance.nodes();
    if (nodes.length === 0) return;

    const inDegree = {};
    const adj = {};
    nodes.forEach(n => {
        inDegree[n.id()] = 0;
        adj[n.id()] = [];
    });

    cyInstance.edges().forEach(e => {
        const src = e.source().id();
        const dst = e.target().id();
        if (adj[src]) adj[src].push(dst);
        if (inDegree[dst] !== undefined) inDegree[dst] += 1;
    });

    const rank = {};
    nodes.forEach(n => { rank[n.id()] = 0; });

    const queue = nodes.filter(n => inDegree[n.id()] === 0).map(n => n.id());
    if (queue.length === 0 && nodes.length > 0) {
        queue.push(nodes[0].id());
    }

    const visited = new Set();
    while (queue.length > 0) {
        const u = queue.shift();
        visited.add(u);
        const neighbors = adj[u] || [];
        neighbors.forEach(v => {
            rank[v] = Math.max(rank[v] || 0, (rank[u] || 0) + 1);
            if (!visited.has(v)) {
                queue.push(v);
            }
        });
    }

    nodes.forEach(n => {
        if (!visited.has(n.id())) {
            rank[n.id()] = 0;
        }
    });

    const ranks = {};
    nodes.forEach(n => {
        const r = rank[n.id()] || 0;
        if (!ranks[r]) ranks[r] = [];
        ranks[r].push(n);
    });

    const rankKeys = Object.keys(ranks).map(Number).sort((a, b) => a - b);
    const startX = 60;
    const startY = 120;
    const colSpacing = 240;
    const rowSpacing = 95;

    cyInstance.batch(() => {
        rankKeys.forEach(r => {
            const rankNodes = ranks[r];
            const count = rankNodes.length;
            rankNodes.forEach((node, idx) => {
                const yOffset = (idx - (count - 1) / 2) * rowSpacing;
                if (direction === "LR") {
                    node.position({
                        x: startX + r * colSpacing,
                        y: startY + yOffset
                    });
                } else {
                    node.position({
                        x: startX + yOffset,
                        y: startY + r * colSpacing
                    });
                }
            });
        });
    });

    cyInstance.fit(undefined, 40);
}

function refreshEditorLayout() {
    if (!editorCy) return;
    runGraphLayout(editorCy, "LR");
    updateEditorStats();
}

function updateEditorStats() {
    if (!editorCy) return;
    const n = editorCy.nodes().length;
    const e = editorCy.edges().length;
    const badge = document.getElementById("editorStatsBadge");
    if (badge) badge.textContent = `${n} nodes, ${e} dependencies`;
}

// ============================================================
// Editor Navigation Toolbar Controls
// ============================================================
function editorZoomIn() {
    if (!editorCy) return;
    editorCy.zoom({
        level: editorCy.zoom() * 1.25,
        renderedPosition: { x: editorCy.width() / 2, y: editorCy.height() / 2 }
    });
}

function editorZoomOut() {
    if (!editorCy) return;
    editorCy.zoom({
        level: editorCy.zoom() * 0.8,
        renderedPosition: { x: editorCy.width() / 2, y: editorCy.height() / 2 }
    });
}

function editorFit() {
    if (!editorCy) return;
    editorCy.fit(undefined, 40);
}

function editorReset() {
    if (!editorCy) return;
    editorCy.zoom(1.0);
    editorCy.center();
}

function editorCenter() {
    if (!editorCy) return;
    editorCy.center();
}

function editorAutoLayout() {
    if (!editorCy) return;
    runGraphLayout(editorCy, "LR");
    showToast("Arranged pipeline in Left-to-Right DAG flow.", "info");
}

function toggleEditorFullscreen() {
    const card = document.getElementById("editorCardContainer");
    if (!card) return;
    card.classList.toggle("graph-card-fullscreen");
    const isFull = card.classList.contains("graph-card-fullscreen");
    const icon = document.getElementById("editorFullscreenIcon");
    if (icon) {
        icon.className = isFull ? "fa-solid fa-minimize" : "fa-solid fa-maximize";
    }
    setTimeout(() => {
        if (editorCy) {
            editorCy.resize();
            editorCy.fit(undefined, 40);
        }
    }, 150);
}

// ============================================================
// Pipeline Creation & Option A/B Chooser
// ============================================================
function startNewPipeline(presetDatasetId) {
    currentPipelineId = null;
    selectedElement = null;

    document.getElementById("editorPipelineName").value = "";
    document.getElementById("editorPipelineDesc").value = "";
    document.getElementById("newPipelineChooser").classList.remove("d-none");

    if (presetDatasetId) {
        document.getElementById("editorDatasetSelect").value = presetDatasetId;
        onEditorDatasetChange();
    }

    if (editorCy) {
        editorCy.elements().remove();
        updateEditorStats();
    }

    switchTab("editorTabBtn");
}

function onEditorDatasetChange() {
    const sel = document.getElementById("editorDatasetSelect");
    const nameInput = document.getElementById("editorPipelineName");
    if (sel.selectedIndex > 0 && !nameInput.value) {
        const dsName = sel.options[sel.selectedIndex].getAttribute("data-name") || "Dataset";
        nameInput.value = `${dsName.replace("Dataset", "").trim()} Pipeline`;
    }
}

async function chooseEditorOption(optionType) {
    const dsSel = document.getElementById("editorDatasetSelect");
    const dsId = dsSel.value;
    const dsName = dsSel.selectedIndex > 0 ? dsSel.options[dsSel.selectedIndex].getAttribute("data-name") : "Raw Dataset";

    if (optionType === "scratch") {
        if (editorCy) editorCy.elements().remove();
        // Add root dataset node
        addNodeToCanvas(dsName, "Dataset", `Root data source for ${dsName}`);
        refreshEditorLayout();
        showToast("Started from scratch. Use 'Add Component' and 'Add Dependency' to build your pipeline.", "info");
    } else if (optionType === "template") {
        try {
            const res = await fetch(`/api/pipelines/template?dataset_name=${encodeURIComponent(dsName)}&dataset_id=${encodeURIComponent(dsId || '')}`);
            const data = await res.json();
            if (data.status === "success") {
                loadTemplateIntoCanvas(data.components, data.dependencies);
                showToast("Generated standard 7-stage pipeline template. You can now edit and save.", "success");
            }
        } catch (err) {
            showToast("Failed to load template: " + err.message, "danger");
        }
    }
}

function loadTemplateIntoCanvas(components, dependencies) {
    if (!editorCy) return;
    editorCy.elements().remove();

    const nameToId = {};
    components.forEach((c, idx) => {
        const id = `node_${c.temp_id || (idx + 1)}`;
        nameToId[c.component_name.toLowerCase()] = id;
        editorCy.add({
            group: "nodes",
            data: {
                id: id,
                name: c.component_name,
                type: c.component_type,
                description: c.description || "",
                owner: c.owner || "Data Science Team",
                status: c.status || "Active"
            }
        });
    });

    dependencies.forEach((d, idx) => {
        const sId = nameToId[d.source_name.toLowerCase()] || `node_${d.source_temp_id}`;
        const dId = nameToId[d.destination_name.toLowerCase()] || `node_${d.dest_temp_id}`;
        if (sId && dId && sId !== dId) {
            editorCy.add({
                group: "edges",
                data: {
                    id: `edge_${idx + 1}`,
                    source: sId,
                    target: dId,
                    description: d.description || ""
                }
            });
        }
    });

    refreshEditorLayout();
}

// ============================================================
// Load Existing Pipeline into Editor
// ============================================================
async function loadPipelineIntoEditor(pipelineId, editable = true) {
    currentPipelineId = pipelineId;
    selectedElement = null;

    try {
        const res = await fetch(`/api/pipelines/${pipelineId}`);
        const data = await res.json();
        if (data.status !== "success") {
            showToast(data.message || "Failed to load pipeline", "danger");
            return;
        }

        const pipe = data.pipeline;
        document.getElementById("newPipelineChooser").classList.add("d-none");
        document.getElementById("editorDatasetSelect").value = pipe.dataset_id;
        document.getElementById("editorPipelineName").value = pipe.pipeline_name;
        document.getElementById("editorPipelineDesc").value = pipe.description || "";

        if (editorCy) {
            editorCy.elements().remove();

            const comps = data.components || [];
            const deps = data.dependencies || [];

            comps.forEach(c => {
                editorCy.add({
                    group: "nodes",
                    data: {
                        id: String(c.component_id),
                        component_id: c.component_id,
                        name: c.component_name,
                        type: c.component_type,
                        description: c.description || "",
                        owner: c.owner || "Data Science Team",
                        status: c.status || "Active"
                    }
                });
            });

            deps.forEach(d => {
                editorCy.add({
                    group: "edges",
                    data: {
                        id: `e_${d.dependency_id}`,
                        source: String(d.source_component_id),
                        target: String(d.destination_component_id),
                        description: d.description || ""
                    }
                });
            });

            refreshEditorLayout();
        }

        switchTab("editorTabBtn");
        showToast(`Loaded ${pipe.pipeline_name} (Version v${pipe.current_version}) into editor.`, "info");

    } catch (err) {
        showToast("Error loading pipeline: " + err.message, "danger");
    }
}

// ============================================================
// Editor Component & Dependency Actions
// ============================================================
function addNodeToCanvas(name, type, description) {
    if (!editorCy) return;
    const newId = `node_${Date.now()}`;
    editorCy.add({
        group: "nodes",
        data: {
            id: newId,
            name: name,
            type: type,
            description: description,
            owner: "Data Science Team",
            status: "Active"
        }
    });
    refreshEditorLayout();
}

function openAddComponentModal() {
    document.getElementById("modalCompName").value = "";
    document.getElementById("modalCompDesc").value = "";
    new bootstrap.Modal(document.getElementById("addComponentModal")).show();
}

function submitAddComponentModal() {
    const name = document.getElementById("modalCompName").value.trim();
    const type = document.getElementById("modalCompType").value;
    const desc = document.getElementById("modalCompDesc").value.trim();

    if (!name) {
        showToast("Component name is required.", "warning");
        return;
    }

    addNodeToCanvas(name, type, desc);
    bootstrap.Modal.getInstance(document.getElementById("addComponentModal")).hide();
    showToast(`Added component '${name}'.`, "success");
}

function openAddDependencyModal() {
    if (!editorCy || editorCy.nodes().length < 2) {
        showToast("You need at least 2 components on canvas to create a dependency.", "warning");
        return;
    }

    const srcSel = document.getElementById("modalDepSource");
    const dstSel = document.getElementById("modalDepDest");
    srcSel.innerHTML = "";
    dstSel.innerHTML = "";

    editorCy.nodes().forEach(n => {
        const id = n.id();
        const label = n.data("name");
        srcSel.innerHTML += `<option value="${id}">${label}</option>`;
        dstSel.innerHTML += `<option value="${id}">${label}</option>`;
    });

    if (dstSel.options.length > 1) {
        dstSel.selectedIndex = 1;
    }

    document.getElementById("modalDepDesc").value = "";
    new bootstrap.Modal(document.getElementById("addDependencyModal")).show();
}

function submitAddDependencyModal() {
    const src = document.getElementById("modalDepSource").value;
    const dst = document.getElementById("modalDepDest").value;
    const desc = document.getElementById("modalDepDesc").value.trim();

    if (src === dst) {
        showToast("Self-dependency is invalid: a component cannot depend on itself.", "warning");
        return;
    }

    // Check duplicate
    const existing = editorCy.edges().filter(e => e.data("source") === src && e.data("target") === dst);
    if (existing.length > 0) {
        showToast("This dependency already exists in the editor.", "warning");
        return;
    }

    editorCy.add({
        group: "edges",
        data: {
            id: `edge_${Date.now()}`,
            source: src,
            target: dst,
            description: desc
        }
    });

    bootstrap.Modal.getInstance(document.getElementById("addDependencyModal")).hide();
    refreshEditorLayout();
    showToast("Dependency established.", "success");
}

function deleteSelectedElement() {
    if (!selectedElement) return;
    const isNode = selectedElement.isNode();
    const label = isNode ? selectedElement.data("name") : "selected dependency";
    selectedElement.remove();
    selectedElement = null;
    document.getElementById("btnDeleteSelected").disabled = true;
    refreshEditorLayout();
    showToast(`Removed ${label}.`, "info");
}

function validateEditorGraph() {
    if (!editorCy) return;
    const nodes = editorCy.nodes();
    const edges = editorCy.edges();

    if (nodes.length === 0) {
        showToast("Pipeline is empty. Add components first.", "warning");
        return;
    }

    // Cycle check via simple DFS recursion stack
    const adj = {};
    nodes.forEach(n => adj[n.id()] = []);
    edges.forEach(e => {
        if (adj[e.data("source")]) {
            adj[e.data("source")].push(e.data("target"));
        }
    });

    const visited = {};
    const recStack = {};
    let hasCycle = false;

    function dfs(u) {
        visited[u] = true;
        recStack[u] = true;
        for (const v of adj[u] || []) {
            if (!visited[v]) {
                if (dfs(v)) return true;
            } else if (recStack[v]) {
                return true;
            }
        }
        recStack[u] = false;
        return false;
    }

    for (const n of nodes) {
        if (!visited[n.id()]) {
            if (dfs(n.id())) {
                hasCycle = true;
                break;
            }
        }
    }

    if (hasCycle) {
        showToast("Cycle detected! ML pipelines must be directed acyclic graphs (DAGs). Please remove circular arrows.", "danger");
    } else {
        showToast("Pipeline is valid DAG! No circular dependencies found.", "success");
    }
}

// ============================================================
// Save Pipeline Version
// ============================================================
function saveEditorPipeline() {
    if (!editorCy || editorCy.nodes().length === 0) {
        showToast("Cannot save empty pipeline. Add components first.", "warning");
        return;
    }

    document.getElementById("modalVersionNotes").value = currentPipelineId ? "Updated component transformations" : "Initial pipeline creation (v1)";
    new bootstrap.Modal(document.getElementById("saveVersionModal")).show();
}

async function confirmSaveVersion() {
    const notes = document.getElementById("modalVersionNotes").value.trim();
    const pipeName = document.getElementById("editorPipelineName").value.trim();
    const pipeDesc = document.getElementById("editorPipelineDesc").value.trim();
    const dsId = document.getElementById("editorDatasetSelect").value;

    if (!pipeName) {
        showToast("Pipeline name is required.", "warning");
        return;
    }

    // Extract current nodes & edges from canvas
    const comps = editorCy.nodes().map((n, idx) => ({
        temp_id: idx + 1,
        component_name: n.data("name"),
        component_type: n.data("type"),
        description: n.data("description") || "",
        owner: n.data("owner") || "Data Science Team",
        status: n.data("status") || "Active"
    }));

    const nodeLabelMap = {};
    editorCy.nodes().forEach(n => {
        nodeLabelMap[n.id()] = n.data("name");
    });

    const deps = editorCy.edges().map(e => ({
        source_name: nodeLabelMap[e.data("source")],
        destination_name: nodeLabelMap[e.data("target")],
        description: e.data("description") || ""
    }));

    try {
        let res, data;
        if (!currentPipelineId) {
            // New Pipeline POST
            res = await fetch("/api/pipelines", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    dataset_id: dsId,
                    pipeline_name: pipeName,
                    description: pipeDesc,
                    components: comps,
                    dependencies: deps,
                    notes: notes
                })
            });
            data = await res.json();
        } else {
            // Update Pipeline PUT
            res = await fetch(`/api/pipelines/${currentPipelineId}`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    pipeline_name: pipeName,
                    description: pipeDesc,
                    components: comps,
                    dependencies: deps,
                    notes: notes
                })
            });
            data = await res.json();
        }

        bootstrap.Modal.getInstance(document.getElementById("saveVersionModal")).hide();

        if (data.status === "success") {
            const verNum = data.version_result ? data.version_result.version_number : (data.version ? data.version.version_number : 1);
            showToast(`Saved version v${verNum} successfully!`, "success");
            setTimeout(() => window.location.reload(), 800);
        } else {
            showToast(data.message || "Failed to save pipeline.", "danger");
        }
    } catch (err) {
        showToast("Save error: " + err.message, "danger");
    }
}

// ============================================================
// Compare Pipeline Versions (Requirement 5)
// ============================================================
async function openCompareForPipeline(pipelineId) {
    const sel = document.getElementById("comparePipelineSelect");
    if (sel) {
        sel.value = pipelineId;
        await onComparePipelineChange();
    }
    switchTab("compareTabBtn");
}

async function onComparePipelineChange() {
    const sel = document.getElementById("comparePipelineSelect");
    const pid = sel.value;
    const vASel = document.getElementById("compareVersionA");
    const vBSel = document.getElementById("compareVersionB");

    vASel.innerHTML = "";
    vBSel.innerHTML = "";

    if (!pid) return;

    try {
        const res = await fetch(`/api/pipelines/${pid}/versions`);
        const data = await res.json();
        if (data.status === "success") {
            const vers = data.versions || [];
            if (vers.length === 0) {
                vASel.innerHTML = `<option value="">No versions recorded</option>`;
                vBSel.innerHTML = `<option value="">No versions recorded</option>`;
                return;
            }

            vers.forEach((v, idx) => {
                const optA = `<option value="${v.version_number}" ${idx === 1 || (vers.length === 1 && idx === 0) ? 'selected' : ''}>v${v.version_number} (${v.created_at ? v.created_at.substring(0, 16) : 'Snapshot'}) - ${escHtml(v.notes || '')}</option>`;
                const optB = `<option value="${v.version_number}" ${idx === 0 ? 'selected' : ''}>v${v.version_number} (${v.created_at ? v.created_at.substring(0, 16) : 'Snapshot'}) - ${escHtml(v.notes || '')}</option>`;
                vASel.innerHTML += optA;
                vBSel.innerHTML += optB;
            });
        }
    } catch (err) {
        showToast("Error loading versions: " + err.message, "danger");
    }
}

async function executeCompare() {
    const pid = document.getElementById("comparePipelineSelect").value;
    const vA = document.getElementById("compareVersionA").value;
    const vB = document.getElementById("compareVersionB").value;

    if (!pid || !vA || !vB) {
        showToast("Please select a pipeline and two versions to compare.", "warning");
        return;
    }

    try {
        const res = await fetch(`/api/pipelines/${pid}/compare`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ version_a: vA, version_b: vB })
        });
        const data = await res.json();
        if (data.status !== "success") {
            showToast(data.message || "Comparison failed", "danger");
            return;
        }

        renderComparisonResults(data.comparison);

    } catch (err) {
        showToast("Comparison error: " + err.message, "danger");
    }
}

let cyCompareBefore = null;
let cyCompareAfter = null;

function renderComparisonResults(comp) {
    const card = document.getElementById("compareResultsCard");
    card.classList.remove("d-none");

    const summary = comp.summary || {};
    document.getElementById("diffAddedCount").textContent = summary.added_components || 0;
    document.getElementById("diffRemovedCount").textContent = summary.removed_components || 0;
    document.getElementById("diffModifiedCount").textContent = summary.modified_components || 0;
    document.getElementById("diffUnchangedCount").textContent = summary.unchanged_components || 0;

    // Headers
    document.getElementById("labelVersionA").textContent = comp.version_a.version_label;
    document.getElementById("labelVersionB").textContent = comp.version_b.version_label;
    document.getElementById("metaVersionA").textContent = comp.version_a.created_at ? comp.version_a.created_at.substring(0, 16) : "";
    document.getElementById("metaVersionB").textContent = comp.version_b.created_at ? comp.version_b.created_at.substring(0, 16) : "";

    // 1. Render Cytoscape Side-by-Side Visual Comparison Graphs
    renderComparisonGraphs(comp);

    // 2. Render Side-by-Side node flows with color badges
    const renderNodeFlow = (nodes, containerId) => {
        const container = document.getElementById(containerId);
        container.innerHTML = nodes.map(n => {
            const status = n.diff_status || "unchanged";
            const borderClass = {
                "added": "border-success bg-success-subtle text-success",
                "removed": "border-danger bg-danger-subtle text-danger",
                "modified": "border-warning bg-warning-subtle text-warning",
                "unchanged": "border-secondary-subtle bg-light text-dark"
            }[status] || "border-secondary-subtle bg-light text-dark";

            const badgeText = {
                "added": "+ Added",
                "removed": "- Removed",
                "modified": "~ Modified",
                "unchanged": "= Unchanged"
            }[status];

            return `
            <div class="p-2 px-3 rounded border ${borderClass} d-flex justify-content-between align-items-center">
                <div>
                    <div class="fw-bold">${escHtml(n.component_name || n.name)}</div>
                    <small class="text-muted">${escHtml(n.component_type || n.type)}</small>
                </div>
                <span class="badge ${borderClass}">${badgeText}</span>
            </div>`;
        }).join("");
    };

    renderNodeFlow(comp.version_a.components, "containerVersionA");
    renderNodeFlow(comp.version_b.components, "containerVersionB");

    // 3. Table Breakdown
    const diff = comp.diff || {};
    const allChanges = [
        ...(diff.added_components || []).map(c => ({ name: c.component_name || c.name, type: c.component_type || c.type, status: "Added", desc: "Newly introduced component in this version", badge: "bg-success text-white" })),
        ...(diff.removed_components || []).map(c => ({ name: c.component_name || c.name, type: c.component_type || c.type, status: "Removed", desc: "Deleted from pipeline in this version", badge: "bg-danger text-white" })),
        ...(diff.modified_components || []).map(c => ({ name: c.component_name || c.name, type: c.component_type || c.type, status: "Modified", desc: `Modified attributes: previous type was '${c.previous_type || ''}'`, badge: "bg-warning text-dark" })),
        ...(diff.unchanged_components || []).map(c => ({ name: c.component_name || c.name, type: c.component_type || c.type, status: "Unchanged", desc: "Preserved without modifications", badge: "bg-secondary text-white" }))
    ];

    document.getElementById("diffTableBody").innerHTML = allChanges.map(c => `
        <tr>
            <td class="fw-bold text-dark">${escHtml(c.name)}</td>
            <td><span class="badge bg-light text-dark border">${escHtml(c.type)}</span></td>
            <td><span class="badge ${c.badge}">${c.status}</span></td>
            <td class="text-muted small">${escHtml(c.desc)}</td>
        </tr>
    `).join("");

    showToast("Side-by-side comparison rendered successfully.", "success");
}

function renderComparisonGraphs(comp) {
    const diff = comp.diff || {};
    const addedNames = new Set((diff.added_components || []).map(c => (c.name || c.component_name || "").toLowerCase()));
    const removedNames = new Set((diff.removed_components || []).map(c => (c.name || c.component_name || "").toLowerCase()));
    const modifiedNames = new Set((diff.modified_components || []).map(c => (c.name || c.component_name || "").toLowerCase()));

    const addedDeps = new Set((diff.added_dependencies || []).map(d => `${d.source_name || d.source_id}->${d.destination_name || d.destination_id}`.toLowerCase()));
    const removedDeps = new Set((diff.removed_dependencies || []).map(d => `${d.source_name || d.source_id}->${d.destination_name || d.destination_id}`.toLowerCase()));

    const compareStyle = [
        {
            selector: "node",
            style: {
                "shape": "round-rectangle",
                "width": 180,
                "height": 54,
                "corner-radius": 8,
                "label": "data(name)",
                "text-valign": "center",
                "text-halign": "center",
                "text-wrap": "wrap",
                "text-max-width": 155,
                "font-size": "11px",
                "font-weight": "600",
                "font-family": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
                "color": "#ffffff",
                "shadow-blur": 6,
                "shadow-color": "rgba(0,0,0,0.12)",
                "shadow-offset-y": 2
            }
        },
        {
            selector: "node.diff-added",
            style: {
                "background-color": "#10b981",
                "border-width": 3,
                "border-color": "#047857"
            }
        },
        {
            selector: "node.diff-removed",
            style: {
                "background-color": "#ef4444",
                "border-width": 3,
                "border-color": "#b91c1c"
            }
        },
        {
            selector: "node.diff-modified",
            style: {
                "background-color": "#f59e0b",
                "border-width": 3,
                "border-color": "#b45309"
            }
        },
        {
            selector: "node.diff-unchanged",
            style: {
                "background-color": "#64748b",
                "border-width": 2,
                "border-color": "#475569"
            }
        },
        {
            selector: "edge",
            style: {
                "width": 2.5,
                "line-color": "#94a3b8",
                "target-arrow-color": "#94a3b8",
                "target-arrow-shape": "triangle",
                "curve-style": "bezier",
                "arrow-scale": 1.2
            }
        },
        {
            selector: "edge.edge-added",
            style: {
                "width": 3.5,
                "line-color": "#10b981",
                "target-arrow-color": "#10b981",
                "line-style": "dashed"
            }
        },
        {
            selector: "edge.edge-removed",
            style: {
                "width": 3.5,
                "line-color": "#ef4444",
                "target-arrow-color": "#ef4444",
                "line-style": "dashed"
            }
        }
    ];

    // Build Version A elements
    const elementsBefore = [];
    const idMapA = {};
    (comp.version_a.components || []).forEach(c => {
        const cname = c.name || c.component_name || "";
        const lower = cname.toLowerCase();
        const cid = "va_" + (c.component_id || lower.replace(/\s+/g, "_"));
        idMapA[lower] = cid;
        if (c.component_id) idMapA[String(c.component_id)] = cid;

        let diffClass = "diff-unchanged";
        let displayLabel = cname;
        if (removedNames.has(lower)) {
            diffClass = "diff-removed";
            displayLabel = `[REMOVED]\n${cname}`;
        } else if (modifiedNames.has(lower)) {
            diffClass = "diff-modified";
            displayLabel = `[MODIFIED]\n${cname}`;
        }

        elementsBefore.push({
            data: { id: cid, name: displayLabel, type: c.type || c.component_type || "Component" },
            classes: diffClass
        });
    });

    (comp.version_a.dependencies || []).forEach((d, idx) => {
        const srcKey = (d.source_name || String(d.source_id || "")).toLowerCase();
        const dstKey = (d.destination_name || String(d.destination_id || "")).toLowerCase();
        const srcId = idMapA[srcKey] || idMapA[String(d.source_id || "")];
        const dstId = idMapA[dstKey] || idMapA[String(d.destination_id || "")];

        if (srcId && dstId) {
            const depStr = `${d.source_name || d.source_id}->${d.destination_name || d.destination_id}`.toLowerCase();
            const isRemoved = removedDeps.has(depStr);
            elementsBefore.push({
                data: { id: `ea_${idx}`, source: srcId, target: dstId },
                classes: isRemoved ? "edge-removed" : "edge-unchanged"
            });
        }
    });

    // Build Version B elements
    const elementsAfter = [];
    const idMapB = {};
    (comp.version_b.components || []).forEach(c => {
        const cname = c.name || c.component_name || "";
        const lower = cname.toLowerCase();
        const cid = "vb_" + (c.component_id || lower.replace(/\s+/g, "_"));
        idMapB[lower] = cid;
        if (c.component_id) idMapB[String(c.component_id)] = cid;

        let diffClass = "diff-unchanged";
        let displayLabel = cname;
        if (addedNames.has(lower)) {
            diffClass = "diff-added";
            displayLabel = `[ADDED]\n${cname}`;
        } else if (modifiedNames.has(lower)) {
            diffClass = "diff-modified";
            displayLabel = `[MODIFIED]\n${cname}`;
        }

        elementsAfter.push({
            data: { id: cid, name: displayLabel, type: c.type || c.component_type || "Component" },
            classes: diffClass
        });
    });

    (comp.version_b.dependencies || []).forEach((d, idx) => {
        const srcKey = (d.source_name || String(d.source_id || "")).toLowerCase();
        const dstKey = (d.destination_name || String(d.destination_id || "")).toLowerCase();
        const srcId = idMapB[srcKey] || idMapB[String(d.source_id || "")];
        const dstId = idMapB[dstKey] || idMapB[String(d.destination_id || "")];

        if (srcId && dstId) {
            const depStr = `${d.source_name || d.source_id}->${d.destination_name || d.destination_id}`.toLowerCase();
            const isAdded = addedDeps.has(depStr);
            elementsAfter.push({
                data: { id: `eb_${idx}`, source: srcId, target: dstId },
                classes: isAdded ? "edge-added" : "edge-unchanged"
            });
        }
    });

    // Initialize Cytoscape Before
    const containerBefore = document.getElementById("cyCompareBefore");
    if (containerBefore) {
        if (cyCompareBefore) {
            cyCompareBefore.destroy();
        }
        cyCompareBefore = cytoscape({
            container: containerBefore,
            elements: elementsBefore,
            style: compareStyle,
            wheelSensitivity: 0.15,
            minZoom: 0.2,
            maxZoom: 3.0,
            boxSelectionEnabled: false
        });
        runGraphLayout(cyCompareBefore, "LR");
    }

    // Initialize Cytoscape After
    const containerAfter = document.getElementById("cyCompareAfter");
    if (containerAfter) {
        if (cyCompareAfter) {
            cyCompareAfter.destroy();
        }
        cyCompareAfter = cytoscape({
            container: containerAfter,
            elements: elementsAfter,
            style: compareStyle,
            wheelSensitivity: 0.15,
            minZoom: 0.2,
            maxZoom: 3.0,
            boxSelectionEnabled: false
        });
        runGraphLayout(cyCompareAfter, "LR");
    }
}

// Compare Toolbar Navigation Controls
function compareBeforeZoomIn() {
    if (cyCompareBefore) cyCompareBefore.zoom({ level: cyCompareBefore.zoom() * 1.25, renderedPosition: { x: cyCompareBefore.width()/2, y: cyCompareBefore.height()/2 } });
}
function compareBeforeZoomOut() {
    if (cyCompareBefore) cyCompareBefore.zoom({ level: cyCompareBefore.zoom() * 0.8, renderedPosition: { x: cyCompareBefore.width()/2, y: cyCompareBefore.height()/2 } });
}
function compareBeforeFit() {
    if (cyCompareBefore) cyCompareBefore.fit(undefined, 40);
}
function compareBeforeReset() {
    if (cyCompareBefore) { cyCompareBefore.zoom(1.0); cyCompareBefore.center(); }
}

function compareAfterZoomIn() {
    if (cyCompareAfter) cyCompareAfter.zoom({ level: cyCompareAfter.zoom() * 1.25, renderedPosition: { x: cyCompareAfter.width()/2, y: cyCompareAfter.height()/2 } });
}
function compareAfterZoomOut() {
    if (cyCompareAfter) cyCompareAfter.zoom({ level: cyCompareAfter.zoom() * 0.8, renderedPosition: { x: cyCompareAfter.width()/2, y: cyCompareAfter.height()/2 } });
}
function compareAfterFit() {
    if (cyCompareAfter) cyCompareAfter.fit(undefined, 40);
}
function compareAfterReset() {
    if (cyCompareAfter) { cyCompareAfter.zoom(1.0); cyCompareAfter.center(); }
}

function compareFitBoth() {
    if (cyCompareBefore) cyCompareBefore.fit(undefined, 40);
    if (cyCompareAfter) cyCompareAfter.fit(undefined, 40);
}

function toggleCompareFullscreen() {
    const card = document.getElementById("compareResultsCard");
    if (!card) return;
    card.classList.toggle("graph-card-fullscreen");
    const isFull = card.classList.contains("graph-card-fullscreen");
    const icon = document.getElementById("compareFullscreenIcon");
    if (icon) {
        icon.className = isFull ? "fa-solid fa-minimize" : "fa-solid fa-maximize";
    }
    setTimeout(() => {
        if (cyCompareBefore) { cyCompareBefore.resize(); cyCompareBefore.fit(undefined, 40); }
        if (cyCompareAfter) { cyCompareAfter.resize(); cyCompareAfter.fit(undefined, 40); }
    }, 150);
}

function escHtml(str) {
    if (!str) return "";
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
