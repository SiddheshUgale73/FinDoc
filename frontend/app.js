// API Gateway Base Configuration
const API_BASE = "http://127.0.0.1:8001/api/v1";

// Global Client State
let jwtToken = localStorage.getItem("token") || "";
let activeUser = null;
let selectedFile = null;

// Initialize app on launch
document.addEventListener("DOMContentLoaded", () => {
    initApp();
    setupDropzone();
});

function initApp() {
    if (jwtToken) {
        loadUserProfile();
    } else {
        showAuthSection();
    }
}

// 🔓 Section Visibility Resolvers
function showAuthSection() {
    document.getElementById("auth-section").classList.add("active");
    document.getElementById("dashboard-section").classList.remove("active");
    document.getElementById("nav-actions").innerHTML = `<span class="badge role-badge">Guest Session</span>`;
}

function showDashboard() {
    document.getElementById("auth-section").classList.remove("active");
    document.getElementById("dashboard-section").classList.add("active");
    
    // Header greeting
    const userName = activeUser.full_name || activeUser.email.split("@")[0];
    document.getElementById("nav-actions").innerHTML = `
        <span class="user-status-text">Active: <span id="nav-user-greet">${userName}</span></span>
        <button class="action-btn border-btn btn-small" onclick="handleLogout()">Sign Out</button>
    `;

    // Identity Profile Card
    document.getElementById("user-email").textContent = activeUser.email;
    document.getElementById("user-company").textContent = activeUser.company_name || "Unassigned Enterprise";
    
    // Resolve primary role
    const assignedRoles = activeUser.roles.map(r => r.name);
    const primaryRole = assignedRoles.includes("Admin") ? "Admin" : 
                        assignedRoles.includes("Financial Analyst") ? "Financial Analyst" :
                        assignedRoles.includes("Auditor") ? "Auditor" :
                        assignedRoles.includes("Client") ? "Client" : "Standard User";
    
    const roleBadge = document.getElementById("user-role-badge");
    roleBadge.textContent = primaryRole;
    
    // Dynamic permissions mapping lookup
    const permissions = activeUser.is_superuser || assignedRoles.includes("Admin") ? 
                        ["document:create", "document:read", "document:update", "document:delete", "role:manage"] :
                        primaryRole === "Financial Analyst" ? ["document:create", "document:read", "document:update"] :
                        primaryRole === "Auditor" ? ["document:read"] :
                        primaryRole === "Client" ? ["document:read_own"] : [];
    
    let permsHTML = "";
    permissions.forEach(p => {
        permsHTML += `<span class="perm-item">${p}</span>`;
    });
    document.getElementById("user-permissions-list").innerHTML = permsHTML || `<span class="perm-item">None</span>`;

    // Secure Panel visibility: Admin management console
    if (activeUser.is_superuser || assignedRoles.includes("Admin")) {
        document.getElementById("admin-panel").style.display = "block";
    } else {
        document.getElementById("admin-panel").style.display = "none";
    }

    // Secure Panel visibility: Ingest PDF Upload toggle button
    const uploadToggle = document.getElementById("upload-panel-toggle");
    if (activeUser.is_superuser || assignedRoles.includes("Admin") || assignedRoles.includes("Financial Analyst")) {
        uploadToggle.style.display = "block";
    } else {
        uploadToggle.style.display = "none";
    }

    // Load documents grid
    loadDocumentsGrid();
}

// 🔐 Authentication Toggles & Handlers
function toggleAuthTab(tab) {
    const tabLogin = document.getElementById("tab-login");
    const tabRegister = document.getElementById("tab-register");
    const formLogin = document.getElementById("login-form");
    const formRegister = document.getElementById("register-form");

    if (tab === 'login') {
        tabLogin.classList.add("active");
        tabRegister.classList.remove("active");
        formLogin.classList.add("active");
        formRegister.classList.remove("active");
    } else {
        tabLogin.classList.remove("active");
        tabRegister.classList.add("active");
        formLogin.classList.remove("active");
        formRegister.classList.add("active");
    }
}

async function handleLogin(event) {
    event.preventDefault();
    const email = document.getElementById("login-email").value;
    const password = document.getElementById("login-password").value;
    const errorEl = document.getElementById("login-error");
    errorEl.textContent = "";

    const formData = new URLSearchParams();
    formData.append("username", email);
    formData.append("password", password);

    try {
        const res = await fetch(`${API_BASE}/auth/login`, {
            method: "POST",
            body: formData
        });
        const data = await res.json();
        
        if (!res.ok) {
            throw new Error(data.detail || "Authentication credentials refused.");
        }

        jwtToken = data.access_token;
        localStorage.setItem("token", jwtToken);
        await loadUserProfile();
    } catch (e) {
        errorEl.textContent = e.message;
    }
}

