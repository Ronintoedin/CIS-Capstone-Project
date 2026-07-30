const state = {
    devices: [],
    tags: [],
    filter: "all",
    search: "",
    includeAlertHistory: false,
};
const $ = (selector) => document.querySelector(selector);

function escapeHtml(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;");
}

async function api(path, options = {}) {
    const response = await fetch(path, {
        headers: { "Content-Type": "application/json", ...options.headers },
        ...options,
    });
    if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail || `Request failed (${response.status})`);
    }
    return response.json();
}

function relativeTime(dateString) {
    if (!dateString) return "Never";
    const seconds = Math.round((new Date() - new Date(dateString)) / 1000);
    const formatter = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
    const ranges = [["year", 31536000], ["month", 2592000], ["day", 86400], ["hour", 3600], ["minute", 60]];
    for (const [unit, size] of ranges) {
        if (Math.abs(seconds) >= size) return formatter.format(-Math.round(seconds / size), unit);
    }
    return "just now";
}

function iconFor(device) {
    const text = `${device.os_name || ""} ${device.form_factor || ""}`.toLowerCase();
    if (text.includes("windows")) return "⊞";
    if (text.includes("mac")) return "◆";
    if (text.includes("linux")) return "⌘";
    return text.includes("phone") ? "▯" : "▣";
}

function filteredDevices() {
    return state.devices.filter((device) => {
        const haystack = [device.hostname, device.ip_address, device.mac_address, device.os_name]
            .join(" ").toLowerCase();
        return haystack.includes(state.search.toLowerCase()) && (
            state.filter === "all" ||
            (state.filter === "online" && device.status?.is_online) ||
            (state.filter === "managed" && device.is_managed)
        );
    });
}

function renderDevices() {
    const rows = filteredDevices();
    $("#device-rows").innerHTML = rows.length ? rows.map((device) => `
        <tr>
            <td>
                <div class="device-name">
                    <span class="device-avatar">${iconFor(device)}</span>
                    <span>${escapeHtml(device.hostname || "Unnamed device")}
                        <small>${device.is_managed ? "Managed agent" : "Network discovery"}</small>
                    </span>
                </div>
            </td>
            <td><span class="badge ${device.status?.is_online ? "online" : "offline"}">${device.status?.is_online ? "Online" : "Offline"}</span></td>
            <td>${escapeHtml([device.os_name, device.os_version].filter(Boolean).join(" ") || "Unknown")}</td>
            <td>${escapeHtml(device.ip_address)}</td>
            <td>${relativeTime(device.last_seen)}</td>
            <td><button class="row-action" data-device="${device.id}" aria-label="View details">→</button></td>
        </tr>`).join("") : `<tr><td colspan="6" class="empty">No devices match this view.</td></tr>`;
    document.querySelectorAll("[data-device]").forEach((button) => {
        button.addEventListener("click", () => openDevice(Number(button.dataset.device)));
    });
}

function renderAlerts(alerts) {
    const unacknowledged = alerts.filter((alert) => !alert.acknowledged && !alert.resolved_at);
    $("#nav-alert-count").textContent = unacknowledged.length;
    $("#alert-list").innerHTML = alerts.length ? alerts.map((alert) => `
        <article class="alert-item">
            <span class="alert-symbol">${alert.resolved_at ? "✓" : "!"}</span>
            <div>
                <strong>${escapeHtml(alert.message)}</strong>
                <small>${escapeHtml(alert.alert_type.replaceAll("_", " "))} · ${relativeTime(alert.sent_at)}${alert.resolved_at ? " · resolved" : ""}</small>
            </div>
            <button class="acknowledge" data-alert="${alert.id}" ${alert.acknowledged ? "disabled" : ""}>${alert.acknowledged ? "Acknowledged" : "Acknowledge"}</button>
        </article>`).join("") : `<p class="empty">No alerts in this view.</p>`;
    document.querySelectorAll("[data-alert]:not([disabled])").forEach((button) => {
        button.addEventListener("click", async () => {
            try {
                await api(`/api/alerts/${button.dataset.alert}/acknowledge`, { method: "PATCH" });
                await Promise.all([loadAlerts(), loadStats()]);
            } catch (error) { toast(error.message); }
        });
    });
}

function renderTags() {
    $("#tag-list").innerHTML = state.tags.length ? state.tags.map((tag) => `
        <span class="tag-chip">
            <i class="tag-color" style="background:${escapeHtml(tag.color_hex)}"></i>
            ${escapeHtml(tag.tag_name)}
            <button class="tag-delete" data-delete-tag="${tag.id}" aria-label="Delete ${escapeHtml(tag.tag_name)}">×</button>
        </span>`).join("") : `<p class="empty">No tags yet. Create one to organize devices.</p>`;
    document.querySelectorAll("[data-delete-tag]").forEach((button) => {
        button.addEventListener("click", async () => {
            if (!window.confirm("Delete this tag from all devices?")) return;
            try {
                await api(`/api/tags/${button.dataset.deleteTag}`, { method: "DELETE" });
                await Promise.all([loadTags(), loadDevices()]);
                toast("Tag deleted");
            } catch (error) { toast(error.message); }
        });
    });
}

