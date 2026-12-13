// =========================================================================
// AI Data Lineage & Dependency Tracker - Change & Impact Analysis Studio
// =========================================================================

let impactCy = null;
let currentImpactData = null;
let currentAdviceData = null;

document.addEventListener("DOMContentLoaded", () => {
    loadCriticalComponents();

    // Check URL parameters for pre-selected component or change
    const urlParams = new URLSearchParams(window.location.search);
    const cid = urlParams.get("component_id");
    const changeType = urlParams.get("change_type");
    const pipelineId = urlParams.get("pipeline_id");

    if (pipelineId) {
        const pipeFilter = document.getElementById("selectPipelineFilter");
        if (pipeFilter) {
            pipeFilter.value = pipelineId;
            filterComponentsByPipeline();
        }
    }

    if (cid) {
        const select = document.getElementById("selectImpactComponent");
        if (select) {
            select.value = cid;
            if (changeType) {
                const ctSelect = document.getElementById("selectChangeType");
                if (ctSelect) ctSelect.value = changeType;
            }
            executeImpactEvaluation();
        }
    }
});

/**
 * Filters all component dropdowns (impact selector and what-if simulation inputs) by selected pipeline.
 */
function filterComponentsByPipeline() {
    const pipeSelect = document.getElementById("selectPipelineFilter");
    const selectedPipe = pipeSelect ? pipeSelect.value : "";

    const targetSelectIds = [
        "selectImpactComponent",
        "simFailComponent",
        "simRemoveComponent",
        "simChangeComponent",
        "simDepRemSource",
        "simDepRemDest",
        "simDepAddSource",
        "simDepAddDest"
    ];

    targetSelectIds.forEach(selectId => {
        const sel = document.getElementById(selectId);
        if (!sel) return;
        const options = sel.querySelectorAll("option");
        let firstVisible = null;

        options.forEach(opt => {
            if (!opt.value) return; // Keep placeholder
            const optPipe = opt.getAttribute("data-pipeline-id") || "";
            if (!selectedPipe || optPipe === selectedPipe || optPipe === "") {
                opt.style.display = "";
                if (!firstVisible) firstVisible = opt.value;
            } else {
                opt.style.display = "none";
            }
        });

        // If current selection is hidden, select the first visible option
        const currentOpt = sel.options[sel.selectedIndex];
        if (currentOpt && currentOpt.style.display === "none") {
            sel.value = firstVisible || "";
        }
    });
}

/**
 * Main execution function for Change Evaluation & Impact Analysis.
 */
async function executeImpactEvaluation() {
    const compSelect = document.getElementById("selectImpactComponent");
    const changeTypeSelect = document.getElementById("selectChangeType");
    const descInput = document.getElementById("inputChangeDesc");
    const recordCheck = document.getElementById("checkRecordChange");
    const pipeSelect = document.getElementById("selectPipelineFilter");

    const cid = compSelect ? compSelect.value : null;
    if (!cid) {
        showToast("Please choose a pipeline component to evaluate.", "warning");
        return;
    }

    const changeType = changeTypeSelect ? changeTypeSelect.value : "Schema change";
    const changeDesc = descInput ? descInput.value.trim() : "";
    const shouldRecord = recordCheck ? recordCheck.checked : false;
    const pipelineId = pipeSelect ? pipeSelect.value : "";

    const btn = document.getElementById("btnRunImpact");
    const originalText = btn ? btn.innerHTML : "";
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Evaluating...`;
    }

    try {
        let impact = null;
        let advice = null;

        if (shouldRecord) {
            // Call POST /api/changes to record change and obtain full impact & advice
            const resp = await fetch("/api/changes", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    component_id: parseInt(cid),
                    pipeline_id: pipelineId ? parseInt(pipelineId) : null,
                    change_type: changeType,
                    change_description: changeDesc
                })
            });
            const json = await resp.json();
            if (resp.ok && json.status === "success") {
                impact = json.impact;
                advice = json.advice;
                showToast(`Change recorded (#${json.change_id}) and impact analyzed!`, "success");
            } else {
                throw new Error(json.message || "Failed to record component change.");
            }
        } else {
            // Compute change advice directly
            const resp = await fetch("/api/change-advice", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    component_id: parseInt(cid),
                    pipeline_id: pipelineId ? parseInt(pipelineId) : null,
                    change_type: changeType,
                    change_description: changeDesc
                })
            });
            const json = await resp.json();
            if (resp.ok && json.status === "success") {
                advice = json.data;
                // Also fetch full impact details for component breakdown
                const impResp = await fetch(`/api/impact/${cid}?change_type=${encodeURIComponent(changeType)}${pipelineId ? `&pipeline_id=${pipelineId}` : ''}`);
                const impJson = await impResp.json();
                impact = impJson.data;
                showToast(`Impact analysis completed for ${impact.target_component.name}.`, "success");
            } else {
                throw new Error(json.message || "Failed to compute change advice.");
            }
        }

        currentImpactData = impact;
        currentAdviceData = advice;

        renderImpactReport(impact, advice, changeType, changeDesc);

    } catch (err) {
        showToast("Error: " + err.message, "danger");
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = originalText;
        }
    }
}

