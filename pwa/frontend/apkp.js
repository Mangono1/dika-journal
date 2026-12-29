
"use strict";

/* =========================================================
   DIKA JOURNAL PWA
   Frontend Application
   Backend: FastAPI on Vercel
   Database: Neon PostgreSQL
   AI: Google Gemini
   ========================================================= */

const CONFIG = {
    API_BASE: "https://dika-journal-api.vercel.app",
    TOKEN_KEY: "dika_journal_access_token",
    THEME_KEY: "dika_journal_theme",
    MODEL_KEY: "dika_journal_ai_model",
    JOURNAL_LIMIT: 500,
    AI_HISTORY_LIMIT: 10
};

const $ = id => document.getElementById(id);

let token = localStorage.getItem(CONFIG.TOKEN_KEY) || "";
let journals = [];
let toastTimer = null;
let searchTimer = null;
let currentView = "journal";
let selectedAIModel = localStorage.getItem(CONFIG.MODEL_KEY) || "AUTO";


/* =========================================================
   MOOD OPTIONS
   ========================================================= */

const MOOD_OPTIONS = [
    "😊 Bahagia",
    "😐 Biasa saja",
    "😔 Sedih",
    "😡 Marah",
    "😴 Lelah",
    "🤔 Berpikir",
    "🔥 Semangat",
    "❤️ Bersyukur",
    "😰 Cemas"
];


/* =========================================================
   API CLIENT
   ========================================================= */

function authHeaders(json = true) {
    const headers = {};

    if (token) {
        headers.Authorization = `Bearer ${token}`;
    }

    if (json) {
        headers["Content-Type"] = "application/json";
    }

    return headers;
}


async function api(path, options = {}) {
    const headers = {
        ...authHeaders(options.body !== undefined),
        ...(options.headers || {})
    };

    let response;

    try {
        response = await fetch(`${CONFIG.API_BASE}${path}`, {
            ...options,
            headers
        });
    } catch (error) {
        throw new Error(
            "Tidak dapat menghubungi server. Periksa koneksi internet."
        );
    }

    const contentType = response.headers.get("content-type") || "";
    let data;

    if (contentType.includes("application/json")) {
        data = await response.json();
    } else {
        data = await response.text();
    }

    if (response.status === 401) {
        handleExpiredSession();
        throw new Error("Sesi login berakhir. Silakan masuk kembali.");
    }

    if (!response.ok) {
        let message = `Terjadi kesalahan HTTP ${response.status}`;

        if (data && typeof data === "object") {
            message = data.detail || data.message || message;
        }

        throw new Error(message);
    }

    return data;
}


/* =========================================================
   NOTIFICATION
   ========================================================= */

function showToast(message) {
    const element = $("toast");
    if (!element) return;

    element.textContent = message;
    element.classList.add("show");

    clearTimeout(toastTimer);

    toastTimer = setTimeout(() => {
        element.classList.remove("show");
    }, 3000);
}


/* =========================================================
   CONNECTION STATUS
   ========================================================= */

function setConnection(online, message) {
    const element = $("connection-state");
    if (!element) return;

    element.innerHTML = `
        <span class="status-dot ${online ? "online" : ""}"></span>
        ${escapeHTML(message)}
    `;
}


/* =========================================================
   HTML ESCAPING
   ========================================================= */

function escapeHTML(value) {
    return String(value ?? "").replace(
        /[&<>"']/g,
        character => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        })[character]
    );
}


/* =========================================================
   DATE AND TIME
   ========================================================= */

function formatDate(
    value,
    options = {
        day: "numeric",
        month: "long",
        year: "numeric"
    }
) {
    if (!value) return "Tanpa tanggal";

    const date = new Date(`${value}T00:00:00`);

    if (Number.isNaN(date.getTime())) {
        return "Tanggal tidak diketahui";
    }

    return new Intl.DateTimeFormat("id-ID", options).format(date);
}


function getToday() {
    const now = new Date();
    const offset = now.getTimezoneOffset() * 60000;

    return new Date(now.getTime() - offset)
        .toISOString()
        .slice(0, 10);
}


