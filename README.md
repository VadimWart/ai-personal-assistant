# AI Personal Assistant

AI Personal Assistant is a modern, real-time chat application effectively "bridging" the gap between users and advanced AI models. It features a sleek, responsive frontend built with Next.js 16 and a robust Python backend powered by FastAPI, Google's Gemini AI, PostgreSQL, and ChromaDB.

## 🚀 Features

- **Real-time AI Chat**: Seamless conversation with Google's Gemini models.
- **Modern UI/UX**: Built with a responsive design, smooth animations (Framer Motion), and a clean aesthetic using Tailwind CSS v4.
- **RAG & Vector Search**: Harnesses ChromaDB to build semantic search context.
- **Document Processing**: Ability to parse PDFs with PyMuPDF.
- **Chat History**: Persists user conversations in PostgreSQL via SQLAlchemy.
- **Optimistic UI**: Immediate feedback for user actions.
- **Type-Safe**: Full TypeScript support on the frontend.

## 🛠️ Tech Stack

### Frontend

- **Framework**: [Next.js 16](https://nextjs.org/) (App Router), React 19
- **Language**: TypeScript
- **Styling**: [Tailwind CSS v4](https://tailwindcss.com/)
- **Component Primitives**: [Radix UI](https://www.radix-ui.com/)
- **State Management**: [Zustand](https://github.com/pmndrs/zustand)
- **Animations**: [Framer Motion](https://www.framer.com/motion/)

### Backend

- **Framework**: [FastAPI](https://fastapi.tiangolo.com/)
- **Language**: Python 3.12+
- **AI Integration**: [Google GenAI SDK](https://ai.google.dev/)
- **Database**: PostgreSQL (via SQLAlchemy / psycopg2)
- **Vector DB**: ChromaDB
- **Document Parsing**: PyMuPDF
- **Package Manager**: `uv`

## 📋 Prerequisites

- **Node.js**: v20+ recommended
- **Python**: v3.12+
- **Docker**: For running PostgreSQL and ChromaDB containers
- **Google API Key**: API key for Gemini (Get it [here](https://aistudio.google.com/app/apikey))

## 🏁 Getting Started

Follow these instructions to get the project up and running on your local machine.

### 1. Repository & Infrastructure Setup

First, clone the repository and start the required database services (PostgreSQL & ChromaDB) via Docker.

```bash
git clone <repository-url>
cd AI-Bridge

# Start PostgreSQL & ChromaDB
docker-compose up -d
```

> ⚠️ **Security Warning:** The default `docker-compose.yml` uses dummy passwords (`secret`) for the PostgreSQL database. This is safe for local development, but make sure to change credentials before deploying to production.

### 2. Backend Setup

The FastAPI backend handles the AI logic, embeddings, and database connections.

```bash
cd backend

# Create a virtual environment and sync dependencies using uv (recommended)
uv sync

# Create a .env file and add your configuration
cat <<EOF > .env
GEMINI_API_KEY=your_api_key_here
DATABASE_URL=postgresql+psycopg2://assistant:secret@localhost:5432/ai_assistant
CHROMA_HOST=localhost
CHROMA_PORT=8001
EOF
```

**Run the Backend:**

```bash
uv run uvicorn main:app --reload --port 8009
```
The API will be available at `http://localhost:8009`.

### 3. Frontend Setup

The frontend is a Next.js application.

```bash
cd ../frontend

# Install dependencies
npm install

# Run the development server
npm run front
```

Open [http://localhost:3000](http://localhost:3000) to view the application.

## 📂 Project Structure

```
AI-Bridge/
├── backend/                # FastAPI Backend Workspace
│   ├── pyproject.toml      # Dependency specification (uv)
│   └── ...                 # API Routes, Database Models, Gemini Integration
├── frontend/               # Next.js Frontend Framework
│   ├── package.json        # Frontend dependencies
│   ├── app/                # App Router pages
│   └── components/         # React components (ChatInput, MessageList, etc.)
├── docker-compose.yml      # Infrastructure (PostgreSQL, ChromaDB)
└── README.md
```
