// =========================================================================
// AI Data Lineage & Dependency Tracker - Algorithms Studio Script
// =========================================================================

document.addEventListener("DOMContentLoaded", () => {
    // Auto-load Warshall when tab is first active
    loadWarshallAlgorithm();

    // Listen to tab changes to lazy-load relevant algorithms
    document.getElementById("toposort-tab")?.addEventListener("shown.bs.tab", () => loadTopologicalSort());
    document.getElementById("cycles-tab")?.addEventListener("shown.bs.tab", () => loadCycleDetection());
    document.getElementById("relations-tab")?.addEventListener("shown.bs.tab", () => loadRelationAnalysis());
    document.getElementById("sets-tab")?.addEventListener("shown.bs.tab", () => loadSetOperations());
});

// =========================================================================
// 1. WARSHALL'S ALGORITHM & TRANSITIVE CLOSURE
// =========================================================================

async function loadWarshallAlgorithm() {
    const initContainer = document.getElementById("initialMatrixContainer");
    const closureContainer = document.getElementById("closureMatrixContainer");
    const newEdgesContainer = document.getElementById("warshallNewEdgesContainer");
    const stepsAccordion = document.getElementById("warshallStepsAccordion");

    if (initContainer) initContainer.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Computing Warshall matrix...`;

    try {
        const response = await fetch("/api/warshall?steps=true");
        const json = await response.json();

        if (response.ok && json.status === "success") {
            const data = json.data;
            const names = data.node_names;

            // Render Initial Matrix W^(0)
            initContainer.innerHTML = renderMatrixHtml(names, data.initial_matrix, "W^(0)");

            // Render Closure Matrix W^(n)
            closureContainer.innerHTML = renderMatrixHtml(names, data.closure_matrix, "W^(n)", data.initial_matrix);

            // Render Newly Discovered Transitive Edges
            if (data.new_transitive_edges.length === 0) {
                newEdgesContainer.innerHTML = `<div class="text-muted small">No indirect transitive connections discovered. All reachability is direct or disconnected.</div>`;
            } else {
                newEdgesContainer.innerHTML = data.new_transitive_edges.map(e => `
                    <span class="badge bg-dark border border-success text-success px-3 py-2 font-mono" style="font-size: 0.78rem;">
                        <i class="fa-solid fa-arrow-right-long text-success me-1"></i> ${escapeHtml(e.source_name)} &xrarr; ${escapeHtml(e.destination_name)}
                    </span>
                `).join("");
            }

            // Render Step Accordion
            if (stepsAccordion && data.intermediate_steps) {
                stepsAccordion.innerHTML = data.intermediate_steps.map((step, idx) => `
                    <div class="accordion-item bg-dark border-secondary-subtle">
                        <h2 class="accordion-header" id="headingStep${step.step}">
                            <button class="accordion-button collapsed bg-dark text-white shadow-none" type="button" data-bs-toggle="collapse" data-bs-target="#collapseStep${step.step}" aria-expanded="false">
                                <span class="badge bg-info-subtle text-info border border-info-subtle font-mono me-2">Step k = ${step.step}</span>
                                <span>Intermediate Vertex: <strong>${escapeHtml(step.intermediate_vertex)}</strong></span>
                                <span class="ms-auto badge ${step.new_connections_count > 0 ? 'bg-success-subtle text-success' : 'bg-secondary'} font-mono me-3">
                                    +${step.new_connections_count} path(s)
                                </span>
                            </button>
                        </h2>
                        <div id="collapseStep${step.step}" class="accordion-collapse collapse" data-bs-parent="#warshallStepsAccordion">
                            <div class="accordion-body border-top border-secondary-subtle small text-secondary">
                                ${step.new_connections_count > 0
                                    ? `<div class="mb-2 text-white">Paths enabled through ${escapeHtml(step.intermediate_vertex)}:</div>` +
                                      step.new_connections.map(c => `<div>&bull; <strong>${escapeHtml(c.from_name)}</strong> &xrarr; <strong>${escapeHtml(c.to_name)}</strong> (via ${escapeHtml(c.via)})</div>`).join("")
                                    : `<div class="text-muted">No new reachability pairs introduced by vertex ${escapeHtml(step.intermediate_vertex)}.</div>`
                                }
                            </div>
                        </div>
                    </div>
                `).join("");
            }

            showToast("Warshall algorithm completed successfully!", "success");
        } else {
            showToast(json.message || "Failed to execute Warshall algorithm.", "danger");
        }
    } catch (err) {
        showToast("Error loading Warshall algorithm: " + err.message, "danger");
    }
}

function renderMatrixHtml(labels, matrix, title, baseMatrix = null) {
    if (!matrix || matrix.length === 0) return `<div class="text-muted small">Matrix is empty.</div>`;

    const n = labels.length;
    let html = `<table class="table table-sm table-bordered text-center align-middle font-mono small mb-0" style="table-layout: fixed;">`;
    
    // Header Row
    html += `<thead class="bg-secondary-subtle"><tr><th style="width: 80px;" class="text-muted">From \\ To</th>`;
    for (let j = 0; j < n; j++) {
        html += `<th title="${escapeHtml(labels[j])}" style="font-size: 0.68rem; max-width: 70px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${j + 1}</th>`;
    }
    html += `</tr></thead><tbody>`;

    // Matrix Rows
    for (let i = 0; i < n; i++) {
        html += `<tr>`;
        html += `<th class="text-start text-muted px-2" title="${escapeHtml(labels[i])}" style="font-size: 0.68rem; max-width: 80px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${i + 1}. ${escapeHtml(labels[i])}</th>`;
        for (let j = 0; j < n; j++) {
            const val = matrix[i][j];
            let cellClass = "text-muted";
            if (val === 1) {
                if (baseMatrix && baseMatrix[i][j] === 0) {
                    // Newly introduced transitive 1
                    cellClass = "bg-success text-white fw-bold";
                } else {
                    cellClass = "bg-info-subtle text-info fw-bold";
                }
            }
            html += `<td class="${cellClass}">${val}</td>`;
        }
        html += `</tr>`;
    }

    html += `</tbody></table>`;
    return html;
}