function getCurrentTime() {
    const now = new Date();

    const hours = String(
        now.getHours()
    ).padStart(2, "0");

    const minutes = String(
        now.getMinutes()
    ).padStart(2, "0");

    return `${hours}:${minutes}`;
}


/* =========================================================
   LEGACY MOOD COMPATIBILITY
   ========================================================= */

function normalizeMood(value) {
    if (!value) {
        return "😊 Bahagia";
    }

    const mood = String(value).trim();

    if (MOOD_OPTIONS.includes(mood)) {
        return mood;
    }

    const legacyMap = {
        "😊": "😊 Bahagia",
        "😌": "😊 Bahagia",
        "🙂": "😐 Biasa saja",
        "😐": "😐 Biasa saja",
        "😔": "😔 Sedih",
        "😤": "😡 Marah",
        "🥳": "🔥 Semangat",
        "😴": "😴 Lelah"
    };

    return legacyMap[mood] || "😊 Bahagia";
}


/* =========================================================
   APPLICATION VIEW
   ========================================================= */

function showWorkspace() {
    $("login-view").classList.add("hidden");
    $("workspace").classList.remove("hidden");
    $("mobile-nav").classList.remove("hidden");
    $("logout-button").classList.remove("hidden");

    $("sidebar-date").textContent = formatDate(getToday());

    $("today-label").textContent = formatDate(getToday(), {
        weekday: "long",
        day: "numeric",
        month: "long",
        year: "numeric"
    }).toUpperCase();
}


function showLogin() {
    $("login-view").classList.remove("hidden");
    $("workspace").classList.add("hidden");
    $("mobile-nav").classList.add("hidden");
    $("logout-button").classList.add("hidden");
}


/* =========================================================
   SESSION MANAGEMENT
   ========================================================= */

function handleExpiredSession() {
    token = "";
    localStorage.removeItem(CONFIG.TOKEN_KEY);
    showLogin();
}


function logout(showMessage = true) {
    token = "";
    localStorage.removeItem(CONFIG.TOKEN_KEY);

    journals = [];

    showLogin();
    setConnection(false, "Belum masuk");

    if (showMessage) {
        showToast("Kamu sudah keluar dari jurnal.");
    }
}


/* =========================================================
   LOGIN
   ========================================================= */

async function login(event) {
    event.preventDefault();

    const button = $("login-form").querySelector(
        'button[type="submit"]'
    );

    const password = $("login-password").value;
    const errorElement = $("login-error");

    errorElement.textContent = "";

    if (!password.trim()) {
        errorElement.textContent = "Kata sandi wajib diisi.";
        return;
    }

    button.disabled = true;
    button.textContent = "Memeriksa...";

    setConnection(false, "Memeriksa login");

    try {
        const response = await fetch(
            `${CONFIG.API_BASE}/api/auth/login`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ password })
            }
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Login gagal.");
        }

        if (!data.access_token) {
            throw new Error("Server tidak mengirim token login.");
        }

        token = data.access_token;

        localStorage.setItem(CONFIG.TOKEN_KEY, token);

        $("login-password").value = "";

        showWorkspace();
        setConnection(true, "Terhubung");

        await loadDashboard();

        showToast("Selamat datang di DIKA JOURNAL.");

    } catch (error) {
        errorElement.textContent = error.message;
        setConnection(false, "Login gagal");

    } finally {
        button.disabled = false;
        button.innerHTML = 'Masuk ke jurnal <span>→</span>';
    }
}


/* =========================================================
   DASHBOARD
   ========================================================= */

async function loadDashboard() {
    setConnection(true, "Memuat data");

    const results = await Promise.allSettled([
        loadJournals(),
        loadStatistics(),
        loadHistory(),
        loadAIModels(false)
    ]);

    const failed = results.some(
        result => result.status === "rejected"
    );

    setConnection(
        !failed,
        failed ? "Sebagian data gagal dimuat" : "Terhubung"
    );
}


/* =========================================================
   JOURNAL: LOAD
   ========================================================= */