function deviceFields(device) {
    return {
        "IP address": device.ip_address,
        "MAC address": device.mac_address,
        "Operating system": [device.os_name, device.os_version].filter(Boolean).join(" ") || "Unknown",
        "Architecture": device.architecture || "Unknown",
        "Manufacturer": device.manufacturer || "Unknown",
        "Model": device.model || "Unknown",
        "Serial number": device.serial_number || "Unknown",
        "Storage free": device.hdd_available_gb == null ? "Unknown" : `${device.hdd_available_gb} GB`,
        "CPU usage": device.cpu_percent == null ? "Unknown" : `${device.cpu_percent}%`,
        "Memory usage": device.memory_percent == null ? "Unknown" : `${device.memory_percent}%`,
    };
}

async function openDevice(id) {
    try {
        const device = await api(`/api/devices/${id}`);
        const availableTags = state.tags.filter((tag) => !device.tags.some((current) => current.id === tag.id));
        $("#device-details").innerHTML = `
            <p class="eyebrow">${device.is_managed ? "Managed endpoint" : "Discovered endpoint"}</p>
            <h2 class="detail-title">${escapeHtml(device.hostname || device.ip_address)}</h2>
            <div class="detail-grid">${Object.entries(deviceFields(device)).map(([label, value]) =>
                `<div><small>${label}</small><strong>${escapeHtml(value)}</strong></div>`).join("")}</div>
            <div class="device-tags">${device.tags.map((tag) => `
                <span class="tag-chip"><i class="tag-color" style="background:${escapeHtml(tag.color_hex)}"></i>${escapeHtml(tag.tag_name)}
                <button class="tag-remove" data-remove-tag="${tag.id}" aria-label="Remove tag">×</button></span>`).join("")}</div>
            <div class="tag-assignment">
                <select id="device-tag-select" ${availableTags.length ? "" : "disabled"}>
                    ${availableTags.length ? availableTags.map((tag) => `<option value="${tag.id}">${escapeHtml(tag.tag_name)}</option>`).join("") : "<option>No available tags</option>"}
                </select>
                <button class="button secondary" id="assign-tag" ${availableTags.length ? "" : "disabled"}>Assign tag</button>
            </div>
            <div id="compliance-result"></div>
            <div class="detail-actions">
                <button class="button secondary" id="check-compliance">Check compliance</button>
                <button class="button secondary" id="edit-device">Edit</button>
                <button class="button danger" id="delete-device">Delete</button>
            </div>`;
        if (!$("#device-dialog").open) $("#device-dialog").showModal();

        $("#check-compliance").addEventListener("click", () => checkCompliance(device.id));
        $("#edit-device").addEventListener("click", () => {
            $("#device-dialog").close();
            openDeviceForm(device);
        });
        $("#delete-device").addEventListener("click", () => deleteDevice(device.id));
        $("#assign-tag").addEventListener("click", async () => {
            const tagId = $("#device-tag-select").value;
            try {
                await api(`/api/devices/${device.id}/tags/${tagId}`, { method: "POST" });
                await loadDevices();
                await openDevice(device.id);
            } catch (error) { toast(error.message); }
        });
        document.querySelectorAll("[data-remove-tag]").forEach((button) => {
            button.addEventListener("click", async () => {
                try {
                    await api(`/api/devices/${device.id}/tags/${button.dataset.removeTag}`, { method: "DELETE" });
                    await loadDevices();
                    await openDevice(device.id);
                } catch (error) { toast(error.message); }
            });
        });
    } catch (error) { toast(error.message); }
}

async function checkCompliance(deviceId) {
    const target = $("#compliance-result");
    target.className = "compliance-result";
    target.textContent = "Checking operating-system lifecycle…";
    try {
        const result = await api(`/api/devices/${deviceId}/compliance`);
        target.className = `compliance-result ${result.supported === true ? "good" : result.supported === false ? "bad" : ""}`;
        target.textContent = `${result.reason}${result.eol ? ` · EOL: ${result.eol}` : ""}${result.latest ? ` · Latest: ${result.latest}` : ""}`;
        await Promise.all([loadAlerts(), loadStats()]);
    } catch (error) {
        target.className = "compliance-result bad";
        target.textContent = error.message;
    }
}