// =========================================================================
// 2. KAHN'S TOPOLOGICAL SORTING
// =========================================================================

async function loadTopologicalSort() {
    const resultBox = document.getElementById("topoSortResultBox");
    const stepsContainer = document.getElementById("topoStepsContainer");
    if (!resultBox) return;

    resultBox.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Computing topological sort...`;

    try {
        const response = await fetch("/api/topological-sort");
        const json = await response.json();
        const data = json.data;

        if (json.status === "success" && data.success) {
            resultBox.innerHTML = `
                <div class="alert alert-success bg-success-subtle border-success text-success-emphasis mb-3">
                    <h6 class="alert-heading fw-bold mb-1"><i class="fa-solid fa-circle-check me-1"></i> Valid Pipeline Execution Order:</h6>
                    <div class="small mb-2">The dependency graph is a valid DAG. Stages can execute in the following sequential order without violating prerequisites:</div>
                    <div class="d-flex flex-wrap align-items-center gap-2 mt-2">
                        ${data.order.map((item, idx) => `
                            <span class="badge bg-dark border border-success text-white p-2 font-mono">
                                <span class="text-success me-1">#${idx + 1}</span> ${escapeHtml(item.name)}
                            </span>
                            ${idx < data.order.length - 1 ? '<i class="fa-solid fa-arrow-right text-success small"></i>' : ''}
                        `).join("")}
                    </div>
                </div>
            `;

            if (stepsContainer && data.steps) {
                stepsContainer.innerHTML = data.steps.map(s => `
                    <div class="p-2 rounded bg-dark border border-secondary-subtle d-flex justify-content-between align-items-center small">
                        <div>
                            <span class="badge bg-secondary font-mono me-2">Step ${s.step}</span>
                            <span class="text-white">${escapeHtml(s.action)}</span>
                            <div class="text-muted" style="font-size: 0.75rem;">${escapeHtml(s.description)}</div>
                        </div>
                    </div>
                `).join("");
            }
        } else {
            // Cycle detected!
            resultBox.innerHTML = `
                <div class="alert alert-danger bg-danger-subtle border-danger text-danger-emphasis mb-3">
                    <h6 class="alert-heading fw-bold mb-1"><i class="fa-solid fa-triangle-exclamation me-1"></i> Topological Sorting Failed:</h6>
                    <p class="small mb-1">${escapeHtml(data.message)}</p>
                    ${data.unresolved_components ? `<div class="small fw-semibold">Unresolved circular components: ${escapeHtml(data.unresolved_components.join(", "))}</div>` : ''}
                </div>
            `;
            if (stepsContainer) stepsContainer.innerHTML = `<div class="text-muted small">Algorithm halted due to circular dependency.</div>`;
        }
    } catch (err) {
        resultBox.innerHTML = `<div class="text-danger small">Error running topological sort: ${escapeHtml(err.message)}</div>`;
    }
}

// =========================================================================
// 3. CYCLE DETECTION (3-COLOR DFS)
// =========================================================================

async function loadCycleDetection() {
    const resultBox = document.getElementById("cycleResultBox");
    if (!resultBox) return;

    resultBox.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Analyzing graph for cycles...`;

    try {
        const response = await fetch("/api/cycles");
        const json = await response.json();
        const data = json.data;

        if (response.ok && json.status === "success") {
            if (data.has_cycle) {
                resultBox.innerHTML = `
                    <div class="alert alert-danger bg-danger-subtle border-danger text-danger-emphasis">
                        <div class="d-flex align-items-center gap-2 mb-2">
                            <i class="fa-solid fa-triangle-exclamation fs-4"></i>
                            <h5 class="mb-0 fw-bold">Dependency Cycle Detected (${data.cycles_count} Loop(s))</h5>
                        </div>
                        <p class="small mb-3">The dependency graph violates the DAG (Directed Acyclic Graph) property.</p>
                        <div class="d-flex flex-column gap-2">
                            ${data.cycles.map(c => `
                                <div class="p-2 rounded bg-dark border border-danger font-mono text-danger small">
                                    <i class="fa-solid fa-arrows-spin me-1"></i> ${escapeHtml(c.cycle_string)}
                                </div>
                            `).join("")}
                        </div>
                    </div>
                `;
            } else {
                resultBox.innerHTML = `
                    <div class="alert alert-success bg-success-subtle border-success text-success-emphasis">
                        <div class="d-flex align-items-center gap-2 mb-1">
                            <i class="fa-solid fa-circle-check fs-4"></i>
                            <h5 class="mb-0 fw-bold">Valid Directed Acyclic Graph (DAG)</h5>
                        </div>
                        <p class="small mb-0">No circular dependency loops detected across the pipeline. All data flows forward acyclically.</p>
                    </div>
                `;
            }
        }
    } catch (err) {
        resultBox.innerHTML = `<div class="text-danger small">Error detecting cycles: ${escapeHtml(err.message)}</div>`;
    }
}