/**
 * Renders the full Impact & Recommendations report.
 */
function renderImpactReport(impact, advice, changeType, changeDesc) {
    const reportContainer = document.getElementById("impactReportContainer");
    if (!reportContainer) return;
    reportContainer.style.display = "block";

    // Target Component & Severity
    const targetComp = impact.target_component || {};
    document.getElementById("reportTargetName").textContent = targetComp.name || "Component";
    document.getElementById("reportTargetType").textContent = targetComp.type || "Stage";

    const sevBadge = document.getElementById("reportSeverityBadge");
    const severity = advice.severity || "Low";
    if (sevBadge) {
        sevBadge.textContent = severity;
        if (severity === "Critical") {
            sevBadge.className = "badge px-3 py-2 fs-6 bg-danger text-white";
        } else if (severity === "High") {
            sevBadge.className = "badge px-3 py-2 fs-6 bg-danger-subtle text-danger border border-danger-subtle";
        } else if (severity === "Medium") {
            sevBadge.className = "badge px-3 py-2 fs-6 bg-warning text-dark";
        } else {
            sevBadge.className = "badge px-3 py-2 fs-6 bg-success text-white";
        }
    }

    const sevReason = document.getElementById("reportSeverityReason");
    if (sevReason) {
        sevReason.innerHTML = `
            <div class="d-flex align-items-center gap-2 mb-1">
                <strong><i class="fa-solid fa-triangle-exclamation text-warning me-1"></i>Risk Assessment:</strong>
                <span>${escapeHtml(advice.severity_reason || "Evaluated by reachability and propagation depth.")}</span>
            </div>
            <div class="text-secondary small">
                <strong>Change Type:</strong> <span class="badge bg-light text-dark border">${escapeHtml(changeType)}</span>
                ${changeDesc ? `&nbsp;|&nbsp; <strong>Details:</strong> <em>"${escapeHtml(changeDesc)}"</em>` : ''}
            </div>
        `;
    }

    // 4 Key Metrics
    const metrics = impact.metrics || {};
    document.getElementById("metricDirectCount").textContent = metrics.direct_count || 0;
    document.getElementById("metricIndirectCount").textContent = metrics.indirect_count || 0;
    document.getElementById("metricTotalCount").textContent = metrics.total_affected_count || 0;
    document.getElementById("metricExposurePct").textContent = `${metrics.affected_percentage || 0}%`;
    document.getElementById("metricMaxDepth").textContent = metrics.max_propagation_depth || 0;

    document.getElementById("badgeDirectCountHeader").textContent = `${metrics.direct_count || 0} Components`;
    document.getElementById("badgeIndirectCountHeader").textContent = `${metrics.indirect_count || 0} Components`;

    // 1. Directly Affected Components Breakdown
    const directList = document.getElementById("directlyAffectedList");
    const directlyAffected = impact.directly_affected || [];
    if (directlyAffected.length === 0) {
        directList.innerHTML = `
            <div class="p-3 text-center text-success bg-success-subtle rounded border border-success-subtle">
                <i class="fa-solid fa-circle-check me-2"></i>No direct downstream dependents (Depth = 1).
            </div>
        `;
    } else {
        directList.innerHTML = directlyAffected.map(comp => renderAffectedComponentCard(comp, true)).join("");
    }

    // 2. Indirectly Affected Components Breakdown
    const indirectList = document.getElementById("indirectlyAffectedList");
    const indirectlyAffected = impact.indirectly_affected || [];
    if (indirectlyAffected.length === 0) {
        indirectList.innerHTML = `
            <div class="p-3 text-center text-success bg-success-subtle rounded border border-success-subtle">
                <i class="fa-solid fa-circle-check me-2"></i>No indirect downstream dependents (Depth &ge; 2).
            </div>
        `;
    } else {
        indirectList.innerHTML = indirectlyAffected.map(comp => renderAffectedComponentCard(comp, false)).join("");
    }

    // 3. Unaffected Components Breakdown
    const unaffectedList = document.getElementById("unaffectedComponentsList");
    const unaffected = impact.unaffected || [];
    document.getElementById("countUnaffectedTab").textContent = unaffected.length;
    if (unaffected.length === 0) {
        unaffectedList.innerHTML = `<div class="text-muted p-2">All components in this pipeline scope are affected.</div>`;
    } else {
        unaffectedList.innerHTML = unaffected.map(comp => `
            <div class="p-3 bg-light rounded border d-flex justify-content-between align-items-center">
                <div>
                    <span class="fw-bold text-dark">${escapeHtml(comp.name)}</span>
                    <span class="badge bg-secondary ms-2 small">${escapeHtml(comp.type)}</span>
                    <div class="text-muted small mt-1">
                        <i class="fa-solid fa-circle-info text-info me-1"></i>${escapeHtml(comp.reason)}
                    </div>
                </div>
                <span class="badge bg-success-subtle text-success border border-success-subtle px-3 py-2">
                    <i class="fa-solid fa-shield-check me-1"></i>Unaffected
                </span>
            </div>
        `).join("");
    }

    // 4. Prioritized Action Plan
    const actionPlanContainer = document.getElementById("prioritizedActionPlanContainer");
    const prioritizedPlan = advice.prioritized_action_plan || [];
    if (prioritizedPlan.length === 0) {
        actionPlanContainer.innerHTML = `<div class="text-muted">No actions required.</div>`;
    } else {
        actionPlanContainer.innerHTML = prioritizedPlan.map(item => `
            <div class="p-3 bg-white rounded border shadow-sm d-flex align-items-start gap-3">
                <div class="bg-primary text-white rounded-circle d-flex align-items-center justify-content-center fw-bold font-mono" style="width: 32px; height: 32px; flex-shrink: 0;">
                    ${item.priority}
                </div>
                <div class="flex-grow-1">
                    <div class="d-flex justify-content-between align-items-center mb-1">
                        <h6 class="fw-bold mb-0 text-dark">${escapeHtml(item.action)}</h6>
                        <span class="badge bg-light text-secondary border small">${escapeHtml(item.component_type || '')}</span>
                    </div>
                    <div class="text-secondary small">${escapeHtml(item.detail || '')}</div>
                </div>
            </div>
        `).join("");
    }

    // 5. Silent Failures
    const silentList = document.getElementById("silentFailuresList");
    const silentFailures = advice.silent_failures || [];
    if (silentFailures.length === 0) {
        silentList.innerHTML = `<div class="text-success small p-2"><i class="fa-solid fa-circle-check me-1"></i> No silent data corruption hazards identified.</div>`;
    } else {
        silentList.innerHTML = silentFailures.map(fail => `
            <div class="p-2 bg-light rounded border-start border-danger border-3 text-dark small d-flex align-items-start gap-2">
                <i class="fa-solid fa-triangle-exclamation text-danger mt-1"></i>
                <span>${escapeHtml(fail)}</span>
            </div>
        `).join("");
    }

    // 6. Validation Checks
    const checksList = document.getElementById("validationChecksList");
    const valChecks = advice.validation_checks || [];
    if (valChecks.length === 0) {
        checksList.innerHTML = `<div class="text-muted small">Standard regression checks apply.</div>`;
    } else {
        checksList.innerHTML = valChecks.map((check, idx) => `
            <div class="form-check p-2 bg-light rounded border mb-1">
                <input class="form-check-input ms-0 me-2" type="checkbox" id="chk_val_${idx}">
                <label class="form-check-label text-dark small fw-semibold" for="chk_val_${idx}">
                    ${escapeHtml(check)}
                </label>
            </div>
        `).join("");
    }

    // 7. Rollback & Guardrails
    const rollbackEl = document.getElementById("rollbackPlanText");
    if (rollbackEl) {
        rollbackEl.textContent = advice.rollback_plan || "Revert component to previous checkpoint / version.";
    }

    const prevList = document.getElementById("preventionGuardrailsList");
    const prevGuardrails = advice.prevention || [];
    if (prevList) {
        prevList.innerHTML = prevGuardrails.map(g => `
            <div class="p-2 bg-light rounded border text-secondary small d-flex align-items-start gap-2">
                <i class="fa-solid fa-shield-halved text-success mt-1"></i>
                <span>${escapeHtml(g)}</span>
            </div>
        `).join("");
    }

    // If graph canvas is open, re-render it
    const graphCard = document.getElementById("graphHighlightCard");
    if (graphCard && graphCard.style.display !== "none") {
        renderImpactGraph(impact);
    }

    reportContainer.scrollIntoView({ behavior: "smooth", block: "start" });
}

