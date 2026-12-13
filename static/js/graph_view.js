// =========================================================================
// AI Data Lineage & Dependency Tracker - Cytoscape.js Graph Visualization
// =========================================================================

let cy = null;
let graphRawData = null;

let currentSelectedNodeId = null;

document.addEventListener("DOMContentLoaded", () => {
    initGraphView();

    // Toolbar buttons with proportional zooming and navigation
    document.getElementById("btnZoomIn")?.addEventListener("click", () => {
        if (!cy) return;
        cy.zoom({
            level: cy.zoom() * 1.25,
            renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 }
        });
    });
    document.getElementById("btnZoomOut")?.addEventListener("click", () => {
        if (!cy) return;
        cy.zoom({
            level: cy.zoom() * 0.8,
            renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 }
        });
    });
    document.getElementById("btnFit")?.addEventListener("click", () => cy && cy.fit(undefined, 40));
    document.getElementById("btnResetZoom")?.addEventListener("click", () => {
        if (!cy) return;
        cy.zoom(1.0);
        cy.center();
    });
    document.getElementById("btnCenterGraph")?.addEventListener("click", () => cy && cy.center());
    document.getElementById("btnFullscreenGraph")?.addEventListener("click", () => toggleGraphFullscreen());
    document.getElementById("layoutSelect")?.addEventListener("change", (e) => applyLayout(e.target.value));

    // End-Sem Visual Impact Buttons
    document.getElementById("btnVisualImpact")?.addEventListener("click", () => {
        if (!currentSelectedNodeId) {
            // If no node selected, try selecting first node in graph
            if (cy && cy.nodes().length > 0) {
                const firstNode = cy.nodes()[0];
                currentSelectedNodeId = parseInt(firstNode.id());
                showToast(`No component was selected. Auto-selected '${firstNode.data('name')}'.`, "info");
            } else {
                showToast("Please click on a component in the graph first.", "warning");
                return;
            }
        }
        triggerVisualImpact(currentSelectedNodeId);
    });

    document.getElementById("btnResetGraphView")?.addEventListener("click", () => {
        resetAllHighlights();
        showToast("Graph visual highlights reset.", "info");
    });
});

let currentPipelineId = null;
let registeredPipelines = [];

async function initGraphView() {
    const cyContainer = document.getElementById("cy");
    if (!cyContainer) return;

    // 1. Fetch available pipelines to populate pipeline selector
    try {
        const pipeRes = await fetch("/api/pipelines");
        const pipeJson = await pipeRes.json();
        if (pipeRes.ok && pipeJson.status === "success") {
            registeredPipelines = pipeJson.pipelines || [];
            populatePipelineSelector(registeredPipelines);
        }
    } catch (e) {
        console.warn("Could not load pipeline selector:", e);
    }

    // 2. Determine initial pipeline_id from URL or default to first pipeline
    const urlParams = new URLSearchParams(window.location.search);
    const urlPipeId = urlParams.get("pipeline_id");
    if (urlPipeId) {
        currentPipelineId = parseInt(urlPipeId);
    } else if (registeredPipelines.length > 0) {
        // Default to first pipeline so the graph is crystal clear and isolated
        currentPipelineId = registeredPipelines[0].pipeline_id;
    }

    const select = document.getElementById("graphPipelineSelect");
    if (select && currentPipelineId) {
        select.value = String(currentPipelineId);
    }

    // 3. Load graph data for the selected pipeline
    await loadPipelineGraph(currentPipelineId);

    // Auto-trigger Visual Impact Mode if navigated from Change Advisor or Impact Studio
    const impactId = urlParams.get("impact_node_id") || urlParams.get("component_id");
    if (impactId) {
        currentSelectedNodeId = parseInt(impactId);
        setTimeout(() => {
            triggerVisualImpact(currentSelectedNodeId);
        }, 400);
    }
}