function openDeviceForm(device = null) {
    const form = $("#device-form");
    form.reset();
    $("#device-form-title").textContent = device ? "Edit device" : "Add device";
    if (device) {
        Object.entries(device).forEach(([key, value]) => {
            const input = form.elements.namedItem(key);
            if (!input) return;
            if (input.type === "checkbox") input.checked = Boolean(value);
            else input.value = value ?? "";
        });
    }
    form.dataset.device = device ? String(device.id) : "";
    $("#device-form-dialog").showModal();
}

function formDevicePayload(form) {
    const existing = state.devices.find((device) => device.id === Number(form.dataset.device)) || {};
    const data = Object.fromEntries(new FormData(form));
    const nullableNumbers = ["hdd_capacity_gb", "hdd_available_gb"];
    nullableNumbers.forEach((key) => { data[key] = data[key] === "" ? null : Number(data[key]); });
    ["hostname", "os_name", "os_version", "architecture", "manufacturer", "model", "serial_number", "form_factor"]
        .forEach((key) => { data[key] = data[key] || null; });
    data.is_managed = form.elements.is_managed.checked;
    data.cpu_percent = existing.cpu_percent ?? null;
    data.memory_percent = existing.memory_percent ?? null;
    return data;
}

async function deleteDevice(id) {
    if (!window.confirm("Delete this device and its status history?")) return;
    try {
        await api(`/api/devices/${id}`, { method: "DELETE" });
        $("#device-dialog").close();
        await refresh();
        toast("Device deleted");
    } catch (error) { toast(error.message); }
}

function toast(message) {
    const element = $("#toast");
    element.textContent = message;
    element.classList.add("show");
    window.clearTimeout(toast.timer);
    toast.timer = window.setTimeout(() => element.classList.remove("show"), 3000);
}

async function loadHealth() {
    const health = await api("/api/health");
    $("#api-status").textContent = `${health.service} is ${health.status}`;
}

async function loadStats() {
    const stats = await api("/api/dashboard");
    $("#total-devices").textContent = stats.total_devices;
    $("#online-devices").textContent = stats.online_devices;
    $("#managed-devices").textContent = stats.managed_devices;
    $("#active-alerts").textContent = stats.active_alerts;
}

async function loadDevices() {
    state.devices = await api("/api/devices");
    renderDevices();
}

async function loadAlerts() {
    renderAlerts(await api(`/api/alerts?active_only=${!state.includeAlertHistory}`));
}

async function loadTags() {
    state.tags = await api("/api/tags");
    renderTags();
}

async function refresh() {
    try {
        await Promise.all([loadHealth(), loadStats(), loadDevices(), loadAlerts(), loadTags()]);
    } catch (error) {
        $("#api-status").textContent = "Connection unavailable";
        toast(error.message);
    }
}

$("#search-input").addEventListener("input", (event) => {
    state.search = event.target.value;
    renderDevices();
});
document.querySelectorAll(".filter").forEach((button) => {
    button.addEventListener("click", () => {
        document.querySelector(".filter.active").classList.remove("active");
        button.classList.add("active");
        state.filter = button.dataset.filter;
        renderDevices();
    });
});
$("#scan-button").addEventListener("click", async () => {
    const button = $("#scan-button");
    button.disabled = true;
    button.textContent = "Scan running…";
    try {
        const result = await api("/api/discovery", { method: "POST" });
        toast(result.message);
        window.setTimeout(refresh, 3500);
    } catch (error) { toast(error.message); }
    finally {
        button.disabled = false;
        button.innerHTML = '<span aria-hidden="true">⌁</span> Scan network';
    }
});
$("#add-device-button").addEventListener("click", () => openDeviceForm());
$("#device-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const id = form.dataset.device;
    try {
        await api(id ? `/api/devices/${id}` : "/api/devices", {
            method: id ? "PUT" : "POST",
            body: JSON.stringify(formDevicePayload(form)),
        });
        $("#device-form-dialog").close();
        await refresh();
        toast(id ? "Device updated" : "Device created");
    } catch (error) { toast(error.message); }
});
$("#tag-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    try {
        await api("/api/tags", { method: "POST", body: JSON.stringify(data) });
        form.reset();
        form.elements.color_hex.value = "#715cf4";
        await loadTags();
        toast("Tag created");
    } catch (error) { toast(error.message); }
});
$("#alert-history-toggle").addEventListener("change", (event) => {
    state.includeAlertHistory = event.target.checked;
    loadAlerts().catch((error) => toast(error.message));
});
document.querySelectorAll("dialog .dialog-close").forEach((button) => {
    button.addEventListener("click", () => button.closest("dialog").close());
});
$(".cancel-form").addEventListener("click", () => $("#device-form-dialog").close());
$("#mobile-menu").addEventListener("click", () => $(".sidebar").classList.toggle("open"));

refresh();
window.setInterval(refresh, 30000);
