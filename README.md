# Scriptoria — Generative AI-Powered Film Pre-Production System

Scriptoria is a full-stack, AI-powered film pre-production platform designed to simplify and enhance the filmmaking process. It helps filmmakers develop stories, generate screenplays, manage characters, plan production workflows, and organize creative ideas using Generative AI.

## ✨ Key Features

- **AI Story Generation:** Generate detailed stories using selected genres, project formats, tones, and moods.
- **Multilingual Story Generation:** Generate stories in 12 supported languages, including Telugu, Hindi, Tamil, English, and more.
- **Dual-Language Stories:** Generate stories in the selected language alongside an English version.
- **Multilingual Text-to-Speech:** Generate MP3 narration using Sarvam AI and Edge Neural TTS.
- **Screenplay Editor:** Create and edit screenplays.
- **Character Management:** Organize and manage film characters.
- **Character Relationships:** Explore relationships between characters.
- **Production Planning:** Manage costumes, props, scenes, and production workflows.
- **AI Director Assistant:** Get AI-powered creative assistance.
- **Theme Support:** Light and dark modes.
- **Responsive UI:** Designed for desktop, tablet, and mobile devices.
- **Authentication:** Login, registration, OTP verification, and password reset.

## 🛠️ Tech Stack

- **Frontend:** React.js, JavaScript, HTML5, CSS3, Vite
- **Backend:** Python, Flask, Gunicorn
- **Database:** SQLite3
- **AI / LLM:** Groq Cloud API
- **Text-to-Speech:** Sarvam AI and Microsoft Edge Neural TTS
- **Vector Search:** ChromaDB and FAISS
- **Embeddings:** Hugging Face Sentence Transformers
- **Version Control:** Git and GitHub
- **Frontend Deployment:** Vercel

## 📁 Project Structure

```text
Scriptoria/
├── frontend/
│   ├── public/
│   │   └── images/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── App.jsx
│   │   ├── index.css
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
│
├── backend/
│   ├── app/
│   │   ├── db/
│   │   ├── routes/
│   │   ├── services/
│   │   ├── utils/
│   │   ├── __init__.py
│   │   └── config.py
│   ├── requirements.txt
│   ├── run.py
│   └── wsgi.py
│
├── .gitignore
└── README.md
```

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.10 or later (check compatibility with your dependencies)
- Node.js and npm
- Git
- Groq API key
- Sarvam AI API key (for supported TTS features)

### 1. Clone the Repository

```bash
git clone https://github.com/Hema441/Scriptoria.git
cd Scriptoria
```

### 2. Backend Setup

```powershell
cd backend

python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt

# Create your environment file
Copy-Item .env.example .env

python run.py
```

Configure the required API keys and environment variables in `backend/.env`.

### 3. Frontend Setup

Open a second terminal:

```powershell
cd frontend

npm install

Copy-Item .env.example .env

npm run dev
```

Configure the backend API URL in `frontend/.env` according to your local backend configuration.

### 4. Production Backend

For production environments:

```bash
cd backend
gunicorn -c gunicorn.conf.py wsgi:app
```

## 🔐 Environment Variables

Keep all API keys and secrets in local environment files.

- Groq API credentials
- Sarvam AI credentials
- Flask secret key
- Frontend backend API URL
- Other configuration required by the application

Never commit `.env` files, private credentials, or database files containing user information.

## 🌐 Supported Languages

English, Telugu, Hindi, Tamil, Kannada, Malayalam, Bengali, Marathi, Spanish, French, Arabic, and Japanese.

## 🚀 Deployment

- **Frontend:** Vercel
- **Backend:** Python-compatible hosting platform supporting Flask and Gunicorn.
- **Database:** Configure persistent storage for SQLite or migrate to a production database when required.

Ensure CORS, environment variables, API URLs, and persistent storage are configured before deployment.

## 👩‍💻 Author

**Hema Battula**

GitHub: https://github.com/Hema441

## 📄 License

Add your chosen open-source license here if you intend to distribute the project under one.