function populatePipelineSelector(pipelines) {
    const select = document.getElementById("graphPipelineSelect");
    if (!select) return;

    let html = "";
    pipelines.forEach(p => {
        html += `<option value="${p.pipeline_id}">${escapeHtml(p.pipeline_name)} (${escapeHtml(p.dataset_name)} - v${p.current_version})</option>`;
    });
    html += `<option value="all">-- All Pipelines Combined --</option>`;
    select.innerHTML = html;

    select.addEventListener("change", (e) => {
        const val = e.target.value;
        const pid = val === "all" ? null : parseInt(val);
        currentPipelineId = pid;
        loadPipelineGraph(pid);
    });
}

async function loadPipelineGraph(pipelineId) {
    try {
        const url = pipelineId ? `/api/graph?pipeline_id=${pipelineId}` : "/api/graph";
        const response = await fetch(url);
        const json = await response.json();

        if (response.ok && json.status === "success") {
            graphRawData = json.data;
            renderCytoscape(graphRawData.elements);
            renderGraphSummary(graphRawData.stats);
            updatePipelineBanner(pipelineId, graphRawData.stats);
        } else {
            showToast("Failed to fetch graph data: " + (json.message || "Unknown error"), "danger");
        }
    } catch (err) {
        showToast("Error loading graph: " + err.message, "danger");
    }
}

function updatePipelineBanner(pipelineId, stats) {
    const titleEl = document.getElementById("activePipelineTitle");
    const datasetEl = document.getElementById("activeDatasetTitle");
    const versionEl = document.getElementById("activePipelineVersionBadge");
    const countEl = document.getElementById("activePipelineComponentCountBadge");
    const badgeEl = document.getElementById("activePipelineBadge");

    if (!pipelineId) {
        if (titleEl) titleEl.textContent = "All Pipelines (Enterprise Lineage Overview)";
        if (datasetEl) datasetEl.textContent = "Multi-dataset combined graph";
        if (versionEl) versionEl.textContent = "Live System";
        if (countEl) countEl.textContent = `${stats.total_nodes} Total Nodes, ${stats.total_edges} Edges`;
        if (badgeEl) badgeEl.textContent = "Global Lineage";
        return;
    }

    const currentPipe = registeredPipelines.find(p => p.pipeline_id === pipelineId);
    if (currentPipe) {
        if (titleEl) titleEl.textContent = currentPipe.pipeline_name;
        if (datasetEl) datasetEl.textContent = `(Dataset: ${currentPipe.dataset_name})`;
        if (versionEl) versionEl.textContent = `Version v${currentPipe.current_version}`;
        if (countEl) countEl.textContent = `${stats.total_nodes} Stages (${stats.total_edges} Dependencies)`;
        if (badgeEl) badgeEl.textContent = "Dedicated Pipeline";
    } else {
        if (titleEl) titleEl.textContent = `Pipeline #${pipelineId}`;
        if (datasetEl) datasetEl.textContent = "";
        if (versionEl) versionEl.textContent = "v1";
        if (countEl) countEl.textContent = `${stats.total_nodes} Components`;
    }
}

