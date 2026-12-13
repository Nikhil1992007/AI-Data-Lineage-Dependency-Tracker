/**
 * Dataset Management JavaScript
 * AI Data Lineage & Dependency Tracker - End-Sem Extension
 */

"use strict";

// ============================================================
// State
// ============================================================
let allDatasets = [];
let selectedFile = null;

// ============================================================
// Init
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
    loadDatasets();

    // Real-time search
    document.getElementById("searchDataset").addEventListener("input", debounce(applyFilters, 300));
    document.getElementById("filterSource").addEventListener("change", applyFilters);
    document.getElementById("filterStatus").addEventListener("change", applyFilters);
    document.getElementById("filterVersion").addEventListener("change", applyFilters);
});

function debounce(fn, delay) {
    let t;
    return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), delay); };
}

// ============================================================
// Load Datasets
// ============================================================
async function loadDatasets() {
    try {
        const res = await fetch("/api/datasets");
        const data = await res.json();
        if (data.status === "success") {
            allDatasets = data.datasets || [];
            renderDatasets(allDatasets);
            updateStats(allDatasets);
        } else {
            showError("Failed to load datasets: " + data.message);
            showEmptyState();
        }
    } catch (err) {
        showError("Network error loading datasets.");
        showEmptyState();
    }
}

