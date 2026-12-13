// =========================================================================
// AI Data Lineage & Dependency Tracker - Global Utilities
// =========================================================================

function showToast(message, type = "success") {
    const toastContainer = document.getElementById("toastContainer");
    if (!toastContainer) return;

    const toastId = "toast_" + Date.now();
    const bgClass = type === "success" ? "bg-success" : (type === "danger" || type === "error" ? "bg-danger" : "bg-primary");
    const icon = type === "success" ? "fa-circle-check" : (type === "danger" || type === "error" ? "fa-circle-exclamation" : "fa-circle-info");

    const toastHtml = `
        <div id="${toastId}" class="toast align-items-center text-white ${bgClass} border-0 shadow-lg" role="alert" aria-live="assertive" aria-atomic="true">
            <div class="d-flex">
                <div class="toast-body d-flex align-items-center gap-2">
                    <i class="fa-solid ${icon}"></i>
                    <span>${message}</span>
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
            </div>
        </div>
    `;

    toastContainer.insertAdjacentHTML("beforeend", toastHtml);
    const toastEl = document.getElementById(toastId);
    const bsToast = new bootstrap.Toast(toastEl, { delay: 4500 });
    bsToast.show();

    toastEl.addEventListener("hidden.bs.toast", () => {
        toastEl.remove();
    });
}

// Global handler for the "Load Sample Pipeline" button
async function triggerLoadSamplePipeline() {
    const btn = document.getElementById("btnLoadSamplePipeline");
    const originalText = btn ? btn.innerHTML : "";
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Loading...`;
    }

    try {
        const response = await fetch("/api/sample-pipeline", {
            method: "POST",
            headers: { "Content-Type": "application/json" }
        });
        const data = await response.json();

        if (response.ok) {
            showToast(data.message || "Sample IBM Telco Pipeline loaded successfully!", "success");
            // Reload page or refresh active view after slight delay
            setTimeout(() => {
                window.location.reload();
            }, 1000);
        } else {
            showToast(data.message || "Failed to load sample pipeline.", "danger");
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = originalText;
            }
        }
    } catch (err) {
        showToast("Network error while loading sample pipeline: " + err.message, "danger");
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = originalText;
        }
    }
}