function renderCytoscape(elements) {
    if (cy) {
        cy.destroy();
    }

    cy = cytoscape({
        container: document.getElementById("cy"),
        elements: elements,
        boxSelectionEnabled: false,
        autounselectify: false,
        wheelSensitivity: 0.15,
        minZoom: 0.2,
        maxZoom: 3.0,
        style: [
            // Professional Card Node Style
            {
                selector: "node",
                style: {
                    "shape": "round-rectangle",
                    "width": 180,
                    "height": 54,
                    "corner-radius": 8,
                    "label": "data(label)",
                    "text-valign": "center",
                    "text-halign": "center",
                    "text-wrap": "wrap",
                    "text-max-width": 155,
                    "color": "#ffffff",
                    "font-family": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
                    "font-size": 11,
                    "font-weight": 600,
                    "background-color": "#334155",
                    "border-width": 2,
                    "border-color": "#ffffff",
                    "shadow-blur": 6,
                    "shadow-color": "rgba(0, 0, 0, 0.15)",
                    "shadow-offset-y": 2,
                    "transition-property": "background-color, border-color, width, height, opacity",
                    "transition-duration": "0.2s"
                }
            },
            // Color Coding & Shapes by Component Type
            {
                selector: 'node[type = "Dataset"]',
                style: { "background-color": "#0284c7", "border-color": "#0369a1" }
            },
            {
                selector: 'node[type = "Data Cleaning"]',
                style: { "background-color": "#d97706", "border-color": "#b45309" }
            },
            {
                selector: 'node[type = "Feature Engineering"]',
                style: { "background-color": "#7c3aed", "border-color": "#6d28d9" }
            },
            {
                selector: 'node[type = "Processed Dataset"]',
                style: { "background-color": "#0d9488", "border-color": "#0f766e" }
            },
            {
                selector: 'node[type = "ML Model"]',
                style: { "background-color": "#2563eb", "border-color": "#1d4ed8" }
            },
            {
                selector: 'node[type = "API"]',
                style: { "background-color": "#db2777", "border-color": "#be185d" }
            },
            {
                selector: 'node[type = "Application"]',
                style: { "background-color": "#059669", "border-color": "#047857" }
            },
            {
                selector: 'node[type = "Data Source"]',
                style: { "background-color": "#475569", "border-color": "#334155" }
            },
            // Directed Edges
            {
                selector: "edge",
                style: {
                    "width": 2.5,
                    "line-color": "#94a3b8",
                    "target-arrow-color": "#94a3b8",
                    "target-arrow-shape": "triangle",
                    "arrow-scale": 1.2,
                    "curve-style": "bezier",
                    "opacity": 0.85,
                    "transition-property": "line-color, target-arrow-color, width, opacity",
                    "transition-duration": "0.2s"
                }
            },
            // Active / Selected Node Highlights
            {
                selector: "node:selected",
                style: {
                    "border-width": 4,
                    "border-color": "#facc15",
                    "shadow-blur": 16,
                    "shadow-color": "#facc15",
                    "shadow-opacity": 0.8
                }
            },
            // Focused Dependency Elements
            {
                selector: ".highlighted-node",
                style: {
                    "opacity": 1.0,
                    "border-width": 3,
                    "border-color": "#facc15"
                }
            },
            {
                selector: ".highlighted-edge-in",
                style: {
                    "line-color": "#38bdf8",
                    "target-arrow-color": "#38bdf8",
                    "width": 4,
                    "opacity": 1.0
                }
            },
            {
                selector: ".highlighted-edge-out",
                style: {
                    "line-color": "#34d399",
                    "target-arrow-color": "#34d399",
                    "width": 4,
                    "opacity": 1.0
                }
            },
            {
                selector: ".dimmed",
                style: {
                    "opacity": 0.2
                }
            },
            // Visual Impact Classes
            {
                selector: ".impact-source",
                style: {
                    "background-color": "#2563eb",
                    "border-color": "#ffffff",
                    "border-width": 4,
                    "shadow-blur": 20,
                    "shadow-color": "#2563eb",
                    "shadow-opacity": 0.9,
                    "opacity": 1.0
                }
            },
            {
                selector: ".impact-direct",
                style: {
                    "background-color": "#ef4444",
                    "border-color": "#b91c1c",
                    "border-width": 4,
                    "shadow-blur": 18,
                    "shadow-color": "#ef4444",
                    "shadow-opacity": 0.85,
                    "opacity": 1.0
                }
            },
            {
                selector: ".impact-indirect",
                style: {
                    "background-color": "#ea580c",
                    "border-color": "#c2410c",
                    "border-width": 4,
                    "shadow-blur": 16,
                    "shadow-color": "#ea580c",
                    "shadow-opacity": 0.85,
                    "opacity": 1.0
                }
            },
            {
                selector: ".impact-edge-direct",
                style: {
                    "line-color": "#ef4444",
                    "target-arrow-color": "#ef4444",
                    "width": 4,
                    "opacity": 1.0
                }
            },
            {
                selector: ".impact-edge-indirect",
                style: {
                    "line-color": "#ea580c",
                    "target-arrow-color": "#ea580c",
                    "width": 3.5,
                    "opacity": 1.0
                }
            }
        ]
    });

    // Node Tap / Click Event
    cy.on("tap", "node", (evt) => {
        const node = evt.target;
        currentSelectedNodeId = parseInt(node.id());
        highlightNeighborhood(node);
        displayNodeDetails(node.data());
    });

    // Canvas Background Click (Deselect / Reset View)
    cy.on("tap", (evt) => {
        if (evt.target === cy) {
            currentSelectedNodeId = null;
            resetAllHighlights();
            resetInspectionPanel();
        }
    });

    runGraphViewLayout(cy, "LR");
}