// ============================================================
// Render Datasets as Cards
// ============================================================
function renderDatasets(datasets) {
    const grid = document.getElementById("datasetGrid");
    const loading = document.getElementById("datasetLoadingState");
    const empty = document.getElementById("datasetEmptyState");

    if (loading) loading.remove();
    document.getElementById("datasetsCountBadge").textContent = datasets.length;

    if (datasets.length === 0) {
        grid.innerHTML = "";
        empty.classList.remove("d-none");
        return;
    }

    empty.classList.add("d-none");

    grid.innerHTML = datasets.map(ds => {
        const statusClass = {
            "Active": "status-loaded",
            "Testing": "status-error",
            "Deprecated": "status-not-found",
            "Archived": "status-not-found"
        }[ds.status] || "status-error";

        const cols = ds.columns_list_parsed || [];
        const colsDisplay = cols.slice(0, 5).join(", ") + (cols.length > 5 ? ` +${cols.length - 5} more` : "");

        const sizeDisplay = ds.file_size_display || formatBytes(ds.file_size_bytes || 0);

        return `
        <div class="col-12 col-lg-6">
            <div class="glass-card p-4 h-100 dataset-card" style="transition: transform 0.2s ease, border-color 0.2s ease;"
                 onmouseenter="this.style.transform='translateY(-3px)'"
                 onmouseleave="this.style.transform='translateY(0)'">
                <!-- Header -->
                <div class="d-flex align-items-start justify-content-between mb-3">
                    <div class="d-flex align-items-center gap-3">
                        <div class="rounded-2 p-2" style="background: rgba(6, 182, 212, 0.15); color: #22d3ee; width: 44px; height: 44px; display: flex; align-items: center; justify-content: center;">
                            <i class="fa-solid fa-database fa-lg"></i>
                        </div>
                        <div>
                            <h6 class="text-white fw-bold mb-0">${escHtml(ds.dataset_name)}</h6>
                            <span class="text-muted small">${escHtml(ds.file_name)}</span>
                        </div>
                    </div>
                    <span class="status-pill ${statusClass}">
                        <span class="status-dot"></span>${escHtml(ds.status)}
                    </span>
                </div>

                <!-- Meta Row -->
                <div class="d-flex flex-wrap gap-2 mb-3">
                    <span class="badge bg-dark border border-secondary-subtle text-secondary small font-mono">
                        <i class="fa-solid fa-table-rows me-1 text-primary"></i>${(ds.row_count || 0).toLocaleString()} rows
                    </span>
                    <span class="badge bg-dark border border-secondary-subtle text-secondary small font-mono">
                        <i class="fa-solid fa-columns me-1 text-info"></i>${ds.column_count || 0} cols
                    </span>
                    <span class="badge bg-dark border border-secondary-subtle text-secondary small">
                        <i class="fa-solid fa-hard-drive me-1 text-success"></i>${sizeDisplay}
                    </span>
                    <span class="badge bg-dark border border-secondary-subtle text-secondary small">
                        <i class="fa-brands fa-kaggle me-1 text-warning"></i>${escHtml(ds.source || 'Unknown')}
                    </span>
                    <span class="badge bg-dark border border-secondary-subtle text-secondary small font-mono">
                        v${escHtml(ds.version || '1.0')}
                    </span>
                </div>

                <!-- Description -->
                <p class="text-secondary small mb-2" style="min-height: 36px; line-clamp: 2;">
                    ${escHtml(ds.description || "No description provided.")}
                </p>

                <!-- Column Preview -->
                ${cols.length > 0 ? `
                <div class="p-2 rounded bg-dark border border-secondary-subtle mb-3">
                    <div class="text-muted" style="font-size: 0.72rem; font-family: 'Fira Code', monospace; overflow: hidden; white-space: nowrap; text-overflow: ellipsis;">
                        <i class="fa-solid fa-brackets-curly text-info me-1"></i>${escHtml(colsDisplay)}
                    </div>
                </div>` : ""}

                <!-- Pipeline Actions Bar (Requirement 2) -->
                <div class="p-2 rounded bg-dark border border-secondary-subtle mb-3 d-flex flex-wrap align-items-center justify-content-between gap-2">
                    <div class="d-flex align-items-center gap-1 small text-secondary">
                        <i class="fa-solid fa-diagram-project text-info"></i>
                        <span>Pipeline:</span>
                        ${ds.pipeline_name ? `<span class="badge bg-primary-subtle text-primary border border-primary-subtle font-mono">${escHtml(ds.pipeline_name)} (v${ds.pipeline_version || 1})</span>` : `<span class="badge bg-secondary-subtle text-secondary">No pipeline</span>`}
                    </div>
                    <div class="d-flex align-items-center gap-1 flex-wrap">
                        ${ds.pipeline_id ? `
                            <a href="/graph?pipeline_id=${ds.pipeline_id}" class="btn btn-xs btn-warning text-dark fw-bold" title="View Graph directly in Lineage Tracker">
                                <i class="fa-solid fa-diagram-project me-1"></i> View Graph
                            </a>
                            <a href="/pipelines?id=${ds.pipeline_id}&mode=view" class="btn btn-xs btn-outline-info" title="View Pipeline">
                                <i class="fa-solid fa-eye me-1"></i> View Pipeline
                            </a>
                            <a href="/pipelines?id=${ds.pipeline_id}&mode=edit" class="btn btn-xs btn-primary-gradient" title="Edit Pipeline">
                                <i class="fa-solid fa-pen-to-square me-1"></i> Edit
                            </a>
                        ` : `
                            <a href="/pipelines?dataset_id=${ds.dataset_id}&mode=create" class="btn btn-xs btn-success" title="Create Dedicated Pipeline">
                                <i class="fa-solid fa-plus me-1"></i> Create Pipeline
                            </a>
                        `}
                    </div>
                </div>

                <!-- Component Link & Data Actions -->
                <div class="d-flex align-items-center justify-content-between">
                    <span class="text-muted" style="font-size: 0.75rem;">
                        <i class="fa-solid fa-circle-nodes me-1 text-indigo"></i>
                        Component ID: <code class="text-info">${ds.component_id}</code>
                    </span>
                    <div class="d-flex gap-2">
                        <button class="btn btn-sm btn-secondary-outline" onclick="openCompareDatasetsModal(${ds.dataset_id})" title="Compare Dataset Differences">
                            <i class="fa-solid fa-code-compare text-warning"></i>
                        </button>
                        <button class="btn btn-sm btn-secondary-outline" onclick="openPreview(${ds.dataset_id})" title="Preview Data">
                            <i class="fa-solid fa-table-cells"></i>
                        </button>
                        <button class="btn btn-sm btn-secondary-outline" onclick="openEditModal(${ds.dataset_id})" title="Edit">
                            <i class="fa-solid fa-pen-to-square"></i>
                        </button>
                        <button class="btn btn-sm" style="background: rgba(244,63,94,0.1); border: 1px solid rgba(244,63,94,0.3); color: #fb7185;"
                                onclick="confirmDeleteDataset(${ds.dataset_id}, '${escHtml(ds.dataset_name)}')" title="Delete">
                            <i class="fa-solid fa-trash-can"></i>
                        </button>
                    </div>
                </div>
            </div>
        </div>`;
    }).join("");
}