/**
 * Generates an informative card for directly or indirectly affected components.
 */
function renderAffectedComponentCard(comp, isDirect) {
    const depthBadge = isDirect
        ? `<span class="badge bg-warning text-dark border border-warning">Depth 1 (Direct)</span>`
        : `<span class="badge bg-danger-subtle text-danger border border-danger-subtle">Depth ${comp.depth} (Indirect)</span>`;

    const pathLine = (!isDirect && comp.path && comp.path.length > 1)
        ? `<div class="mb-2 p-2 bg-white rounded border font-mono small text-secondary">
             <i class="fa-solid fa-arrow-right-long text-primary me-1"></i><strong>Propagation Path:</strong> ${escapeHtml(comp.path.join(" &rarr; "))}
           </div>`
        : '';

    return `
        <div class="card border ${isDirect ? 'border-warning-subtle' : 'border-danger-subtle'} shadow-sm">
            <div class="card-header bg-light py-2 d-flex justify-content-between align-items-center">
                <div class="d-flex align-items-center gap-2">
                    <span class="fw-bold text-dark fs-6">${escapeHtml(comp.name)}</span>
                    <span class="badge bg-secondary small">${escapeHtml(comp.type)}</span>
                </div>
                ${depthBadge}
            </div>
            <div class="card-body p-3">
                ${pathLine}
                <div class="row g-2 small">
                    <div class="col-md-6">
                        <div class="p-2 bg-light rounded border h-100">
                            <strong class="text-dark d-block mb-1">
                                <i class="fa-solid fa-circle-question text-info me-1"></i>1. Why it may be affected:
                            </strong>
                            <div class="text-secondary">${escapeHtml(comp.why_affected || 'Consumes output from changed stage.')}</div>
                        </div>
                    </div>
                    <div class="col-md-6">
                        <div class="p-2 bg-light rounded border h-100">
                            <strong class="text-dark d-block mb-1">
                                <i class="fa-solid fa-link text-primary me-1"></i>2. Connecting Dependency:
                            </strong>
                            <div class="text-secondary font-mono">${escapeHtml(comp.connecting_dependency || 'Directed edge')}</div>
                        </div>
                    </div>
                    <div class="col-md-4">
                        <div class="p-2 bg-light rounded border h-100 border-start border-danger border-2">
                            <strong class="text-danger d-block mb-1">
                                <i class="fa-solid fa-triangle-exclamation text-danger me-1"></i>3. What could go wrong:
                            </strong>
                            <div class="text-secondary">${escapeHtml(comp.what_could_go_wrong || 'Potential silent failure or runtime error.')}</div>
                        </div>
                    </div>
                    <div class="col-md-4">
                        <div class="p-2 bg-light rounded border h-100 border-start border-warning border-2">
                            <strong class="text-warning-emphasis d-block mb-1">
                                <i class="fa-solid fa-magnifying-glass text-warning me-1"></i>4. What should be checked:
                            </strong>
                            <div class="text-secondary">${escapeHtml(comp.what_should_be_checked || 'Verify input schema and metrics.')}</div>
                        </div>
                    </div>
                    <div class="col-md-4">
                        <div class="p-2 bg-light rounded border h-100 border-start border-success border-2">
                            <strong class="text-success d-block mb-1">
                                <i class="fa-solid fa-screwdriver-wrench text-success me-1"></i>5. Recommended action:
                            </strong>
                            <div class="text-secondary">${escapeHtml(comp.recommended_action || 'Re-validate component.')}</div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    `;
}