function highlightNeighborhood(node) {
    cy.elements().removeClass("highlighted-node highlighted-edge-in highlighted-edge-out impact-source impact-direct impact-indirect impact-edge-direct impact-edge-indirect dimmed");

    // All other elements dim
    cy.elements().addClass("dimmed");

    // Node itself
    node.removeClass("dimmed").addClass("highlighted-node");

    // Incoming edges (Direct Dependencies: components node depends on)
    const incomingEdges = node.incomers("edge");
    const predecessorNodes = node.incomers("node");
    incomingEdges.removeClass("dimmed").addClass("highlighted-edge-in");
    predecessorNodes.removeClass("dimmed").addClass("highlighted-node");

    // Outgoing edges (Direct Dependents: components that depend on node)
    const outgoingEdges = node.outgoers("edge");
    const successorNodes = node.outgoers("node");
    outgoingEdges.removeClass("dimmed").addClass("highlighted-edge-out");
    successorNodes.removeClass("dimmed").addClass("highlighted-node");
}

function resetAllHighlights() {
    if (!cy) return;
    cy.elements().removeClass("highlighted-node highlighted-edge-in highlighted-edge-out impact-source impact-direct impact-indirect impact-edge-direct impact-edge-indirect dimmed");
}

async function triggerVisualImpact(nodeId) {
    if (!cy) return;

    try {
        const response = await fetch(`/api/impact/${nodeId}`);
        const json = await response.json();

        if (response.ok && json.status === "success") {
            const data = json.data;

            // Reset classes
            cy.elements().removeClass("highlighted-node highlighted-edge-in highlighted-edge-out impact-source impact-direct impact-indirect impact-edge-direct impact-edge-indirect dimmed");

            // Dim everything initially
            cy.elements().addClass("dimmed");

            // 1. Source Node
            const sourceNode = cy.getElementById(String(nodeId));
            sourceNode.removeClass("dimmed").addClass("impact-source");

            // 2. Directly affected nodes
            data.directly_affected_ids.forEach(did => {
                const dNode = cy.getElementById(String(did));
                dNode.removeClass("dimmed").addClass("impact-direct");
                
                // Direct edges
                cy.edges(`[source = "${nodeId}"][target = "${did}"]`)
                    .removeClass("dimmed")
                    .addClass("impact-edge-direct");
            });

            // 3. Indirectly affected nodes
            data.indirectly_affected_ids.forEach(iid => {
                const iNode = cy.getElementById(String(iid));
                iNode.removeClass("dimmed").addClass("impact-indirect");
            });

            // Highlight all edges between affected nodes
            const allAffectedIds = [nodeId, ...data.all_affected_ids];
            cy.edges().forEach(edge => {
                const s = parseInt(edge.source().id());
                const t = parseInt(edge.target().id());
                if (allAffectedIds.includes(s) && allAffectedIds.includes(t)) {
                    if (s === nodeId) {
                        edge.removeClass("dimmed").addClass("impact-edge-direct");
                    } else {
                        edge.removeClass("dimmed").addClass("impact-edge-indirect");
                    }
                }
            });

            showToast(`Visual impact displayed: ${data.metrics.total_affected_count} downstream component(s) affected (${data.metrics.affected_percentage}% of pipeline).`, "warning");
        } else {
            showToast(json.message || "Failed to retrieve impact data.", "danger");
        }
    } catch (err) {
        showToast("Error computing impact: " + err.message, "danger");
    }
}

