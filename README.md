# Scriptoria — Generative AI-Powered Film Pre-Production System

Full-stack Generative AI project for film pre-production workflows.

## Tech Stack

- **Frontend:** React.js, HTML5, CSS, JavaScript, Tailwind CSS, Vite (deployed on Vercel)
- **Backend:** Python (Flask + Gunicorn)
- **Database:** SQLite3
- **AI / LLM:** Groq Cloud API & Groq-supported LLM models
- **Vector Databases:** ChromaDB & FAISS
- **Embeddings:** Hugging Face models (`sentence-transformers`)
- **Version Control:** Git & GitHub

## Project Structure

```text
Scriptoria/
├── frontend/                  # React + Vite + Tailwind CSS
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/api.js
│   │   ├── App.jsx
│   │   ├── index.css
│   │   └── main.jsx
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── vercel.json
│   └── vite.config.js
├── backend/                   # Python + SQLite3 + AI Services
│   ├── app/
│   │   ├── db/sqlite.py
│   │   ├── routes/health.py
│   │   ├── services/
│   │   │   ├── embedding_service.py
│   │   │   ├── groq_service.py
│   │   │   └── vector_service.py
│   │   ├── __init__.py
│   │   └── config.py
│   ├── .env.example
│   ├── gunicorn.conf.py
│   ├── requirements.txt
│   ├── run.py
│   └── wsgi.py
├── .gitignore
└── README.md
```

## Setup

### 1. Backend (Python)

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python run.py
```

Production with Gunicorn (Linux/macOS):

```bash
gunicorn -c gunicorn.conf.py wsgi:app
```

### 2. Frontend (React + Vite + Tailwind CSS)

```bash
cd frontend
npm install
copy .env.example .env
npm run dev
```