async function loadJournals() {
    const search = $("search-input").value.trim();
    const category = $("category-filter").value;

    const params = new URLSearchParams({
        limit: String(CONFIG.JOURNAL_LIMIT),
        offset: "0"
    });

    if (search) params.set("search", search);
    if (category) params.set("category", category);

    try {
        const result = await api(
            `/api/journals?${params.toString()}`
        );

        journals = result.journals || [];

        renderJournals();

        await loadCategories();

    } catch (error) {
        $("journal-list").innerHTML = `
            <div class="empty-state">
                ${escapeHTML(error.message)}
            </div>
        `;

        throw error;
    }
}


/* =========================================================
   JOURNAL: RENDER
   ========================================================= */

function renderJournals() {
    const container = $("journal-list");

    if (!journals.length) {
        container.innerHTML = `
            <div class="empty-state">
                Belum ada catatan di sini.
                <br>
                Mulailah dengan menulis cerita pertamamu.
            </div>
        `;

        $("list-status").textContent = "";
        return;
    }

    container.innerHTML = journals.map(item => {
        const date = item.journal_date || "";
        const parts = date.split("-");

        const day = parts.length === 3 ? parts[2] : "—";

        const month = date
            ? formatDate(date, {
                month: "short",
                year: "numeric"
            })
            : "Tanpa tanggal";

        const content = item.content || "";
        const excerpt = content.slice(0, 280);

        const journalTime = item.journal_time
            ? String(item.journal_time).slice(0, 5)
            : "";

        return `
            <article class="journal-item">
                <div class="journal-date">
                    <strong>${escapeHTML(day)}</strong>
                    ${escapeHTML(month)}
                    ${
                        journalTime
                        ? `<span class="small">${escapeHTML(journalTime)}</span>`
                        : ""
                    }
                </div>

                <div class="journal-content">
                    <h3>${escapeHTML(item.title)}</h3>

                    <p>
                        ${escapeHTML(excerpt)}
                        ${content.length > 280 ? "…" : ""}
                    </p>

                    <div class="journal-meta">
                        ${
                            item.category
                            ? `<span class="tag">
                                ${escapeHTML(item.category)}
                               </span>`
                            : ""
                        }

                        ${
                            item.mood
                            ? `<span class="mood">
                                ${escapeHTML(item.mood)}
                               </span>`
                            : ""
                        }

                        ${
                            item.physical_condition
                            ? `<span class="tag">
                                ${escapeHTML(item.physical_condition)}
                               </span>`
                            : ""
                        }

                        ${
                            item.tags
                            ? `<span class="muted small">
                                ${escapeHTML(item.tags)}
                               </span>`
                            : ""
                        }
                    </div>
                </div>

                <button
                    class="item-menu"
                    type="button"
                    data-edit="${escapeHTML(item.id)}"
                    aria-label="Edit catatan"
                >···</button>
            </article>
        `;
    }).join("");

    $("list-status").textContent =
        `${journals.length} catatan ditampilkan`;
}


/* =========================================================
   JOURNAL: CATEGORY
   ========================================================= */

async function loadCategories() {
    const result = await api("/api/categories");

    const select = $("category-filter");
    const current = select.value;
    const categories = result.categories || [];

    select.innerHTML = `
        <option value="">Semua kategori</option>
        ${categories.map(category => `
            <option value="${escapeHTML(category)}">
                ${escapeHTML(category)}
            </option>
        `).join("")}
    `;

    select.value = current;
}


/* =========================================================
   STATISTICS
   ========================================================= */

async function loadStatistics() {
    const data = await api("/api/statistics");

    $("stat-total").textContent = data.total_journals ?? 0;
    $("stat-today").textContent = data.today_journals ?? 0;
    $("stat-categories").textContent =
        (data.categories || []).length;

    $("insight-total").textContent = data.total_journals ?? 0;
    $("insight-today").textContent = data.today_journals ?? 0;

    renderBreakdown(
        "category-breakdown",
        data.categories || []
    );

    renderBreakdown(
        "mood-breakdown",
        data.moods || []
    );

    const daily = (data.daily_activity || [])
        .slice(-12)
        .reverse();

    $("daily-activity").innerHTML = daily.length
        ? daily.map(row => `
            <div class="activity-row">
                <span>${escapeHTML(formatDate(row.date))}</span>
                <strong>${row.count} catatan</strong>
            </div>
        `).join("")
        : `
            <p class="muted small">
                Belum ada aktivitas tercatat.
            </p>
        `;
}