/**
 * Toggles the interactive Cytoscape Graph Canvas with highlighted nodes.
 */
function toggleGraphHighlight() {
    const card = document.getElementById("graphHighlightCard");
    const toggleText = document.getElementById("btnGraphToggleText");
    if (!card) return;

    if (card.style.display === "none") {
        card.style.display = "block";
        if (toggleText) toggleText.textContent = "Hide Pipeline Graph";
        if (currentImpactData) {
            renderImpactGraph(currentImpactData);
        }
    } else {
        card.style.display = "none";
        if (toggleText) toggleText.textContent = "Show Pipeline Graph";
    }
}

/**
 * Renders Cytoscape graph with Yellow=Changed, Red=Direct, Orange=Indirect, Grey=Unaffected.
 */
async function renderImpactGraph(impact) {
    const container = document.getElementById("impactCytoscapeContainer");
    if (!container) return;

    const targetId = impact.target_component.id;
    const directIds = new Set((impact.directly_affected || []).map(c => c.id));
    const indirectIds = new Set((impact.indirectly_affected || []).map(c => c.id));

    const pipeSelect = document.getElementById("selectPipelineFilter");
    const pid = pipeSelect ? pipeSelect.value : "";

    try {
        const url = pid ? `/api/graph?pipeline_id=${pid}` : "/api/graph";
        const resp = await fetch(url);
        const json = await resp.json();
        if (!resp.ok || json.status !== "success") return;

        const rawElements = json.data.elements;
        const cyElements = [];

        // Build nodes with custom impact classes
        (rawElements.nodes || []).forEach(node => {
            const nid = parseInt(node.data.id);
            let impactClass = "unaffected";
            if (nid === targetId) {
                impactClass = "changed";
            } else if (directIds.has(nid)) {
                impactClass = "directly-affected";
            } else if (indirectIds.has(nid)) {
                impactClass = "indirectly-affected";
            }

            cyElements.push({
                data: {
                    id: String(nid),
                    label: node.data.label || node.data.name,
                    type: node.data.type || ""
                },
                classes: impactClass
            });
        });

        // Build edges
        (rawElements.edges || []).forEach(edge => {
            const src = parseInt(edge.data.source);
            const dst = parseInt(edge.data.target);
            let edgeClass = "edge-normal";

            if (src === targetId || directIds.has(src)) {
                edgeClass = "edge-affected";
            }

            cyElements.push({
                data: {
                    id: edge.data.id || `${edge.data.source}_${edge.data.target}`,
                    source: String(edge.data.source),
                    target: String(edge.data.target)
                },
                classes: edgeClass
            });
        });

        if (impactCy) {
            impactCy.destroy();
        }

        impactCy = cytoscape({
            container: container,
            elements: cyElements,
            wheelSensitivity: 0.15,
            minZoom: 0.2,
            maxZoom: 3.0,
            boxSelectionEnabled: false,
            style: [
                {
                    selector: "node",
                    style: {
                        "shape": "round-rectangle",
                        "width": 185,
                        "height": 54,
                        "corner-radius": 8,
                        "label": "data(label)",
                        "text-valign": "center",
                        "text-halign": "center",
                        "text-wrap": "wrap",
                        "text-max-width": 160,
                        "font-size": "11px",
                        "font-family": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
                        "font-weight": "600",
                        "color": "#ffffff",
                        "background-color": "#64748b",
                        "border-width": 2,
                        "border-color": "#ffffff",
                        "shadow-blur": 6,
                        "shadow-color": "rgba(0,0,0,0.12)",
                        "shadow-offset-y": 2
                    }
                },
                {
                    selector: "node.changed",
                    style: {
                        "background-color": "#f59e0b",
                        "border-color": "#b45309",
                        "border-width": 3,
                        "shadow-blur": 16,
                        "shadow-color": "#f59e0b"
                    }
                },
                {
                    selector: "node.directly-affected",
                    style: {
                        "background-color": "#ef4444",
                        "border-color": "#b91c1c",
                        "border-width": 3,
                        "shadow-blur": 14,
                        "shadow-color": "#ef4444"
                    }
                },
                {
                    selector: "node.indirectly-affected",
                    style: {
                        "background-color": "#ea580c",
                        "border-color": "#c2410c",
                        "border-width": 3,
                        "shadow-blur": 12,
                        "shadow-color": "#ea580c"
                    }
                },
                {
                    selector: "node.unaffected",
                    style: {
                        "background-color": "#64748b",
                        "border-color": "#475569",
                        "border-width": 2
                    }
                },
                {
                    selector: "edge",
                    style: {
                        "width": 2.5,
                        "line-color": "#cbd5e1",
                        "target-arrow-color": "#cbd5e1",
                        "target-arrow-shape": "triangle",
                        "curve-style": "bezier",
                        "arrow-scale": 1.2
                    }
                },
                {
                    selector: "edge.edge-affected",
                    style: {
                        "width": 3.5,
                        "line-color": "#ef4444",
                        "target-arrow-color": "#ef4444"
                    }
                }
            ]
        });

        runImpactGraphLayout(impactCy, "LR");

    } catch (e) {
        console.error("Error rendering impact graph:", e);
    }
}