// ============================================================
// Statistics
// ============================================================
function updateStats(datasets) {
    document.getElementById("statTotalDatasets").textContent = datasets.length;

    const totalRows = datasets.reduce((sum, ds) => sum + (ds.row_count || 0), 0);
    document.getElementById("statTotalRows").textContent = totalRows.toLocaleString();

    const totalBytes = datasets.reduce((sum, ds) => sum + (ds.file_size_bytes || 0), 0);
    document.getElementById("statTotalSize").textContent = formatBytes(totalBytes);

    const activeCount = datasets.filter(ds => ds.status === "Active").length;
    document.getElementById("statActiveCount").textContent = activeCount;
}

// ============================================================
// Filters
// ============================================================
function applyFilters() {
    const search = document.getElementById("searchDataset").value.toLowerCase().trim();
    const source = document.getElementById("filterSource").value;
    const status = document.getElementById("filterStatus").value;
    const version = document.getElementById("filterVersion").value;

    let filtered = allDatasets.filter(ds => {
        const matchSearch = !search || [ds.dataset_name, ds.description, ds.file_name]
            .some(f => (f || "").toLowerCase().includes(search));
        const matchSource = !source || ds.source === source;
        const matchStatus = !status || ds.status === status;
        const matchVersion = !version || ds.version === version;
        return matchSearch && matchSource && matchStatus && matchVersion;
    });

    renderDatasets(filtered);
}

// ============================================================
// Upload Modal
// ============================================================
function openUploadModal() {
    selectedFile = null;
    document.getElementById("csvFileInput").value = "";
    document.getElementById("selectedFileInfo").classList.add("d-none");
    document.getElementById("uploadProgress").classList.add("d-none");
    document.getElementById("uploadProfileResult").classList.add("d-none");
    document.getElementById("uploadDatasetName").value = "";
    document.getElementById("uploadDatasetDescription").value = "";
    document.getElementById("uploadDatasetVersion").value = "1.0";
    
    // Populate base dataset select if present
    const baseSel = document.getElementById("uploadBaseDatasetSelect");
    if (baseSel) {
        baseSel.innerHTML = '<option value="">-- No, upload as new standalone dataset --</option>' +
            allDatasets.map(d => `<option value="${d.dataset_id}">${escHtml(d.dataset_name)} (v${d.version || '1.0'}) [${d.pipeline_name ? escHtml(d.pipeline_name) : 'No Pipeline'}]</option>`).join("");
        baseSel.value = "";
    }

    new bootstrap.Modal(document.getElementById("uploadDatasetModal")).show();
}

function onUploadBaseDatasetChange() {
    const baseSel = document.getElementById("uploadBaseDatasetSelect");
    if (!baseSel) return;
    const baseId = baseSel.value;
    if (!baseId) return;

    const baseDs = allDatasets.find(d => String(d.dataset_id) === String(baseId));
    if (baseDs) {
        document.getElementById("uploadDatasetName").value = baseDs.dataset_name;
        document.getElementById("uploadDatasetSource").value = baseDs.source || "User Upload";
        document.getElementById("uploadDatasetDescription").value = `Updated version of ${baseDs.dataset_name}.`;
        
        let curVer = parseFloat(baseDs.version || "1.0");
        let nextVer = isNaN(curVer) ? "2.0" : (curVer + 1.0).toFixed(1);
        document.getElementById("uploadDatasetVersion").value = nextVer;
    }
}

function handleDragOver(e) {
    e.preventDefault();
    e.stopPropagation();
    document.getElementById("dropZone").style.borderColor = "rgba(99,102,241,0.8)";
    document.getElementById("dropZone").style.background = "rgba(99,102,241,0.12)";
}

function handleDragLeave(e) {
    document.getElementById("dropZone").style.borderColor = "rgba(99,102,241,0.4)";
    document.getElementById("dropZone").style.background = "rgba(99,102,241,0.05)";
}

function handleFileDrop(e) {
    e.preventDefault();
    handleDragLeave(e);
    const files = e.dataTransfer.files;
    if (files.length > 0) processFileSelection(files[0]);
}

function handleFileSelect(e) {
    const files = e.target.files;
    if (files.length > 0) processFileSelection(files[0]);
}