function renderBreakdown(id, rows) {
    const target = $(id);

    if (!rows.length) {
        target.innerHTML = `
            <p class="muted small">Belum ada data.</p>
        `;
        return;
    }

    const max = Math.max(
        ...rows.map(row => row.count),
        1
    );

    target.innerHTML = rows.map(row => {
        const width = Math.max(3, row.count / max * 100);

        return `
            <div class="breakdown-row">
                <span>${escapeHTML(row.name || "Lainnya")}</span>

                <div class="bar-track">
                    <div
                        class="bar-fill"
                        style="width:${width}%"
                    ></div>
                </div>

                <strong>${row.count}</strong>
            </div>
        `;
    }).join("");
}


/* =========================================================
   JOURNAL: CREATE / EDIT FORM
   ========================================================= */

function openEntry(item = null) {
    $("entry-form").reset();

    const isEditing = Boolean(item);

    $("entry-id").value = item?.id || "";
    $("entry-title").value = item?.title || "";
    $("entry-content").value = item?.content || "";

    $("entry-date").value =
        item?.journal_date || getToday();

    $("entry-category").value =
        item?.category || "Pribadi";

    $("entry-mood").value =
        normalizeMood(item?.mood);

    $("entry-physical").value =
        item?.physical_condition || "";

    /*
       Jurnal baru:
       Isi jam otomatis dari waktu lokal perangkat.

       Jurnal lama:
       Gunakan jam yang tersimpan.
       Jika belum memiliki jam, gunakan jam sekarang
       agar dapat dilengkapi saat diedit.
    */

    $("entry-time").value =
        item?.journal_time
            ? String(item.journal_time).slice(0, 5)
            : getCurrentTime();

    $("entry-tags").value = item?.tags || "";

    $("dialog-title").innerHTML = isEditing
        ? 'Edit <em>catatan.</em>'
        : 'Catatan <em>baru.</em>';

    $("delete-entry-button").classList.toggle(
        "hidden",
        !isEditing
    );

    $("entry-error").textContent = "";

    $("entry-dialog").showModal();
    $("entry-title").focus();
}


/* =========================================================
   JOURNAL: SAVE
   ========================================================= */

async function saveEntry(event) {
    event.preventDefault();

    const id = $("entry-id").value;
    const button = $("save-entry-button");

    const timeValue = $("entry-time").value.trim();

    const payload = {
        title: $("entry-title").value.trim(),
        content: $("entry-content").value.trim(),

        journal_date: $("entry-date").value,

        journal_time: timeValue || null,

        category:
            $("entry-category").value.trim() || "Pribadi",

        mood: $("entry-mood").value,

        physical_condition:
            $("entry-physical").value || null,

        tags: $("entry-tags").value.trim()
    };

    if (!payload.title || !payload.content) {
        $("entry-error").textContent =
            "Judul dan isi catatan wajib diisi.";
        return;
    }

    button.disabled = true;
    button.textContent = "Menyimpan...";
    $("entry-error").textContent = "";

    try {
        const result = await api(
            id ? `/api/journals/${id}` : "/api/journals",
            {
                method: id ? "PUT" : "POST",
                body: JSON.stringify(payload)
            }
        );

        $("entry-dialog").close();

        showToast(
            result.message || "Catatan berhasil disimpan."
        );

        await loadDashboard();

    } catch (error) {
        $("entry-error").textContent = error.message;

    } finally {
        button.disabled = false;
        button.textContent = "Simpan catatan";
    }
}


/* =========================================================
   JOURNAL: DELETE
   ========================================================= */

async function deleteEntry() {
    const id = $("entry-id").value;
    if (!id) return;

    const confirmed = confirm(
        "Hapus catatan ini secara permanen?\n\n" +
        "Data yang sudah dihapus tidak dapat dikembalikan."
    );

    if (!confirmed) return;

    const button = $("delete-entry-button");
    button.disabled = true;

    try {
        const result = await api(
            `/api/journals/${id}`,
            { method: "DELETE" }
        );

        $("entry-dialog").close();

        showToast(
            result.message || "Catatan berhasil dihapus."
        );

        await loadDashboard();

    } catch (error) {
        $("entry-error").textContent = error.message;

    } finally {
        button.disabled = false;
    }
}


