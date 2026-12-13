// =========================================================================
// AI Data Lineage & Dependency Tracker - Dependency Management Script
// =========================================================================

let componentsList = [];

document.addEventListener("DOMContentLoaded", () => {
    initDependenciesPage();

    const form = document.getElementById("dependencyForm");
    if (form) {
        form.addEventListener("submit", handleAddDependency);
    }

    const srcSelect = document.getElementById("sourceComponentSelect");
    const destSelect = document.getElementById("destComponentSelect");

    if (srcSelect && destSelect) {
        srcSelect.addEventListener("change", updateDependencyValidationFeedback);
        destSelect.addEventListener("change", updateDependencyValidationFeedback);
    }
});

async function initDependenciesPage() {
    await loadComponentDropdowns();
    await loadDependenciesTable();
}

async function loadComponentDropdowns() {
    try {
        const response = await fetch("/api/components");
        const data = await response.json();

        if (response.ok && data.status === "success") {
            componentsList = data.components;
            const srcSelect = document.getElementById("sourceComponentSelect");
            const destSelect = document.getElementById("destComponentSelect");

            if (!srcSelect || !destSelect) return;

            const optionsHtml = '<option value="">-- Choose Component --</option>' +
                componentsList.map(c => `<option value="${c.component_id}">[${c.component_type}] ${escapeHtml(c.component_name)}</option>`).join("");

            srcSelect.innerHTML = optionsHtml;
            destSelect.innerHTML = optionsHtml;
        }
    } catch (err) {
        showToast("Error loading components for dropdown: " + err.message, "danger");
    }
}

function updateDependencyValidationFeedback() {
    const srcId = document.getElementById("sourceComponentSelect").value;
    const destId = document.getElementById("destComponentSelect").value;
    const feedbackEl = document.getElementById("dependencyHelpText");

    if (srcId && destId && srcId === destId) {
        feedbackEl.innerHTML = `<span class="text-danger"><i class="fa-solid fa-triangle-exclamation me-1"></i><strong>Self-dependency error:</strong> A component cannot depend on itself (source = destination).</span>`;
    } else if (srcId && destId) {
        const src = componentsList.find(c => String(c.component_id) === String(srcId));
        const dest = componentsList.find(c => String(c.component_id) === String(destId));
        feedbackEl.innerHTML = `<span class="text-info"><i class="fa-solid fa-arrow-right-long me-1"></i>Semantics: <strong>${escapeHtml(dest ? dest.component_name : 'Destination')}</strong> directly depends on <strong>${escapeHtml(src ? src.component_name : 'Source')}</strong>.</span>`;
    } else {
        feedbackEl.innerHTML = `<span class="text-muted">Direct edge: Source &rarr; Destination signifies Destination depends on Source.</span>`;
    }
}

async function loadDependenciesTable() {
    const tableBody = document.getElementById("dependenciesTableBody");
    const countBadge = document.getElementById("dependenciesCountBadge");

    try {
        const response = await fetch("/api/dependencies");
        const data = await response.json();

        if (response.ok && data.status === "success") {
            const deps = data.dependencies;
            if (countBadge) countBadge.textContent = `${deps.length} Dependencies`;

            if (deps.length === 0) {
                tableBody.innerHTML = `
                    <tr>
                        <td colspan="6" class="text-center py-5 text-muted">
                            <i class="fa-solid fa-diagram-project fa-2x mb-3 d-block"></i>
                            No dependencies recorded yet. Establish a relation above or click "Load Sample Pipeline".
                        </td>
                    </tr>
                `;
                return;
            }

            tableBody.innerHTML = deps.map(dep => `
                <tr>
                    <td class="font-mono text-muted">#${dep.dependency_id}</td>
                    <td>
                        <div class="fw-bold text-white">${escapeHtml(dep.source_name)}</div>
                        <span class="badge bg-dark border border-secondary text-secondary" style="font-size: 0.72rem;">
                            ${escapeHtml(dep.source_type)}
                        </span>
                    </td>
                    <td class="text-center text-primary fs-5">
                        <i class="fa-solid fa-arrow-right-long" title="depends on"></i>
                    </td>
                    <td>
                        <div class="fw-bold text-white">${escapeHtml(dep.destination_name)}</div>
                        <span class="badge bg-dark border border-secondary text-secondary" style="font-size: 0.72rem;">
                            ${escapeHtml(dep.destination_type)}
                        </span>
                    </td>
                    <td class="text-secondary" style="max-width: 250px;">
                        ${escapeHtml(dep.description || "Direct prerequisite dependency")}
                    </td>
                    <td class="text-end">
                        <button class="btn btn-sm btn-outline-danger" onclick="deleteDependency(${dep.dependency_id}, '${escapeHtml(dep.source_name)}', '${escapeHtml(dep.destination_name)}')" title="Delete Edge">
                            <i class="fa-solid fa-trash-can"></i>
                        </button>
                    </td>
                </tr>
            `).join("");
        } else {
            showToast(data.message || "Failed to load dependencies", "danger");
        }
    } catch (err) {
        showToast("Error connecting to server: " + err.message, "danger");
    }
}

async function handleAddDependency(e) {
    e.preventDefault();
    const srcId = document.getElementById("sourceComponentSelect").value;
    const destId = document.getElementById("destComponentSelect").value;
    const desc = document.getElementById("dependencyDescription").value.trim();

    if (!srcId || !destId) {
        showToast("Please select both a Source and a Destination component.", "warning");
        return;
    }

    if (srcId === destId) {
        showToast("Cannot create self-dependency: Source and Destination must be different.", "danger");
        return;
    }

    try {
        const response = await fetch("/api/dependencies", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                source_component_id: parseInt(srcId),
                destination_component_id: parseInt(destId),
                description: desc
            })
        });

        const result = await response.json();
        if (response.ok) {
            showToast(result.message || "Dependency established successfully!", "success");
            document.getElementById("dependencyForm").reset();
            updateDependencyValidationFeedback();
            loadDependenciesTable();
        } else {
            showToast(result.message || "Failed to establish dependency.", "danger");
        }
    } catch (err) {
        showToast("Network error: " + err.message, "danger");
    }
}

async function deleteDependency(depId, srcName, destName) {
    if (!confirm(`Remove dependency: ${srcName} -> ${destName}?`)) {
        return;
    }

    try {
        const response = await fetch(`/api/dependencies/${depId}`, {
            method: "DELETE"
        });
        const result = await response.json();

        if (response.ok) {
            showToast(result.message || "Dependency removed.", "success");
            loadDependenciesTable();
        } else {
            showToast(result.message || "Failed to delete dependency.", "danger");
        }
    } catch (err) {
        showToast("Network error: " + err.message, "danger");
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
