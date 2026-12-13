// =========================================================================
// AI Data Lineage & Dependency Tracker - Component Management Script
// =========================================================================

let allComponents = [];

document.addEventListener("DOMContentLoaded", () => {
    loadComponents();

    // Event listeners for search and filter
    const searchInput = document.getElementById("searchComponent");
    const typeFilter = document.getElementById("filterComponentType");

    if (searchInput) {
        searchInput.addEventListener("input", debounce(() => loadComponents(), 300));
    }
    if (typeFilter) {
        typeFilter.addEventListener("change", () => loadComponents());
    }

    // Modal submit handler
    const compForm = document.getElementById("componentForm");
    if (compForm) {
        compForm.addEventListener("submit", handleComponentFormSubmit);
    }
});

function debounce(func, wait) {
    let timeout;
    return function (...args) {
        clearTimeout(timeout);
        timeout = setTimeout(() => func.apply(this, args), wait);
    };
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

async function loadComponents() {
    const searchInput = document.getElementById("searchComponent");
    const typeFilter = document.getElementById("filterComponentType");
    const tableBody = document.getElementById("componentsTableBody");
    const countBadge = document.getElementById("componentsCountBadge");

    const search = searchInput ? searchInput.value.trim() : "";
    const type = typeFilter ? typeFilter.value.trim() : "";

    const url = `/api/components?search=${encodeURIComponent(search)}&type=${encodeURIComponent(type)}`;

    try {
        const response = await fetch(url);
        const data = await response.json();

        if (response.ok && data.status === "success") {
            allComponents = data.components;
            if (countBadge) countBadge.textContent = `${data.count} Total`;

            if (allComponents.length === 0) {
                tableBody.innerHTML = `
                    <tr>
                        <td colspan="7" class="text-center py-5 text-muted">
                            <i class="fa-solid fa-cubes fa-2x mb-3 d-block"></i>
                            No components found matching your criteria.
                        </td>
                    </tr>
                `;
                return;
            }

            tableBody.innerHTML = allComponents.map(comp => `
                <tr>
                    <td class="font-mono text-muted">#${comp.component_id}</td>
                    <td>
                        <div class="fw-semibold text-white">${escapeHtml(comp.component_name)}</div>
                    </td>
                    <td>
                        <span class="badge-type ${getTypeBadgeClass(comp.component_type)}">
                            ${escapeHtml(comp.component_type)}
                        </span>
                    </td>
                    <td class="text-secondary" style="max-width: 280px; text-overflow: ellipsis; overflow: hidden; white-space: nowrap;">
                        ${escapeHtml(comp.description || "—")}
                    </td>
                    <td>
                        <span class="badge bg-dark border border-secondary text-secondary">${escapeHtml(comp.owner || "Data Ops")}</span>
                    </td>
                    <td>
                        <span class="badge ${comp.status === 'Active' ? 'bg-success-subtle text-success border border-success-subtle' : 'bg-secondary-subtle text-secondary'}">
                            ${escapeHtml(comp.status || "Active")}
                        </span>
                    </td>
                    <td class="text-end">
                        <button class="btn btn-sm btn-outline-info me-1" onclick="openEditModal(${comp.component_id})" title="Edit Component">
                            <i class="fa-solid fa-pen-to-square"></i>
                        </button>
                        <button class="btn btn-sm btn-outline-danger" onclick="deleteComponent(${comp.component_id}, '${escapeHtml(comp.component_name)}')" title="Delete Component">
                            <i class="fa-solid fa-trash-can"></i>
                        </button>
                    </td>
                </tr>
            `).join("");
        } else {
            showToast(data.message || "Failed to load components", "danger");
        }
    } catch (err) {
        showToast("Error connecting to server: " + err.message, "danger");
    }
}

function openAddModal() {
    document.getElementById("componentModalTitle").textContent = "Add Pipeline Component";
    document.getElementById("componentIdField").value = "";
    document.getElementById("componentName").value = "";
    document.getElementById("componentType").value = "Dataset";
    document.getElementById("componentDescription").value = "";
    document.getElementById("componentOwner").value = "Data Science Team";
    document.getElementById("componentStatus").value = "Active";

    const modal = new bootstrap.Modal(document.getElementById("componentModal"));
    modal.show();
}

function openEditModal(componentId) {
    const comp = allComponents.find(c => c.component_id === componentId);
    if (!comp) return;

    document.getElementById("componentModalTitle").textContent = "Edit Pipeline Component";
    document.getElementById("componentIdField").value = comp.component_id;
    document.getElementById("componentName").value = comp.component_name;
    document.getElementById("componentType").value = comp.component_type;
    document.getElementById("componentDescription").value = comp.description || "";
    document.getElementById("componentOwner").value = comp.owner || "Data Science Team";
    document.getElementById("componentStatus").value = comp.status || "Active";

    const modal = new bootstrap.Modal(document.getElementById("componentModal"));
    modal.show();
}

async function handleComponentFormSubmit(e) {
    e.preventDefault();
    const compId = document.getElementById("componentIdField").value;
    const isEdit = Boolean(compId);

    const payload = {
        component_name: document.getElementById("componentName").value.trim(),
        component_type: document.getElementById("componentType").value.trim(),
        description: document.getElementById("componentDescription").value.trim(),
        owner: document.getElementById("componentOwner").value.trim(),
        status: document.getElementById("componentStatus").value.trim()
    };

    if (!payload.component_name || !payload.component_type) {
        showToast("Please fill in the required fields.", "warning");
        return;
    }

    const url = isEdit ? `/api/components/${compId}` : "/api/components";
    const method = isEdit ? "PUT" : "POST";

    try {
        const response = await fetch(url, {
            method: method,
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const result = await response.json();

        if (response.ok) {
            showToast(result.message || "Component saved successfully!", "success");
            const modalEl = document.getElementById("componentModal");
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();
            loadComponents();
            if (typeof loadComponentDropdowns === "function") loadComponentDropdowns();
            if (typeof loadDependenciesTable === "function") loadDependenciesTable();
        } else {
            showToast(result.message || "Failed to save component.", "danger");
        }
    } catch (err) {
        showToast("Network error: " + err.message, "danger");
    }
}

async function deleteComponent(componentId, componentName) {
    if (!confirm(`Are you sure you want to delete component "${componentName}" (#${componentId})?\nThis will also cascade-delete all of its incoming and outgoing dependencies.`)) {
        return;
    }

    try {
        const response = await fetch(`/api/components/${componentId}`, {
            method: "DELETE"
        });
        const result = await response.json();

        if (response.ok) {
            showToast(result.message || "Component deleted.", "success");
            loadComponents();
            if (typeof loadComponentDropdowns === "function") loadComponentDropdowns();
            if (typeof loadDependenciesTable === "function") loadDependenciesTable();
        } else {
            showToast(result.message || "Failed to delete component.", "danger");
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