function runImpactGraphLayout(cyInstance, direction = "LR") {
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
            animationDuration: 250,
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
        const nodes = cyInstance.nodes();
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
        if (queue.length === 0 && nodes.length > 0) queue.push(nodes[0].id());

        const visited = new Set();
        while (queue.length > 0) {
            const u = queue.shift();
            visited.add(u);
            (adj[u] || []).forEach(v => {
                rank[v] = Math.max(rank[v] || 0, (rank[u] || 0) + 1);
                if (!visited.has(v)) queue.push(v);
            });
        }

        nodes.forEach(n => { if (!visited.has(n.id())) rank[n.id()] = 0; });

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
                    node.position({
                        x: startX + r * colSpacing,
                        y: startY + yOffset
                    });
                });
            });
        });

        cyInstance.fit(undefined, 40);
    }
}

function zoomInImpact() {
    if (impactCy) impactCy.zoom({ level: impactCy.zoom() * 1.25, renderedPosition: { x: impactCy.width() / 2, y: impactCy.height() / 2 } });
}

function zoomOutImpact() {
    if (impactCy) impactCy.zoom({ level: impactCy.zoom() * 0.8, renderedPosition: { x: impactCy.width() / 2, y: impactCy.height() / 2 } });
}

function fitImpactGraph() {
    if (impactCy) {
        impactCy.resize();
        impactCy.fit(undefined, 40);
    }
}