/* =========================================================
   CSV EXPORT
   ========================================================= */

async function exportCSV() {
    try {
        const response = await fetch(
            `${CONFIG.API_BASE}/api/export/csv`,
            {
                headers: authHeaders(false)
            }
        );

        if (response.status === 401) {
            handleExpiredSession();
            throw new Error("Sesi login sudah berakhir.");
        }

        if (!response.ok) {
            const data = await response.json();
            throw new Error(
                data.detail || "Gagal mengunduh CSV."
            );
        }

        const blob = await response.blob();
        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");
        link.href = url;
        link.download = "dika_journal.csv";

        document.body.appendChild(link);
        link.click();
        link.remove();

        URL.revokeObjectURL(url);

        showToast("File CSV berhasil diunduh.");

    } catch (error) {
        showToast(error.message);
    }
}


/* =========================================================
   AI: MODEL SELECTION
   ========================================================= */

function getSelectedAIModel() {
    return selectedAIModel || "AUTO";
}


function updateAIModelStatus(message) {
    const status = $("ai-model-status");

    if (status) {
        status.textContent = message;
    }
}


function saveAIModel(model) {
    selectedAIModel = model || "AUTO";

    localStorage.setItem(
        CONFIG.MODEL_KEY,
        selectedAIModel
    );

    updateAIModelStatus(
        selectedAIModel === "AUTO"
            ? "Mode AUTO aktif · Gemini memilih model secara otomatis."
            : `Model aktif: ${selectedAIModel}`
    );
}


function populateAIModelSelect(models) {
    const select = $("ai-model-select");
    if (!select) return;

    const availableModels = [
        ...new Set(
            (models || [])
                .filter(model => typeof model === "string")
                .map(model => model.trim())
                .filter(Boolean)
        )
    ];

    const options = [
        {
            value: "AUTO",
            label: "AUTO · Pemilihan otomatis"
        },
        ...availableModels.map(model => ({
            value: model,
            label: model
        }))
    ];

    select.innerHTML = options.map(option => `
        <option value="${escapeHTML(option.value)}">
            ${escapeHTML(option.label)}
        </option>
    `).join("");

    const savedModel =
        localStorage.getItem(CONFIG.MODEL_KEY) || "AUTO";

    const isAvailable = options.some(
        option => option.value === savedModel
    );

    if (isAvailable) {
        select.value = savedModel;
        selectedAIModel = savedModel;
    } else {
        select.value = "AUTO";
        saveAIModel("AUTO");
    }

    updateAIModelStatus(
        selectedAIModel === "AUTO"
            ? `AUTO aktif · ${availableModels.length} model tersedia.`
            : `Model aktif: ${selectedAIModel}`
    );
}


async function loadAIModels(force = false) {
    const select = $("ai-model-select");
    const refreshButton = $("refresh-ai-models");

    if (!select) return;

    if (refreshButton) {
        refreshButton.disabled = true;
    }

    updateAIModelStatus(
        "Mengambil daftar model dari server Gemini..."
    );

    try {
        const path = force
            ? "/api/ai/models?force=true"
            : "/api/ai/models";

        const result = await api(path);

        const models = result.models || [];

        populateAIModelSelect(models);

        if (models.length === 0) {
            updateAIModelStatus(
                "Server belum mengembalikan daftar model. Mode AUTO tetap dipilih."
            );
        }

    } catch (error) {
        updateAIModelStatus(
            `Daftar model gagal dimuat: ${error.message}`
        );

        if (!select.options.length) {
            select.innerHTML = `
                <option value="AUTO">
                    AUTO · Pemilihan otomatis
                </option>
            `;
        }

        select.value = "AUTO";

        if (selectedAIModel !== "AUTO") {
            saveAIModel("AUTO");
        }

        throw error;

    } finally {
        if (refreshButton) {
            refreshButton.disabled = false;
        }
    }
}


function handleAIModelChange() {
    const select = $("ai-model-select");
    if (!select) return;

    saveAIModel(select.value);

    showToast(
        select.value === "AUTO"
            ? "Model AI diatur ke AUTO."
            : `Model AI diubah ke ${select.value}.`
    );
}