async function handleRegister(event) {
    event.preventDefault();
    const email = document.getElementById("reg-email").value;
    const fullName = document.getElementById("reg-name").value;
    const company = document.getElementById("reg-company").value;
    const password = document.getElementById("reg-password").value;
    const errorEl = document.getElementById("register-error");
    const successEl = document.getElementById("register-success");
    
    errorEl.textContent = "";
    successEl.textContent = "";

    try {
        const res = await fetch(`${API_BASE}/auth/register`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                email: email,
                full_name: fullName || null,
                company_name: company || null,
                password: password
            })
        });
        const data = await res.json();

        if (!res.ok) {
            throw new Error(data.detail || "Account registration declined.");
        }

        successEl.textContent = "Account registered successfully! Switching to sign in...";
        setTimeout(() => {
            toggleAuthTab('login');
            document.getElementById("login-email").value = email;
        }, 1500);
    } catch (e) {
        errorEl.textContent = e.message;
    }
}

async function loadUserProfile() {
    try {
        const res = await fetch(`${API_BASE}/auth/me`, {
            headers: { "Authorization": `Bearer ${jwtToken}` }
        });
        
        if (res.status === 401) {
            handleLogout();
            return;
        }

        activeUser = await res.json();
        showDashboard();
    } catch (e) {
        console.error("Profile load failure:", e);
        showAuthSection();
    }
}

function handleLogout() {
    jwtToken = "";
    activeUser = null;
    localStorage.removeItem("token");
    showAuthSection();
}

// 👥 Admin Actions: Role Assignment
async function handleRoleAssignment(event) {
    event.preventDefault();
    const userId = parseInt(document.getElementById("assign-user-id").value);
    const roleName = document.getElementById("assign-role-name").value;
    const successEl = document.getElementById("role-success");
    const errorEl = document.getElementById("role-error");

    successEl.textContent = "";
    errorEl.textContent = "";

    try {
        const res = await fetch(`${API_BASE}/roles/assign-role`, {
            method: "POST",
            headers: {
                "Authorization": `Bearer ${jwtToken}`,
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                user_id: userId,
                role_name: roleName
            })
        });
        const data = await res.json();

        if (!res.ok) {
            throw new Error(data.detail || "Role assignment transaction failed.");
        }

        successEl.textContent = `Successfully assigned '${roleName}' role!`;
        document.getElementById("role-assign-form").reset();
    } catch (e) {
        errorEl.textContent = e.message;
    }
}

// 📂 Document Repository Management
async function loadDocumentsGrid() {
    const loadingEl = document.getElementById("docs-loading");
    const containerEl = document.getElementById("docs-table-container");
    const tbodyEl = document.getElementById("documents-tbody");
    const emptyEl = document.getElementById("docs-empty-state");

    loadingEl.style.display = "block";
    containerEl.style.display = "none";
    emptyEl.style.display = "none";
    tbodyEl.innerHTML = "";

    try {
        const res = await fetch(`${API_BASE}/documents/`, {
            headers: { "Authorization": `Bearer ${jwtToken}` }
        });
        const docs = await res.json();

        loadingEl.style.display = "none";
        containerEl.style.display = "block";

        if (!docs || docs.length === 0) {
            emptyEl.style.display = "block";
            return;
        }

        docs.forEach(doc => {
            const dateStr = new Date(doc.created_at).toLocaleDateString(undefined, {
                year: 'numeric', month: 'short', day: 'numeric'
            });

            // Dynamically show soft delete action ONLY if user possesses Admin role
            const userRoles = activeUser.roles.map(r => r.name);
            const isAdmin = activeUser.is_superuser || userRoles.includes("Admin");
            const deleteBtn = isAdmin ? 
                `<button class="action-btn btn-red btn-small" onclick="handleDocumentDeletion('${doc.document_id}')">Delete</button>` : "";

            tbodyEl.innerHTML += `
                <tr>
                    <td><strong>${doc.title}</strong></td>
                    <td><span class="badge role-badge">${doc.company_name}</span></td>
                    <td><code>${doc.document_type}</code></td>
                    <td>${dateStr}</td>
                    <td class="align-right">
                        <div class="table-actions">
                            <button class="action-btn border-btn btn-small" onclick="viewDocumentChunks('${doc.document_id}')">View Chunks</button>
                            ${deleteBtn}
                        </div>
                    </td>
                </tr>
            `;
        });
    } catch (e) {
        loadingEl.textContent = "Error communicating with database archive.";
        console.error("Grid load failure:", e);
    }
}

