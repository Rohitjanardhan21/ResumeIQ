# ResumeIQ — AI-Powered Resume Intelligence & Optimization Platform

> Upload → Analyze → Match → Optimize → Verify → Edit → Download

ResumeIQ transforms an existing resume into a job-specific, professionally formatted resume using a provided Job Description — without fabricating skills, experience, or qualifications.

---

## Architecture

```
resumeiq/
├── frontend/          # React + TypeScript + Tailwind CSS
├── backend/           # Python + FastAPI
│   └── app/
│       ├── api/       # HTTP route handlers
│       ├── core/      # Config, DB, security
│       ├── models/    # SQLAlchemy ORM models
│       ├── schemas/   # Pydantic request/response schemas
│       ├── services/  # Business logic
│       └── ml/        # AI/ML pipeline modules
├── data/              # Uploaded and generated files
├── docker-compose.yml
└── README.md
```

## Modules

| Module | Description |
|---|---|
| Resume Parser | Extracts text and structure from PDF/DOCX |
| Candidate Profiler | Builds structured candidate profiles |
| JD Analyzer | Extracts job requirements, skills, responsibilities |
| Matching Engine | Lightweight lexical similarity between candidate and JD |
| Skill Gap Analyzer | Identifies missing or unevidenced requirements |
| Resume Optimizer | Rewrites and restructures resume content via LLM |
| Integrity Engine | Validates every generated claim against original |
| Resume Editor | Side-by-side diff UI for accept/reject changes |
| Document Generator | Exports to PDF and DOCX |

## Tech Stack

- **Frontend**: React 18, TypeScript, Tailwind CSS, Zustand, React Query
- **Backend**: Python 3.11, FastAPI, SQLAlchemy, Alembic
- **Document Extraction**: PyMuPDF, python-docx
- **Matching**: Lightweight token-frequency similarity (no large model download required)
- **Generative AI**: Ollama (Qwen2.5-1.5B-Instruct or similar)
- **Database**: SQLite (dev) → PostgreSQL (prod)
- **Document Generation**: python-docx, WeasyPrint (PDF)
- **Deployment**: Docker, Docker Compose

## Quick Start — One Command

### Start everything together
```powershell
# Double-click start.bat  — OR — run in PowerShell:
.\start.ps1
```
This starts the backend, frontend, and Ollama in one go, then opens the app in your browser automatically.

### Stop everything
```powershell
.\stop.ps1
```

---

## Manual Start

### Prerequisites
- Docker & Docker Compose
- Node.js 18+ (for local frontend dev)
- Python 3.11+ (for local backend dev)
- Ollama (for local LLM inference)

### Run with Docker Compose
```bash
docker-compose up --build
```
- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

### Local Development

**Backend**
```bash
cd backend
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend**
```bash
cd frontend
npm install
npm run dev
```

### Pull the LLM (Ollama)
```bash
ollama pull qwen2.5:1.5b
```

## Environment Variables

Copy `.env.example` to `.env` in both `frontend/` and `backend/` and fill in values.

## Workspace privacy and stored data

Each browser creates an anonymous workspace. Its recovery key is kept in browser
storage; copy it from the dashboard before switching browsers or devices, then
choose **Restore a workspace** there. Anyone with this key can access that
workspace, so keep it private. Losing the key means the workspace cannot be
recovered.

Resume files and generated DOCX exports are stored in the configured database
(PostgreSQL is recommended for hosted deployments); PDFs are generated on demand.
Deleting a resume from the dashboard permanently removes its parsed content,
optimization sessions, and associated exports. Existing database records from
before workspace ownership was added are intentionally not assigned to a
workspace; they remain inaccessible through the API rather than being exposed to
a new browser workspace.

## API Reference

Full interactive docs available at `/docs` (Swagger) and `/redoc` once the backend is running.

## License

MIT