/* =========================================================
   AI: ANALYZE JOURNAL
   ========================================================= */

async function analyzeJournals() {
    const button = $("analyze-button");
    const output = $("analysis-result");

    if (!journals.length) {
        showToast("Belum ada jurnal untuk dianalisis.");
        return;
    }

    button.disabled = true;
    button.textContent = "Gemini sedang menganalisis...";

    output.classList.remove("hidden");
    output.textContent =
        "Sedang menganalisis catatan jurnal. Mohon tunggu.";

    try {
        const result = await api(
            "/api/ai/analyze",
            {
                method: "POST",
                body: JSON.stringify({
                    analysis_type: "Analisis keseluruhan",
                    additional: "",
                    selected_model: getSelectedAIModel()
                })
            }
        );

        output.textContent =
            result.answer || "Tidak ada jawaban.";

    } catch (error) {
        output.textContent =
            `Analisis belum berhasil: ${error.message}`;

    } finally {
        button.disabled = false;
        button.textContent =
            "✳ Analisis jurnal dengan Gemini";
    }
}


/* =========================================================
   AI: CHAT MESSAGE
   ========================================================= */

function addChatMessage(message, type) {
    const element = document.createElement("div");

    element.className = type === "user"
        ? "user-message"
        : "assistant-message";

    element.textContent = message;

    $("chat-messages").appendChild(element);

    $("chat-messages").scrollTop =
        $("chat-messages").scrollHeight;
}


/* =========================================================
   AI: ASK JOURNAL
   ========================================================= */

async function sendQuestion(event) {
    event.preventDefault();

    const input = $("chat-question");
    const question = input.value.trim();

    if (!question) return;

    addChatMessage(question, "user");
    input.value = "";

    const pending = document.createElement("div");
    pending.className = "assistant-message";
    pending.textContent =
        "Sedang mencari hubungan dalam catatanmu...";

    $("chat-messages").appendChild(pending);

    try {
        const result = await api(
            "/api/ai/chat",
            {
                method: "POST",
                body: JSON.stringify({
                    question,
                    selected_model: getSelectedAIModel()
                })
            }
        );

        pending.textContent =
            result.answer || "Tidak ada jawaban.";

        await loadHistory();

    } catch (error) {
        pending.textContent =
            `Belum berhasil: ${error.message}`;
    }

    $("chat-messages").scrollTop =
        $("chat-messages").scrollHeight;
}


/* =========================================================
   AI: HISTORY
   ========================================================= */

async function loadHistory() {
    const result = await api(
        `/api/ai/history?limit=${CONFIG.AI_HISTORY_LIMIT}`
    );

    const histories = result.histories || [];

    if (!histories.length) {
        $("ai-history").innerHTML = `
            <p class="muted small">
                Belum ada riwayat percakapan.
            </p>
        `;
        return;
    }

    $("ai-history").innerHTML = histories.map(item => {
        const answer = item.answer || "";

        return `
            <article class="history-item">
                <strong>
                    ${escapeHTML(item.question)}
                </strong>

                <p>
                    ${escapeHTML(answer.slice(0, 220))}
                    ${answer.length > 220 ? "…" : ""}
                </p>

                <span class="muted small">
                    ${escapeHTML(item.model || "Gemini")}
                </span>
            </article>
        `;
    }).join("");
}


/* =========================================================
   NAVIGATION
   ========================================================= */

function switchView(name) {
    currentView = name;

    document.querySelectorAll(".view").forEach(element => {
        element.classList.toggle(
            "active",
            element.id === `view-${name}`
        );
    });

    document.querySelectorAll(".nav-item").forEach(element => {
        element.classList.toggle(
            "active",
            element.dataset.view === name
        );
    });

    if (name === "insights") {
        loadStatistics().catch(error => {
            showToast(error.message);
        });
    }

    if (name === "assistant") {
        loadHistory().catch(error => {
            showToast(error.message);
        });
    }

    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });
}


/* =========================================================
   THEME
   ========================================================= */