function processFileSelection(file) {
    if (!file.name.endsWith(".csv")) {
        showToast("Only CSV files are supported.", "danger");
        return;
    }
    selectedFile = file;
    document.getElementById("selectedFileName").textContent = file.name + " (" + formatBytes(file.size) + ")";
    document.getElementById("selectedFileInfo").classList.remove("d-none");
    document.getElementById("uploadProfileResult").classList.add("d-none");

    // Auto-fill name from filename
    if (!document.getElementById("uploadDatasetName").value) {
        const name = file.name.replace(".csv", "").replace(/_/g, " ").replace(/-/g, " ");
        document.getElementById("uploadDatasetName").value = name.split(" ").map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
    }
}

async function submitUpload() {
    if (!selectedFile) {
        showToast("Please select a CSV file first.", "warning");
        return;
    }
    const name = document.getElementById("uploadDatasetName").value.trim();
    if (!name) {
        showToast("Dataset Name is required.", "warning");
        return;
    }

    const btn = document.getElementById("uploadSubmitBtn");
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span> Uploading...';

    // Show progress
    const progress = document.getElementById("uploadProgress");
    const progressBar = document.getElementById("uploadProgressBar");
    const progressPct = document.getElementById("uploadProgressPct");
    progress.classList.remove("d-none");

    // Simulate progress animation
    let pct = 0;
    const interval = setInterval(() => {
        pct = Math.min(pct + Math.random() * 15, 85);
        progressBar.style.width = pct + "%";
        progressPct.textContent = Math.round(pct) + "%";
    }, 200);

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("dataset_name", name);
    formData.append("description", document.getElementById("uploadDatasetDescription").value.trim());
    formData.append("source", document.getElementById("uploadDatasetSource").value);
    formData.append("version", document.getElementById("uploadDatasetVersion").value.trim());
    formData.append("status", document.getElementById("uploadDatasetStatus").value);

    const baseDatasetSelect = document.getElementById("uploadBaseDatasetSelect");
    if (baseDatasetSelect && baseDatasetSelect.value) {
        formData.append("base_dataset_id", baseDatasetSelect.value);
    }

    try {
        const res = await fetch("/api/datasets/upload", {
            method: "POST",
            body: formData
        });
        const data = await res.json();

        clearInterval(interval);
        progressBar.style.width = "100%";
        progressPct.textContent = "100%";

        if (data.status === "success") {
            // Show profile result
            const p = data.profile;
            document.getElementById("profileRowCount").textContent = (p.row_count || 0).toLocaleString();
            document.getElementById("profileColCount").textContent = p.column_count || 0;
            document.getElementById("profileFileSize").textContent = formatBytes(p.file_size_bytes || 0);
            document.getElementById("profileColumns").textContent = (p.columns || []).join(", ");
            document.getElementById("uploadProfileResult").classList.remove("d-none");

            showToast(data.message, "success");

            if (data.comparison) {
                setTimeout(() => {
                    const uploadModalEl = document.getElementById("uploadDatasetModal");
                    const bsModal = bootstrap.Modal.getInstance(uploadModalEl);
                    if (bsModal) bsModal.hide();
                    loadDatasets();

                    // Open comparison & advice modal directly
                    renderComparisonData(data.comparison, data.impact, data.advice, data.pipeline_id);
                    new bootstrap.Modal(document.getElementById("compareDatasetsModal")).show();
                }, 1200);
            } else {
                setTimeout(() => {
                    bootstrap.Modal.getInstance(document.getElementById("uploadDatasetModal")).hide();
                    loadDatasets();
                }, 1800);
            }
        } else {
            showToast(data.message || "Upload failed.", "danger");
            progress.classList.add("d-none");
        }
    } catch (err) {
        clearInterval(interval);
        showToast("Network error during upload.", "danger");
        progress.classList.add("d-none");
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-cloud-arrow-up me-1"></i> Upload & Register';
    }
}

// ============================================================
// Edit Modal
// ============================================================
async function openEditModal(datasetId) {
    try {
        const res = await fetch(`/api/datasets/${datasetId}`);
        const data = await res.json();
        if (data.status !== "success") { showToast("Failed to load dataset.", "danger"); return; }
        const ds = data.dataset;
        document.getElementById("editDatasetId").value = ds.dataset_id;
        document.getElementById("editDatasetName").value = ds.dataset_name;
        document.getElementById("editDatasetDescription").value = ds.description || "";
        document.getElementById("editDatasetSource").value = ds.source || "Kaggle";
        document.getElementById("editDatasetVersion").value = ds.version || "1.0";
        document.getElementById("editDatasetStatus").value = ds.status || "Active";
        new bootstrap.Modal(document.getElementById("editDatasetModal")).show();
    } catch (err) {
        showToast("Error loading dataset details.", "danger");
    }
}