function displayNodeDetails(data) {
    const detailsContainer = document.getElementById("nodeDetailsCard");
    if (!detailsContainer) return;

    const directDeps = data.direct_dependencies || [];
    const directDependents = data.direct_dependents || [];

    const depsHtml = directDeps.length > 0
        ? directDeps.map(d => `
            <div class="p-2 mb-2 rounded bg-dark border border-secondary-subtle d-flex justify-content-between align-items-center">
                <span class="text-white fw-medium">${escapeHtml(d.name)}</span>
                <span class="badge bg-secondary" style="font-size: 0.7rem;">${escapeHtml(d.type)}</span>
            </div>
        `).join("")
        : `<p class="text-muted small mb-0"><i class="fa-solid fa-circle-check text-success me-1"></i> None (Source Component / Root)</p>`;

    const dependentsHtml = directDependents.length > 0
        ? directDependents.map(d => `
            <div class="p-2 mb-2 rounded bg-dark border border-secondary-subtle d-flex justify-content-between align-items-center">
                <span class="text-white fw-medium">${escapeHtml(d.name)}</span>
                <span class="badge bg-secondary" style="font-size: 0.7rem;">${escapeHtml(d.type)}</span>
            </div>
        `).join("")
        : `<p class="text-muted small mb-0"><i class="fa-solid fa-circle-info text-info me-1"></i> None (Sink Component / Terminal)</p>`;

    detailsContainer.innerHTML = `
        <div class="d-flex justify-content-between align-items-start mb-3">
            <div>
                <span class="badge-type ${getTypeBadgeClass(data.type)} mb-2">${escapeHtml(data.type)}</span>
                <h4 class="text-white fw-bold mb-0">${escapeHtml(data.name)}</h4>
                <div class="text-muted small">ID: #${data.numeric_id || data.id}</div>
            </div>
            <span class="badge ${data.status === 'Active' ? 'bg-success-subtle text-success border border-success-subtle' : 'bg-secondary-subtle text-secondary'}">
                ${escapeHtml(data.status || 'Active')}
            </span>
        </div>

        <p class="text-secondary small mb-3 border-bottom border-secondary-subtle pb-3">
            ${escapeHtml(data.description || 'No description provided.')}
        </p>

        <!-- Degree Metrics -->
        <div class="row g-2 mb-3">
            <div class="col-6">
                <div class="p-2 rounded bg-dark border border-secondary-subtle text-center">
                    <div class="text-muted small">In-Degree <span class="font-mono">d&minus;(v)</span></div>
                    <div class="fs-4 fw-bold text-info">${data.in_degree}</div>
                </div>
            </div>
            <div class="col-6">
                <div class="p-2 rounded bg-dark border border-secondary-subtle text-center">
                    <div class="text-muted small">Out-Degree <span class="font-mono">d+(v)</span></div>
                    <div class="fs-4 fw-bold text-success">${data.out_degree}</div>
                </div>
            </div>
        </div>

        <!-- Direct Dependencies -->
        <div class="mb-3">
            <h6 class="text-info small fw-bold text-uppercase mb-2">
                <i class="fa-solid fa-arrow-left me-1"></i> Direct Dependencies (${directDeps.length})
            </h6>
            <div class="small text-muted mb-2">Components this stage depends on:</div>
            ${depsHtml}
        </div>

        <!-- Direct Dependents -->
        <div class="mb-3">
            <h6 class="text-success small fw-bold text-uppercase mb-2">
                <i class="fa-solid fa-arrow-right me-1"></i> Direct Dependents (${directDependents.length})
            </h6>
            <div class="small text-muted mb-2">Components relying directly on this stage:</div>
            ${dependentsHtml}
        </div>

        <div class="p-2 rounded bg-secondary-subtle text-secondary small">
            <strong>Owner:</strong> ${escapeHtml(data.owner || 'Data Science Team')}
        </div>
    `;
}

