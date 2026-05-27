# FinDoc - Financial Document Management System 🚀

An enterprise-grade, vector-search-enabled **Financial Document Management System** designed for secure document archiving, dynamic Role-Based Access Control (RBAC), and fast semantic search using a local Retrieval-Augmented Generation (RAG) pipeline.

---

## 🌟 Key Features

*   **⚡ RAG Processing Pipeline**: High-speed, page-by-page PDF text extraction (using `PyMuPDF`), smart semantic text splitting, and vector embedding indexing.
*   **🔍 AI-Powered Semantic Search**: Cross-Encoder ranking (MS-MARCO) which sorts matching document segments by relevance logit scores, complete with visual progress metrics in the UI.
*   **🔐 Robust Role-Based Access Control (RBAC)**:
    *   **Admin**: Full permissions, system role management, console control, and soft document deletions.
    *   **Financial Analyst**: Document creation, PDF upload ingestion, and viewing.
    *   **Auditor**: Read-only access to all system archives.
    *   **Client**: Restricted to viewing only their own company-assigned documents.
*   **🎨 Premium Modern UI**: A sleek, dark-mode dashboard featuring clean animations, interactive drag-and-drop file upload signature verification, dynamic user action peeking, and modular drawers.
*   **💾 Database Layer**: Asynchronous SQLite (for local development) with auto-seeding core roles, easily convertible to PostgreSQL.

---

## 🛠️ Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend API** | Python 3.10+, **FastAPI**, Uvicorn, **SQLAlchemy (Async)**, Alembic, Pydantic v2 |
| **Databases** | **SQLite** (Relational), **Qdrant** (Vector Database for embeddings) |
| **Security** | JWT (JSON Web Tokens), OAuth2, Bcrypt hashing |
| **RAG Pipeline** | **PyMuPDF** (text extraction), **Langchain Text Splitters** (recursive splitting) |
| **Frontend** | Modern Vanilla JavaScript (ES6+), Vanilla CSS3, Responsive HTML5 |

---

## 📁 Repository Structure

```text
├── app/
│   ├── api/             # API routes & route endpoints (auth, docs, roles, rag)
│   ├── core/            # App configurations, database setup, RBAC permissions, security
│   ├── models/          # SQLAlchemy async models (user, role, document)
│   ├── schemas/         # Pydantic schemas for data validation
│   ├── services/        # Logic layers (Qdrant client, RAG index & search pipeline)
│   └── main.py          # FastAPI application initialization and startup lifecycle
├── frontend/            # Web application UI assets (HTML, CSS, App JS)
├── migrations/          # Alembic database schema migrations
├── assign_role.py       # Helper CLI script to assign user roles
├── docker-compose.yml   # Docker multi-service composition file
├── Dockerfile           # Backend application containerization file
├── entrypoint.sh        # Docker container bootstrap script
├── requirements.txt     # Python project dependencies
└── README.md            # Project documentation
```

---

## 🚀 Getting Started (Windows Installation Guide)

You can run the entire application either using **Docker Compose** or **Natively** on your local machine.

### Method A: The Docker Compose Way (Easiest)
1.  Make sure **Docker Desktop** is open and running on your machine.
2.  Open your terminal in the project directory and run:
    ```bash
    docker-compose up --build
    ```
3.  Access the application:
    *   **Frontend Dashboard**: Simply open the [frontend/index.html](frontend/index.html) file directly in your browser.
    *   **Swagger API Docs**: Open `http://localhost:8000/docs`.

---

### Method B: Native Windows Setup (PowerShell / CMD)

#### 1. Start Qdrant Vector Database
Qdrant is required to run the semantic search embedding store. Run a lightweight container:
```powershell
docker run -d -p 6333:6333 -p 6334:6334 -v "${PWD}/qdrant_storage:/qdrant/storage" qdrant/qdrant
```

#### 2. Set Up the Virtual Environment
Activate your existing Python virtual environment:
```powershell
# In Windows PowerShell:
.\venv\Scripts\Activate.ps1

# Or in standard Command Prompt (CMD):
.\venv\Scripts\activate.bat
```

#### 3. Install Core Dependencies & Upgrade Schema
Install the project packages (specifically pinned with `bcrypt==4.0.1` to maintain strict compatibility with `passlib`) and apply database migrations:
```powershell
pip install -r requirements.txt
alembic upgrade head
```

#### 4. Run the FastAPI Server
Launch the backend server:
```powershell
# Starts the server cleanly on port 8001
.\venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8001 --reload
```

#### 5. Serve the Frontend Dashboard
Run a local server to serve the frontend UI safely without file protocol CORS restrictions:
```powershell
python -m http.server 3000 --directory frontend
```
Now open your web browser and navigate to **`http://127.0.0.1:3000`**!

---

## 👥 Assigning Roles to New Users

When new users register, they are saved to the SQLite database without administrative permissions. To elevate a user:

1.  Open your activated virtual environment terminal.
2.  Run the role-mapping helper CLI script:
    ```powershell
    python assign_role.py <user_email> <role_name>
    ```
    *   **Example**: `python assign_role.py siddheshugale9@gmail.com "Admin"`
    *   *Supported roles: `"Admin"`, `"Financial Analyst"`, `"Auditor"`, `"Client"`*

---

## 🔒 Security & Optimization Note

*   **Bcrypt Portability**: The project environment explicitly pins `bcrypt==4.0.1` to avoid version 5.x incompatibilities with `passlib` on Windows architectures.
*   **Lazy-Loaded ML Engines**: Machine learning modules (`sentence-transformers`, `torch`) are lazy-loaded dynamically when searches are initiated. This guarantees the backend boots in **milliseconds** instead of seconds and runs perfectly even on resource-constrained development setups.