function setupTheme() {
    const button = $("theme-button");

    const saved = localStorage.getItem(CONFIG.THEME_KEY);

    if (saved === "light") {
        applyTheme("light");
    } else {
        applyTheme("dark");
    }

    button.addEventListener("click", () => {
        const current =
            document.documentElement.dataset.theme;

        const next = current === "dark" ? "light" : "dark";

        applyTheme(next);

        localStorage.setItem(CONFIG.THEME_KEY, next);
    });
}


function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme;

    const button = $("theme-button");

    if (button) {
        button.textContent = theme === "dark" ? "☾" : "☀";
    }
}


/* =========================================================
   SEARCH DEBOUNCE
   ========================================================= */

function debounceSearch() {
    clearTimeout(searchTimer);

    searchTimer = setTimeout(() => {
        loadJournals().catch(error => {
            showToast(error.message);
        });
    }, 350);
}


/* =========================================================
   EVENT LISTENERS
   ========================================================= */

function setupEvents() {
    $("login-form").addEventListener("submit", login);

    $("toggle-password").addEventListener("click", () => {
        const input = $("login-password");

        input.type = input.type === "password"
            ? "text"
            : "password";

        $("toggle-password").textContent =
            input.type === "password" ? "Lihat" : "Tutup";
    });

    $("logout-button").addEventListener(
        "click",
        () => logout(true)
    );

    $("new-entry-button").addEventListener(
        "click",
        () => openEntry()
    );

    $("close-dialog").addEventListener(
        "click",
        () => $("entry-dialog").close()
    );

    $("cancel-entry").addEventListener(
        "click",
        () => $("entry-dialog").close()
    );

    $("entry-form").addEventListener(
        "submit",
        saveEntry
    );

    $("delete-entry-button").addEventListener(
        "click",
        deleteEntry
    );

    $("journal-list").addEventListener("click", event => {
        const button = event.target.closest("[data-edit]");
        if (!button) return;

        const item = journals.find(
            row => String(row.id) === button.dataset.edit
        );

        if (item) openEntry(item);
    });

    $("search-input").addEventListener(
        "input",
        debounceSearch
    );

    $("category-filter").addEventListener("change", () => {
        loadJournals().catch(error => {
            showToast(error.message);
        });
    });

    $("refresh-button").addEventListener("click", () => {
        loadDashboard().catch(error => {
            showToast(error.message);
        });
    });

    $("export-button").addEventListener(
        "click",
        exportCSV
    );

    $("analyze-button").addEventListener(
        "click",
        analyzeJournals
    );

    $("chat-form").addEventListener(
        "submit",
        sendQuestion
    );

    if ($("ai-model-select")) {
        $("ai-model-select").addEventListener(
            "change",
            handleAIModelChange
        );
    }

    if ($("refresh-ai-models")) {
        $("refresh-ai-models").addEventListener(
            "click",
            () => {
                loadAIModels(true).catch(error => {
                    showToast(
                        `Gagal memuat model: ${error.message}`
                    );
                });
            }
        );
    }

    document.querySelectorAll("[data-view]").forEach(button => {
        button.addEventListener("click", () => {
            switchView(button.dataset.view);
        });
    });

    document.querySelectorAll(".suggestion").forEach(button => {
        button.addEventListener("click", () => {
            $("chat-question").value =
                button.textContent.trim();

            $("chat-question").focus();
        });
    });

    setupTheme();
}


/* =========================================================
   SERVICE WORKER
   ========================================================= */

async function registerServiceWorker() {
    if (!("serviceWorker" in navigator)) return;

    try {
        await navigator.serviceWorker.register("./sw.js");

    } catch (error) {
        console.warn(
            "Service Worker registration failed:",
            error
        );
    }
}


/* =========================================================
   APPLICATION INITIALIZATION
   ========================================================= */

async function initialize() {
    setupEvents();

    await registerServiceWorker();

    if (!token) {
        showLogin();
        setConnection(false, "Belum masuk");
        return;
    }

    try {
        await api("/api/auth/me");

        showWorkspace();

        await loadDashboard();

    } catch (error) {
        logout(false);

        setConnection(
            false,
            "Silakan login kembali"
        );
    }
}


/* =========================================================
   START APPLICATION
   ========================================================= */

document.addEventListener(
    "DOMContentLoaded",
    initialize
);