function resetInspectionPanel() {
    const detailsContainer = document.getElementById("nodeDetailsCard");
    if (!detailsContainer) return;

    detailsContainer.innerHTML = `
        <div class="text-center py-5 text-muted">
            <i class="fa-solid fa-arrow-pointer fa-2x mb-3 d-block"></i>
            <h6 class="text-white">No Component Selected</h6>
            <p class="small mb-0">Click any node in the graph to inspect its properties, in-degree, out-degree, and direct dependencies.</p>
        </div>
    `;
}

function renderGraphSummary(stats) {
    const nodesBadge = document.getElementById("graphTotalNodesBadge");
    const edgesBadge = document.getElementById("graphTotalEdgesBadge");
    const sourceCount = document.getElementById("graphSourceNodesCount");
    const sinkCount = document.getElementById("graphSinkNodesCount");

    if (nodesBadge) nodesBadge.textContent = `${stats.total_nodes} Nodes`;
    if (edgesBadge) edgesBadge.textContent = `${stats.total_edges} Edges`;
    if (sourceCount) sourceCount.textContent = stats.source_count;
    if (sinkCount) sinkCount.textContent = stats.sink_count;
}

function applyLayout(layoutName) {
    if (!cy) return;
    if (layoutName === "lr") {
        runGraphViewLayout(cy, "LR");
        return;
    }

    let layoutOptions = { name: layoutName, animate: true, animationDuration: 400 };

    if (layoutName === "breadthfirst") {
        layoutOptions.directed = true;
        layoutOptions.spacingFactor = 1.3;
    } else if (layoutName === "cose") {
        layoutOptions.nodeRepulsion = 450000;
        layoutOptions.idealEdgeLength = 100;
    }

    const layout = cy.layout(layoutOptions);
    layout.run();
}

function runGraphViewLayout(cyInstance, direction = "LR") {
    if (!cyInstance || cyInstance.elements().length === 0) return;

    let dagreRan = false;
    try {
        const layout = cyInstance.layout({
            name: "dagre",
            rankDir: direction,
            nodeSep: 65,
            rankSep: 110,
            padding: 40,
            animate: true,
            animationDuration: 300,
            fit: true
        });
        if (layout && typeof layout.run === "function") {
            layout.run();
            dagreRan = true;
        }
    } catch (e) {
        dagreRan = false;
    }

    if (!dagreRan) {
        runTopologicalLayout(cyInstance, direction);
    }
}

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

function toggleGraphFullscreen() {
    const container = document.getElementById("cy")?.parentElement;
    if (!container) return;
    container.classList.toggle("graph-card-fullscreen");
    const isFull = container.classList.contains("graph-card-fullscreen");
    const icon = document.getElementById("graphFullscreenIcon");
    if (icon) {
        icon.className = isFull ? "fa-solid fa-minimize" : "fa-solid fa-maximize";
    }
    setTimeout(() => {
        if (cy) {
            cy.resize();
            cy.fit(undefined, 40);
        }
    }, 150);
}

function getTypeBadgeClass(type) {
    switch (type) {
        case "Dataset": return "type-dataset";
        case "Data Cleaning": return "type-cleaning";
        case "Feature Engineering": return "type-feature";
        case "Processed Dataset": return "type-processed";
        case "ML Model": return "type-model";
        case "API": return "type-api";
        case "Application": return "type-application";
        case "Data Source": return "type-datasource";
        default: return "type-datasource";
    }
}

function escapeHtml(string) {
    if (!string) return "";
    return String(string)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