async function submitEditDataset() {
    const id = document.getElementById("editDatasetId").value;
    const name = document.getElementById("editDatasetName").value.trim();
    if (!name) { showToast("Dataset Name is required.", "warning"); return; }

    try {
        const res = await fetch(`/api/datasets/${id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                dataset_name: name,
                description: document.getElementById("editDatasetDescription").value.trim(),
                source: document.getElementById("editDatasetSource").value,
                version: document.getElementById("editDatasetVersion").value.trim(),
                status: document.getElementById("editDatasetStatus").value
            })
        });
        const data = await res.json();
        if (data.status === "success") {
            showToast(data.message, "success");
            bootstrap.Modal.getInstance(document.getElementById("editDatasetModal")).hide();
            loadDatasets();
        } else {
            showToast(data.message || "Update failed.", "danger");
        }
    } catch (err) {
        showToast("Network error.", "danger");
    }
}

// ============================================================
// Delete
// ============================================================
async function confirmDeleteDataset(datasetId, datasetName) {
    if (!confirm(`Delete dataset "${datasetName}"?\n\nThis will also remove it from the lineage graph. This action cannot be undone.`)) return;

    try {
        const res = await fetch(`/api/datasets/${datasetId}`, { method: "DELETE" });
        const data = await res.json();

        if (data.status === "success") {
            showToast(data.message || "Dataset deleted.", "success");
            loadDatasets();
        } else if (data.status === "warning" && data.has_dependencies) {
            const force = confirm(
                `⚠️ This dataset has ${data.dependencies_count} active pipeline connection(s).\n\n` +
                `${data.message}\n\nForce delete anyway?`
            );
            if (force) {
                const forceRes = await fetch(`/api/datasets/${datasetId}?force=true`, { method: "DELETE" });
                const forceData = await forceRes.json();
                if (forceData.status === "success") {
                    showToast("Dataset force deleted.", "success");
                    loadDatasets();
                } else {
                    showToast(forceData.message || "Force delete failed.", "danger");
                }
            }
        } else {
            showToast(data.message || "Delete failed.", "danger");
        }
    } catch (err) {
        showToast("Network error.", "danger");
    }
}

// ============================================================
// Preview Modal
// ============================================================
async function openPreview(datasetId) {
    const modal = new bootstrap.Modal(document.getElementById("previewDatasetModal"));
    modal.show();

    // Reset state
    document.getElementById("previewLoadingMsg").classList.remove("d-none");
    document.getElementById("previewNoFileMsg").classList.add("d-none");
    document.getElementById("previewTableContainer").innerHTML = `
        <div class="text-center py-4 text-muted" id="previewLoadingMsg">
            <span class="spinner-border spinner-border-sm me-2"></span>Loading preview...
        </div>`;
    document.getElementById("previewDatasetName").textContent = "";
    document.getElementById("previewRowCount").textContent = "—";
    document.getElementById("previewColCount").textContent = "—";
    document.getElementById("previewColumnList").textContent = "";

    try {
        const res = await fetch(`/api/datasets/${datasetId}/preview?rows=25`);
        const data = await res.json();
        if (data.status !== "success") {
            document.getElementById("previewTableContainer").innerHTML = `<div class="text-center py-4 text-danger">${data.message}</div>`;
            return;
        }

        document.getElementById("previewDatasetName").textContent = data.dataset_name || `#${datasetId}`;
        document.getElementById("previewRowCount").textContent = (data.row_count || 0).toLocaleString();
        document.getElementById("previewColCount").textContent = data.column_count || 0;
        document.getElementById("previewColumnList").textContent = (data.columns || []).join(", ");

        if (!data.file_available || !data.preview_rows || data.preview_rows.length === 0) {
            document.getElementById("previewTableContainer").innerHTML = "";
            document.getElementById("previewNoFileMsg").classList.remove("d-none");
            return;
        }

        const cols = data.columns || [];
        const rows = data.preview_rows || [];

        const tableHTML = `
        <table class="custom-table" style="font-size: 0.78rem;">
            <thead>
                <tr>${cols.map(c => `<th>${escHtml(c)}</th>`).join("")}</tr>
            </thead>
            <tbody>
                ${rows.map(row => `<tr>${cols.map(c => `<td>${escHtml(String(row[c] ?? ""))}</td>`).join("")}</tr>`).join("")}
            </tbody>
        </table>
        <div class="text-center text-muted small py-2">Showing first ${rows.length} of ${(data.row_count || 0).toLocaleString()} rows</div>`;

        document.getElementById("previewTableContainer").innerHTML = tableHTML;
    } catch (err) {
        document.getElementById("previewTableContainer").innerHTML = `<div class="text-center py-4 text-danger">Error loading preview: ${err.message}</div>`;
    }
}

// ============================================================
// IBM Sample Modal
// ============================================================
function openIBMSampleModal() {
    new bootstrap.Modal(document.getElementById("ibmSampleModal")).show();
}

async function confirmLoadSample() {
    bootstrap.Modal.getInstance(document.getElementById("ibmSampleModal")).hide();
    triggerLoadSamplePipeline();
}

// ============================================================
// Helpers
// ============================================================
function showEmptyState() {
    document.getElementById("datasetGrid").innerHTML = "";
    document.getElementById("datasetLoadingState") && document.getElementById("datasetLoadingState").remove();
    document.getElementById("datasetEmptyState").classList.remove("d-none");
}

function formatBytes(bytes) {
    if (!bytes || bytes === 0) return "0 B";
    if (bytes >= 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(2) + " MB";
    if (bytes >= 1024) return (bytes / 1024).toFixed(1) + " KB";
    return bytes + " B";
}

// ============================================================
// Dataset Differences & Version Comparison (Requirement 6)
// ============================================================
function openCompareDatasetsModal(defaultIdA) {
    const selA = document.getElementById("compareDsSelectA");
    const selB = document.getElementById("compareDsSelectB");
    if (!selA || !selB) return;

    selA.innerHTML = allDatasets.map(d => `<option value="${d.dataset_id}" ${d.dataset_id == defaultIdA ? 'selected' : ''}>${escHtml(d.dataset_name)} (v${d.version || '1.0'})</option>`).join("");
    selB.innerHTML = allDatasets.map((d, i) => `<option value="${d.dataset_id}" ${i == 1 ? 'selected' : ''}>${escHtml(d.dataset_name)} (v${d.version || '1.0'})</option>`).join("");

    document.getElementById("datasetDiffResult").classList.add("d-none");
    new bootstrap.Modal(document.getElementById("compareDatasetsModal")).show();
}

async function executeDatasetComparison() {
    const idA = document.getElementById("compareDsSelectA").value;
    const idB = document.getElementById("compareDsSelectB").value;

    if (!idA || !idB) {
        showToast("Please select two datasets to compare.", "warning");
        return;
    }

    try {
        const res = await fetch("/api/datasets/compare", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ dataset_a_id: idA, dataset_b_id: idB })
        });
        const data = await res.json();
        if (data.status !== "success") {
            showToast(data.message || "Comparison failed", "danger");
            return;
        }

        renderComparisonData(data.comparison, data.impact, data.advice, data.pipeline_id);

    } catch (err) {
        showToast(err.message, "danger");
    }
}