// 📁 Styled Drag & Drop PDF upload peeker
function setupDropzone() {
    const dropzone = document.getElementById("pdf-dropzone");
    
    // Drag enters/over dropzone highlights
    ['dragenter', 'dragover'].forEach(eventName => {
        dropzone.addEventListener(eventName, (e) => {
            e.preventDefault();
            dropzone.classList.add('dragover');
        }, false);
    });

    // Drag leaves dropzone
    ['dragleave', 'drop'].forEach(eventName => {
        dropzone.addEventListener(eventName, (e) => {
            e.preventDefault();
            dropzone.classList.remove('dragover');
        }, false);
    });

    // Capture dropped files
    dropzone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length > 0) {
            processFileSelected(files[0]);
        }
    });
}

function triggerFileInput() {
    document.getElementById("up-file").click();
}

function handleFileSelect(event) {
    const files = event.target.files;
    if (files.length > 0) {
        processFileSelected(files[0]);
    }
}

// Async peeking at physical bytes before uploading!
async function processFileSelected(file) {
    const statusText = document.getElementById("dropzone-text");
    
    // 1. Basic extension name checks
    if (!file.name.endsWith(".pdf") && file.type !== "application/pdf") {
        statusText.innerHTML = `<span class="error-msg">Failed: File must be a PDF format.</span>`;
        selectedFile = null;
        return;
    }

    // 2. High-security Peeking at PDF Magic Bytes
    statusText.textContent = "Scanning file signature...";
    const reader = new FileReader();
    reader.onload = function(e) {
        const bytes = new Uint8Array(e.target.result).subarray(0, 4);
        let header = "";
        for (let i = 0; i < bytes.length; i++) {
            header += String.fromCharCode(bytes[i]);
        }
        
        if (header === "%PDF") {
            statusText.innerHTML = `Loaded: <strong>${file.name}</strong> (${(file.size / 1024).toFixed(1)} KB)`;
            selectedFile = file;
        } else {
            statusText.innerHTML = `<span class="error-msg">Failed: File is not a valid PDF document.</span>`;
            selectedFile = null;
        }
    };
    reader.readAsArrayBuffer(file.slice(0, 4));
}

function toggleUploadDrawer() {
    const drawer = document.getElementById("upload-drawer");
    const toggleBtn = document.getElementById("upload-panel-toggle");
    
    if (drawer.style.display === "none") {
        drawer.style.display = "block";
        toggleBtn.textContent = "Close Drawer";
    } else {
        drawer.style.display = "none";
        toggleBtn.textContent = "Upload PDF";
    }
}

async function handleFileUpload(event) {
    event.preventDefault();
    const title = document.getElementById("up-title").value;
    const company = document.getElementById("up-company").value;
    const type = document.getElementById("up-type").value;
    const statusEl = document.getElementById("upload-status");
    const errorEl = document.getElementById("upload-error");

    statusEl.textContent = "";
    errorEl.textContent = "";

    if (!selectedFile) {
        errorEl.textContent = "Please select or drag a valid PDF file.";
        return;
    }

    statusEl.textContent = "Ingesting file metadata and registering background worker...";
    
    const formData = new FormData();
    formData.append("title", title);
    formData.append("company_name", company);
    formData.append("document_type", type);
    formData.append("file", selectedFile);

    try {
        // Post upload to background worker endpoint
        const res = await fetch(`${API_BASE}/rag/index-document`, {
            method: "POST",
            headers: { "Authorization": `Bearer ${jwtToken}` },
            body: formData
        });
        const data = await res.json();

        if (!res.ok) {
            throw new Error(data.detail || "PDF upload transaction declined.");
        }

        statusEl.textContent = "Ingestion accepted! RAG parsing running in background.";
        document.getElementById("upload-form").reset();
        document.getElementById("dropzone-text").innerHTML = "Drag & Drop your PDF file here or <span>browse</span>";
        selectedFile = null;
        
        setTimeout(() => {
            toggleUploadDrawer();
            loadDocumentsGrid();
        }, 1500);
    } catch (e) {
        errorEl.textContent = e.message;
        statusEl.textContent = "";
    }
}