// =========================================================================
// 4. RELATION PROPERTIES (R)
// =========================================================================

async function loadRelationAnalysis() {
    const summaryBox = document.getElementById("relationSummaryBox");
    const tbody = document.getElementById("relationPropertiesTableBody");
    if (!tbody) return;

    tbody.innerHTML = `<tr><td colspan="4" class="text-center py-4 text-muted"><span class="spinner-border spinner-border-sm me-2"></span>Evaluating binary relation properties...</td></tr>`;

    try {
        const response = await fetch("/api/relation-analysis");
        const json = await response.json();
        const data = json.data;

        if (response.ok && json.status === "success") {
            if (summaryBox) {
                summaryBox.innerHTML = `
                    <div class="p-3 rounded bg-dark border border-secondary-subtle mb-3 d-flex justify-content-between align-items-center">
                        <div>
                            <span class="text-white fw-bold">Relation Classification:</span>
                            <span class="badge ${data.is_equivalence_relation ? 'bg-success' : 'bg-danger'} ms-2">
                                ${data.is_equivalence_relation ? 'Equivalence Relation' : 'NOT an Equivalence Relation'}
                            </span>
                            <div class="text-secondary small mt-1">${escapeHtml(data.equivalence_summary)}</div>
                        </div>
                        <span class="badge bg-dark border border-secondary text-info font-mono">|R| = ${data.total_relation_pairs} Edges</span>
                    </div>
                `;
            }

            tbody.innerHTML = data.properties.map(p => `
                <tr>
                    <td class="fw-bold text-white">${escapeHtml(p.property)}</td>
                    <td class="font-mono text-info small">${escapeHtml(p.formal_definition)}</td>
                    <td>
                        <span class="badge ${p.holds ? 'bg-success-subtle text-success border border-success-subtle' : 'bg-danger-subtle text-danger border border-danger-subtle'}">
                            ${p.holds ? 'Holds (True)' : 'Fails (False)'}
                        </span>
                    </td>
                    <td class="text-secondary small">${escapeHtml(p.explanation)}</td>
                </tr>
            `).join("");
        }
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="4" class="text-danger text-center py-4">Error: ${escapeHtml(err.message)}</td></tr>`;
    }
}

// =========================================================================
// 5. SET THEORY OPERATIONS
// =========================================================================

async function loadSetOperations() {
    const baseContainer = document.getElementById("baseSetsContainer");
    const opsContainer = document.getElementById("setOpsContainer");
    if (!baseContainer) return;

    baseContainer.innerHTML = `<span class="spinner-border spinner-border-sm me-2 text-info"></span>Loading mathematical sets...`;

    try {
        const response = await fetch("/api/set-analysis");
        const json = await response.json();
        const data = json.data;

        if (response.ok && json.status === "success") {
            // Render Base Sets
            baseContainer.innerHTML = Object.keys(data.base_sets).map(key => {
                const s = data.base_sets[key];
                return `
                    <div class="col-md-4">
                        <div class="p-3 rounded bg-dark border border-secondary-subtle h-100">
                            <div class="d-flex justify-content-between align-items-center mb-1">
                                <span class="fw-bold text-white">${escapeHtml(s.name)}</span>
                                <span class="badge bg-primary-subtle text-primary font-mono">|${s.symbol}| = ${s.cardinality}</span>
                            </div>
                            <div class="text-muted small mb-2">${escapeHtml(s.description)}</div>
                            <div class="d-flex flex-wrap gap-1">
                                ${s.elements.map(e => `<span class="badge bg-secondary" style="font-size: 0.68rem;">${escapeHtml(e.name)}</span>`).join("")}
                            </div>
                        </div>
                    </div>
                `;
            }).join("");

            // Render Set Operations
            if (opsContainer) {
                opsContainer.innerHTML = data.operations.map(op => `
                    <div class="p-3 rounded bg-dark border border-secondary-subtle">
                        <div class="d-flex justify-content-between align-items-center mb-1">
                            <div>
                                <span class="fw-bold text-info fs-5 font-mono">${escapeHtml(op.operation)}</span>
                                <span class="text-white fw-semibold ms-2">&mdash; ${escapeHtml(op.name)}</span>
                            </div>
                            <span class="badge bg-success-subtle text-success border border-success-subtle font-mono">Cardinality: ${op.cardinality}</span>
                        </div>
                        <div class="text-muted font-mono small mb-2">${escapeHtml(op.formula)} &bull; ${escapeHtml(op.description)}</div>
                        <div class="d-flex flex-wrap gap-1">
                            ${op.elements.length > 0
                                ? op.elements.map(e => `<span class="badge bg-secondary-subtle text-white border border-secondary" style="font-size: 0.72rem;">${escapeHtml(e.name)}</span>`).join("")
                                : `<span class="text-muted small fst-italic">&empty; (Empty Set)</span>`
                            }
                        </div>
                    </div>
                `).join("");
            }
        }
    } catch (err) {
        baseContainer.innerHTML = `<div class="text-danger small">Error loading set operations: ${escapeHtml(err.message)}</div>`;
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