function renderComparisonData(comp, impact, advice, pipelineId) {
    if (!comp) return;
    const resCard = document.getElementById("datasetDiffResult");
    if (resCard) resCard.classList.remove("d-none");

    const addColsEl = document.getElementById("diffDsAddedCols");
    if (addColsEl) addColsEl.textContent = comp.added_columns_count || 0;
    const remColsEl = document.getElementById("diffDsRemovedCols");
    if (remColsEl) remColsEl.textContent = comp.removed_columns_count || 0;
    const rowDiffEl = document.getElementById("diffDsRowDiff");
    if (rowDiffEl) rowDiffEl.textContent = ((comp.row_count_diff || 0) >= 0 ? "+" : "") + (comp.row_count_diff || 0).toLocaleString();
    const colDiffEl = document.getElementById("diffDsColDiff");
    if (colDiffEl) colDiffEl.textContent = ((comp.column_count_diff || 0) >= 0 ? "+" : "") + (comp.column_count_diff || 0);

    const addedBadges = (comp.added_columns || []).map(c => `<span class="badge bg-success-subtle text-success border border-success-subtle me-1 mb-1">+ ${escHtml(c)}</span>`).join("") || '<span class="text-muted small">None</span>';
    const removedBadges = (comp.removed_columns || []).map(c => `<span class="badge bg-danger-subtle text-danger border border-danger-subtle me-1 mb-1">- ${escHtml(c)}</span>`).join("") || '<span class="text-muted small">None</span>';

    const addList = document.getElementById("diffAddedColsList");
    if (addList) addList.innerHTML = addedBadges;
    const remList = document.getElementById("diffRemovedColsList");
    if (remList) remList.innerHTML = removedBadges;

    // Render downstream affected components if available
    const affCard = document.getElementById("diffAffectedComponentsCard");
    const affList = document.getElementById("diffAffectedComponentsList");
    const affBadge = document.getElementById("diffAffectedCountBadge");

    if (affCard && affList && affBadge) {
        if (impact && impact.affected_components && impact.affected_components.length > 0) {
            affCard.classList.remove("d-none");
            affBadge.textContent = `${impact.affected_components.length} Affected`;
            affList.innerHTML = impact.affected_components.map(ac => {
                const badgeColor = ac.impact_type === 'direct' ? 'bg-danger text-white' : 'bg-warning text-dark';
                return `<div class="badge ${badgeColor} p-2 text-start me-1 mb-1 border" style="font-size:0.75rem;">
                    <div class="fw-bold"><i class="fa-solid fa-cube me-1"></i>${escHtml(ac.component_name || ac.name || ac.component_id)}</div>
                    <div class="small opacity-75 font-mono">${escHtml(ac.component_type || '')} (${escHtml(ac.impact_type || 'affected')})</div>
                </div>`;
            }).join("");
        } else {
            affCard.classList.add("d-none");
        }
    }

    // Render recommended changes if advice available
    const advCard = document.getElementById("diffRecommendedActionsCard");
    const planList = document.getElementById("diffActionPlanList");
    const sevBadge = document.getElementById("diffAdviceSeverityBadge");
    const silentNote = document.getElementById("diffSilentFailuresNote");

    if (advCard && planList && sevBadge) {
        if (advice && (advice.action_plan || advice.changes_required || advice.silent_failure_risks)) {
            advCard.classList.remove("d-none");
            sevBadge.textContent = advice.severity || "MEDIUM";
            sevBadge.className = `badge font-mono ${advice.severity === 'CRITICAL' || advice.severity === 'HIGH' ? 'bg-danger' : advice.severity === 'MEDIUM' ? 'bg-warning text-dark' : 'bg-info text-dark'}`;

            const actions = advice.action_plan || advice.changes_required || [];
            if (actions.length > 0) {
                planList.innerHTML = actions.map(act => `<li class="mb-1 text-dark fw-semibold">${escHtml(act)}</li>`).join("");
            } else {
                planList.innerHTML = '<li class="text-muted">No immediate action required.</li>';
            }

            if (silentNote) {
                if (advice.silent_failure_risks && advice.silent_failure_risks.length > 0) {
                    silentNote.innerHTML = `<i class="fa-solid fa-triangle-exclamation text-warning me-1"></i><strong>Silent Risk:</strong> ` +
                        escHtml(advice.silent_failure_risks.join("; "));
                    silentNote.classList.remove("d-none");
                } else {
                    silentNote.classList.add("d-none");
                }
            }
        } else {
            advCard.classList.add("d-none");
        }
    }

    // Graph button link
    const graphContainer = document.getElementById("diffViewGraphBtnContainer");
    const graphBtn = document.getElementById("btnDiffOpenPipelineGraph");
    const targetPipeId = pipelineId || (impact ? impact.pipeline_id : null);
    if (graphContainer && graphBtn) {
        if (targetPipeId) {
            graphBtn.href = `/graph?pipeline_id=${targetPipeId}`;
            graphContainer.classList.remove("d-none");
        } else {
            graphContainer.classList.add("d-none");
        }
    }
}

function escHtml(str) {
    const d = document.createElement("div");
    d.appendChild(document.createTextNode(str || ""));
    return d.innerHTML;
}

function showError(msg) {
    showToast(msg, "danger");
}