async function handleDocumentDeletion(docId) {
    if (!confirm("Are you sure you want to soft delete this document and clear its vector index?")) {
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/rag/remove-document/${docId}`, {
            method: "DELETE",
            headers: { "Authorization": `Bearer ${jwtToken}` }
        });
        const data = await res.json();

        if (!res.ok) {
            throw new Error(data.detail || "Deletion transaction declined.");
        }

        alert("Document successfully soft-deleted!");
        loadDocumentsGrid();
    } catch (e) {
        alert(`Deletion failed: ${e.message}`);
    }
}

// 🖼️ Context Explorer Modal View
async function viewDocumentChunks(docId) {
    const modal = document.getElementById("context-modal");
    const bodyEl = document.getElementById("modal-context-body");
    const titleEl = document.getElementById("modal-doc-title");
    
    titleEl.textContent = "Retrieving context chunks...";
    bodyEl.innerHTML = `<div class="table-loading">Scrolling vector chunks payload...</div>`;
    modal.classList.add("active");

    try {
        const res = await fetch(`${API_BASE}/rag/context/${docId}`, {
            headers: { "Authorization": `Bearer ${jwtToken}` }
        });
        const data = await res.json();

        if (!res.ok) {
            throw new Error(data.detail || "Context retrieval failed.");
        }

        titleEl.textContent = data.title;
        
        if (!data.chunks || data.chunks.length === 0) {
            bodyEl.innerHTML = `<div class="empty-state">No text chunks indexed for this document. Background worker may still be processing.</div>`;
            return;
        }

        let chunksHTML = "";
        data.chunks.forEach(chunk => {
            chunksHTML += `
                <div class="modal-chunk-card">
                    <span class="chunk-tag">Chunk Index #${chunk.chunk_index}</span>
                    <p class="chunk-body-text">${chunk.text}</p>
                </div>
            `;
        });
        bodyEl.innerHTML = chunksHTML;
    } catch (e) {
        titleEl.textContent = "Error";
        bodyEl.innerHTML = `<div class="error-msg">${e.message}</div>`;
    }
}

function closeContextModal(event) {
    document.getElementById("context-modal").classList.remove("active");
}

// 🔍 RAG Semantic Search with MS-MARCO scoring meters
async function handleSemanticSearch(event) {
    event.preventDefault();
    const query = document.getElementById("search-query").value;
    const filterCompany = document.getElementById("search-filter-company").value;
    const filterType = document.getElementById("search-filter-type").value;
    
    const resultsArea = document.getElementById("search-results-area");
    const resultsList = document.getElementById("search-results-list");

    resultsArea.style.display = "block";
    resultsList.innerHTML = `<div class="table-loading">Retrieving chunks & generating MS-MARCO score metrics...</div>`;

    const payload = {
        query: query,
        top_k: 5
    };

    // Append filter options if provided
    if (filterCompany || filterType) {
        payload.filters = {};
        if (filterCompany) payload.filters.company_name = filterCompany;
        if (filterType) payload.filters.document_type = filterType;
    }

    try {
        const res = await fetch(`${API_BASE}/rag/search`, {
            method: "POST",
            headers: {
                "Authorization": `Bearer ${jwtToken}`,
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        });
        const matches = await res.json();

        if (!res.ok) {
            throw new Error(matches.detail || "Search request declined.");
        }

        if (!matches || matches.length === 0) {
            resultsList.innerHTML = `<div class="empty-state">No semantic matches found for this query.</div>`;
            return;
        }

        let resultsHTML = "";
        matches.forEach(match => {
            // Map MS-MARCO logit score (typically -10 to +10) into a continuous progress percentage representation
            const logit = match.relevance_score;
            // Map: -5 to +5 maps reasonably to 0-100%
            let percentage = Math.round(((logit + 5) / 10) * 100);
            percentage = Math.max(0, Math.min(100, percentage)); // Clamp between 0-100%

            resultsHTML += `
                <div class="result-item">
                    <div class="result-header">
                        <div class="result-doc-info">
                            Source: <span>${match.document_title}</span>
                            <span class="badge role-badge btn-small">${match.company_name}</span>
                        </div>
                        <div class="score-indicator">
                            <span class="score-num">Score: ${logit.toFixed(2)}</span>
                            <div class="progress-track">
                                <div class="progress-bar" style="width: ${percentage}%"></div>
                            </div>
                        </div>
                    </div>
                    <p class="result-text">${match.chunk_text}</p>
                </div>
            `;
        });
        resultsList.innerHTML = resultsHTML;
    } catch (e) {
        resultsList.innerHTML = `<div class="error-msg">${e.message}</div>`;
    }
}