function resetImpactZoom() {
    if (impactCy) {
        impactCy.zoom(1.0);
        impactCy.center();
    }
}

function centerImpactGraph() {
    if (impactCy) {
        impactCy.center();
    }
}

function toggleImpactFullscreen() {
    const card = document.getElementById("impactCytoscapeContainer")?.closest(".card");
    if (!card) return;
    card.classList.toggle("graph-card-fullscreen");
    const isFull = card.classList.contains("graph-card-fullscreen");
    const icon = document.getElementById("impactFullscreenIcon");
    if (icon) {
        icon.className = isFull ? "fa-solid fa-minimize" : "fa-solid fa-maximize";
    }
    setTimeout(() => {
        if (impactCy) {
            impactCy.resize();
            impactCy.fit(undefined, 40);
        }
    }, 150);
}

/**
 * Scrolls to the What-If section.
 */
function scrollToWhatIf() {
    const el = document.getElementById("whatIfSection");
    if (el) el.scrollIntoView({ behavior: "smooth" });
}

/**
 * Extended What-If simulation dispatcher.
 */
async function executeExtendedWhatIf(simType) {
    const pipeSelect = document.getElementById("selectPipelineFilter");
    const pid = pipeSelect ? pipeSelect.value : null;

    let payload = {
        action: simType,
        pipeline_id: pid ? parseInt(pid) : null
    };

    if (simType === "component_failure") {
        const comp = document.getElementById("simFailComponent");
        if (!comp || !comp.value) return showToast("Select a component.", "warning");
        payload.component_id = parseInt(comp.value);
    } else if (simType === "component_removal") {
        const comp = document.getElementById("simRemoveComponent");
        if (!comp || !comp.value) return showToast("Select a component.", "warning");
        payload.component_id = parseInt(comp.value);
    } else if (simType === "component_change") {
        const comp = document.getElementById("simChangeComponent");
        const ct = document.getElementById("simChangeType");
        if (!comp || !comp.value) return showToast("Select a component.", "warning");
        payload.component_id = parseInt(comp.value);
        payload.change_type = ct ? ct.value : "Schema change";
    } else if (simType === "dependency_removal") {
        const src = document.getElementById("simDepRemSource");
        const dst = document.getElementById("simDepRemDest");
        if (!src || !dst || !src.value || !dst.value) return showToast("Select both components.", "warning");
        if (src.value === dst.value) return showToast("Source and destination must be different.", "warning");
        payload.source_id = parseInt(src.value);
        payload.destination_id = parseInt(dst.value);
    } else if (simType === "dependency_addition") {
        const src = document.getElementById("simDepAddSource");
        const dst = document.getElementById("simDepAddDest");
        if (!src || !dst || !src.value || !dst.value) return showToast("Select both components.", "warning");
        if (src.value === dst.value) return showToast("Source and destination must be different.", "warning");
        payload.source_id = parseInt(src.value);
        payload.destination_id = parseInt(dst.value);
    }

    try {
        const resp = await fetch("/api/what-if/extended", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const json = await resp.json();
        if (resp.ok && json.status === "success") {
            renderSimulationOutput(json.simulation);
            showToast("Simulation computed in-memory successfully!", "warning");
        } else {
            showToast(json.message || "Simulation failed.", "danger");
        }
    } catch (err) {
        showToast("Error running simulation: " + err.message, "danger");
    }
}

/**
 * Renders in-memory simulation outcome and updates the visual Cytoscape graph.
 */
function renderSimulationOutput(sim) {
    const panel = document.getElementById("simOutputPanel");
    if (!panel) return;
    panel.style.display = "block";

    document.getElementById("simOutputTitle").textContent = `Simulation: ${escapeHtml(sim.action_applied || sim.simulation_type || 'In-Memory Test')}`;

    // Milestone Badges
    const mRow = document.getElementById("simMilestoneRow");
    if (mRow && sim.milestone_availability) {
        mRow.innerHTML = sim.milestone_availability.map(m => {
            const isOk = m.reachable;
            return `
                <div class="col-md-4">
                    <div class="p-3 rounded border ${isOk ? 'bg-success-subtle border-success-subtle text-success-emphasis' : 'bg-danger-subtle border-danger-subtle text-danger-emphasis'}">
                        <div class="d-flex align-items-center gap-2 mb-1">
                            <i class="fa-solid ${isOk ? 'fa-circle-check text-success' : 'fa-circle-xmark text-danger'} fs-5"></i>
                            <span class="fw-bold">${escapeHtml(m.label)}</span>
                        </div>
                        <div class="small fw-semibold">${escapeHtml(m.status_text)}</div>
                    </div>
                </div>
            `;
        }).join("");
    } else if (mRow) {
        mRow.innerHTML = "";
    }

    // Detail breakdown
    const detail = document.getElementById("simDetailContent");
    if (detail) {
        const broken = sim.broken_downstream || sim.downstream_broken_components || [];
        const brokenHtml = broken.length === 0
            ? `<span class="text-success fw-bold">Zero broken downstream stages.</span>`
            : broken.map(b => `<span class="badge bg-danger text-white me-1 p-2">${escapeHtml(b.name || (typeof b === 'object' ? b.component_name || b.id : b))}</span>`).join(" ");

        detail.innerHTML = `
            <div class="mb-2"><strong>Notes:</strong> ${escapeHtml(sim.notes || sim.simulation_note || 'In-memory graph projection verified.')}</div>
            <div class="mb-2"><strong>Downstream Broken / Interrupted Stages:</strong><br>${brokenHtml}</div>
            <div class="d-flex align-items-center justify-content-between mt-3 pt-2 border-top">
                <span class="text-muted small fst-italic"><i class="fa-solid fa-lock text-secondary me-1"></i>Database pipeline remains 100% unaltered.</span>
                <button type="button" class="btn btn-sm btn-outline-primary" onclick="fitImpactGraph()">
                    <i class="fa-solid fa-expand me-1"></i> Focus Canvas on Graph
                </button>
            </div>
        `;
    }

    // Update and highlight graph canvas
    renderSimulationGraph(sim);

    panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

/**
 * Visualizes in-memory simulation on the Cytoscape graph canvas.
 */
async function renderSimulationGraph(sim) {
    const card = document.getElementById("graphHighlightCard");
    const toggleText = document.getElementById("btnGraphToggleText");
    if (card) {
        card.style.display = "block";
        if (toggleText) toggleText.textContent = "Hide Pipeline Graph";
    }

    const container = document.getElementById("impactCytoscapeContainer");
    if (!container) return;

    const targetComp = sim.knocked_out_component || sim.target_component || {};
    const targetId = targetComp.id ? parseInt(targetComp.id) : (sim.component_id ? parseInt(sim.component_id) : null);

    const broken = sim.broken_downstream || sim.downstream_broken_components || [];
    const brokenIds = new Set(
        broken.map(b => {
            if (typeof b === "object" && b !== null) return parseInt(b.id || b.component_id);
            return parseInt(b);
        }).filter(n => !isNaN(n))
    );

    const pipeSelect = document.getElementById("selectPipelineFilter");
    const pid = pipeSelect ? pipeSelect.value : "";

    try {
        const url = pid ? `/api/graph?pipeline_id=${pid}` : "/api/graph";
        const resp = await fetch(url);
        const json = await resp.json();
        if (!resp.ok || json.status !== "success") return;

        const rawElements = json.data.elements;
        const cyElements = [];

        // Build nodes with simulation highlighting
        (rawElements.nodes || []).forEach(node => {
            const nid = parseInt(node.data.id);
            let impactClass = "unaffected";
            if (nid === targetId) {
                impactClass = "changed";
            } else if (brokenIds.has(nid)) {
                impactClass = "directly-affected";
            }

            cyElements.push({
                data: {
                    id: String(nid),
                    label: node.data.label || node.data.name,
                    type: node.data.type || ""
                },
                classes: impactClass
            });
        });

        // Build edges
        (rawElements.edges || []).forEach(edge => {
            const src = parseInt(edge.data.source);
            const dst = parseInt(edge.data.target);
            let edgeClass = "edge-normal";

            if (src === targetId || brokenIds.has(src)) {
                edgeClass = "edge-affected";
            }

            cyElements.push({
                data: {
                    id: edge.data.id || `${edge.data.source}_${edge.data.target}`,
                    source: String(edge.data.source),
                    target: String(edge.data.target)
                },
                classes: edgeClass
            });
        });

        if (impactCy) {
            impactCy.destroy();
        }

        impactCy = cytoscape({
            container: container,
            elements: cyElements,
            wheelSensitivity: 0.15,
            minZoom: 0.2,
            maxZoom: 3.0,
            boxSelectionEnabled: false,
            style: [
                {
                    selector: "node",
                    style: {
                        "shape": "round-rectangle",
                        "width": 185,
                        "height": 54,
                        "corner-radius": 8,
                        "label": "data(label)",
                        "text-valign": "center",
                        "text-halign": "center",
                        "text-wrap": "wrap",
                        "text-max-width": 160,
                        "font-size": "11px",
                        "font-family": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
                        "font-weight": "600",
                        "color": "#ffffff",
                        "background-color": "#64748b",
                        "border-width": 2,
                        "border-color": "#ffffff",
                        "shadow-blur": 6,
                        "shadow-color": "rgba(0,0,0,0.12)",
                        "shadow-offset-y": 2
                    }
                },
                {
                    selector: "node.changed",
                    style: {
                        "background-color": "#f59e0b",
                        "border-color": "#b45309",
                        "border-width": 3,
                        "shadow-blur": 16,
                        "shadow-color": "#f59e0b"
                    }
                },
                {
                    selector: "node.directly-affected",
                    style: {
                        "background-color": "#ef4444",
                        "border-color": "#b91c1c",
                        "border-width": 3,
                        "shadow-blur": 14,
                        "shadow-color": "#ef4444"
                    }
                },
                {
                    selector: "node.unaffected",
                    style: {
                        "background-color": "#64748b",
                        "border-color": "#475569",
                        "border-width": 2
                    }
                },
                {
                    selector: "edge",
                    style: {
                        "width": 2.5,
                        "line-color": "#cbd5e1",
                        "target-arrow-color": "#cbd5e1",
                        "target-arrow-shape": "triangle",
                        "curve-style": "bezier",
                        "arrow-scale": 1.2
                    }
                },
                {
                    selector: "edge.edge-affected",
                    style: {
                        "width": 3.5,
                        "line-color": "#ef4444",
                        "target-arrow-color": "#ef4444"
                    }
                }
            ]
        });

        runImpactGraphLayout(impactCy, "LR");

    } catch (e) {
        console.error("Error rendering simulation graph:", e);
    }
}

/**
 * Critical Components Leaderboard loader.
 */
async function loadCriticalComponents() {
    const tbody = document.getElementById("criticalComponentsTableBody");
    if (!tbody) return;

    try {
        const response = await fetch("/api/critical-components");
        const json = await response.json();

        if (response.ok && json.status === "success") {
            const list = json.data;
            if (list.length === 0) {
                tbody.innerHTML = `<tr><td colspan="6" class="text-center py-4 text-muted">No components found.</td></tr>`;
                return;
            }

            tbody.innerHTML = list.map((item, idx) => {
                let badgeClass = "bg-success-subtle text-success border border-success-subtle";
                if (item.impact_level === "High") {
                    badgeClass = "bg-danger-subtle text-danger border border-danger-subtle";
                } else if (item.impact_level === "Medium") {
                    badgeClass = "bg-warning-subtle text-warning border border-warning-subtle";
                }

                return `
                    <tr>
                        <td class="font-mono text-muted">#${idx + 1}</td>
                        <td class="fw-bold text-dark">${escapeHtml(item.component_name)}</td>
                        <td><span class="badge bg-light text-secondary border small">${escapeHtml(item.component_type)}</span></td>
                        <td>
                            <span class="fs-5 fw-bold font-mono ${item.downstream_count >= 4 ? 'text-danger' : (item.downstream_count >= 2 ? 'text-warning' : 'text-success')}">
                                ${item.downstream_count}
                            </span>
                            <span class="text-secondary small">downstream stages</span>
                        </td>
                        <td>
                            <span class="badge ${badgeClass} px-2 py-1">
                                ${item.impact_level} Impact
                            </span>
                        </td>
                        <td class="text-end">
                            <button class="btn btn-sm btn-outline-primary" onclick="quickAnalyzeComponent(${item.component_id})">
                                <i class="fa-solid fa-bullseye me-1"></i> Analyze
                            </button>
                        </td>
                    </tr>
                `;
            }).join("");
        }
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="6" class="text-danger text-center py-4">Error loading critical components: ${escapeHtml(err.message)}</td></tr>`;
    }
}

function quickAnalyzeComponent(cid) {
    const select = document.getElementById("selectImpactComponent");
    if (select) {
        select.value = cid;
        executeImpactEvaluation();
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
