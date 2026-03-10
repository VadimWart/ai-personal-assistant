# 🤖 AI Assistenten — Projektdokumentation

> **Was wurde gebaut? Was sind die Technologien? Warum wurde es so gemacht?**  
> Eine vollständige Full-Stack-Chat-Anwendung zur Kommunikation mit Google Gemini AI — aufgeteilt in ein Python-Backend und ein Next.js-Frontend. Die Anwendung unterstützt verschiedene KI-Rollen (Assistenten), persistente Gedächtnisse und Retrieval-Augmented Generation (RAG) mit eigenen Dokumenten.

---

## 📌 Projektübersicht

**AI Assistenten** ist eine Webanwendung, die eine Chat-Oberfläche bereitstellt, über die Nutzer in Echtzeit mit dem Google Gemini AI-Modell kommunizieren können. Das System speichert Chat-Verläufe in einer PostgreSQL-Datenbank und nutzt eine lokale ChromaDB für semantische Vektorsuche (RAG), um hochgeladene PDFs als Kontext in die Konversationen einzubinden.

```
Browser (User)  ──►  Next.js Frontend  ──►  FastAPI Backend  ──►  Google Gemini AI
                                                  │
                                                  ├──► PostgreSQL (Chat-Historie, User Profiles)
                                                  └──► ChromaDB (Embeddings für RAG)
```

---

## 🧱 Architektur: Frontend / Backend Trennung

Das Projekt wurde bewusst in zwei voneinander unabhängige Module aufgeteilt und nutzt Docker für die Infrastruktur:

| Bereich           | Technologie                     |
| ----------------- | ------------------------------- |
| **Frontend**      | Next.js 16 (App Router) + TS    |
| **Backend**       | Python + FastAPI                |
| **Infrastruktur** | Docker Compose (DB + Vektor-DB) |

**Warum getrennt?**

- **Klare Separation of Concerns (SoC)**
- **Skalierbarkeit**: Backend und Frontend können auf unterschiedlichen Diensten gehostet werden.
- **Microservice-Vorbereitung**: Die Architektur erlaubt einen einfachen Austausch einzelner Komponenten.

---

## 🔧 Backend

### Technologien

| Technologie           | Zweck                                     |
| --------------------- | ----------------------------------------- |
| **Python 3.12+**      | Programmiersprache                        |
| **FastAPI**           | REST-API-Framework (Async-first)          |
| **PostgreSQL**        | Relationale Hauptdatenbank                |
| **SQLAlchemy 2.0**    | Typsicheres ORM für Datenbankzugriff      |
| **ChromaDB**          | Lokale Vektordatenbank für RAG            |
| **Google GenAI SDK**  | Gemini AI Integration                     |
| **PyMuPDF**           | Text-Extraktion aus PDFs für RAG          |
| **Pydantic Settings** | Validierte, typsichere Umgebungsvariablen |

### Was wurde gebaut? (Die Architektur)

Das Backend wurde aus einem Monolithen in eine saubere, skalierbare Schichten-Architektur umgebaut (`routers` und `services`).

#### 1. REST API (`routers/`)

HTTP-Logik ist nach Feature-Bereichen getrennt:

| Endpunkte (Beispiele)            | Zuständigkeitsbereich                                |
| -------------------------------- | ---------------------------------------------------- |
| `/api/chat`, `/api/switch-role`  | `routers/chat.py` (Chats, Rollenwechsel)             |
| `/api/documents`, `/upload-pdf`  | `routers/documents.py` (RAG, PDF Uploads)            |
| `/api/memory`, `/api/onboarding` | `routers/memory.py` (Einstellungen, Langzeit Memory) |

#### 2. Datenbankmodell (`db.py` & PostgreSQL)

Das System nutzt PostgreSQL als relationale Datenbank (via Docker).
Es gibt drei Haupt-Modelle (SQLAlchemy ORM):

1. **`User`**: Nutzertabelle mit UUIDs, `clerk_id` für spätere Auth und einem Core Memory (`core_memory`) für Nutzerdetails.
2. **`RoleHistory`**: Speichert die Historie eines Nutzers mit einer spezifischen AI-Rolle per **JSONB** als kompakte Liste (Sliding Window Prinzip).
3. **`RoleSummary`**: Komprimierte Langzeit-Zusammenfassung älterer Konversationen via `Text`.

**Warum PostgreSQL statt SQLite?**  
SQLite war ideal für den Prototyp, aber PostgreSQL bietet besseren Support für JSONB-Typen, Skalierbarkeit für Multi-User-Systeme und ist Production-ready.

#### 3. AI & RAG Schicht (`services/`)

Die tatsächliche Kernlogik der Applikation ist von den Routern entkoppelt:

- **`rag.py`**: Verarbeitet PDFs, führt Word-basiertes Sliding-Window-Chunking durch, erstellt Embeddings (mit `text-embedding-004`) und speichert sie in **ChromaDB**. Beinhaltet auch die logische Vektorsuche.
- **`context_builder.py`**: Berechnet und formatiert den KI-Prompt als XML-Struktur. Es kombiniert den System-Prompt der aktuellen Rolle, das Core-Memory des Users, relevante RAG-Chunks und die jüngste Chat-Historie unter Einhaltung eines Token-Budgets.
- **`gemini.py`**: Steuert die reinen Calls gegen die Google Gemini API.

#### 4. Konfiguration (`config.py`)

Nutzung von `pydantic-settings` zur strikten Validierung:
Die App startet nicht, wenn z.B. der `GEMINI_API_KEY` in der `.env` Datei fehlt. Das schützt vor Laufzeitfehlern. Alle Secrets sind strikt von Git ausgeschlossen (`.gitignore`).

---

## 🎨 Frontend

### Technologien

| Technologie        | Zweck                                         |
| ------------------ | --------------------------------------------- |
| **Next.js 16**     | React Framework (App Router)                  |
| **TypeScript**     | Typsicherheit (Strict Mode)                   |
| **Tailwind CSS 4** | Utility-First CSS Styling                     |
| **Zustand**        | Globales, leichtgewichtiges State Management  |
| **Axios**          | HTTP-Client für API-Anfragen                  |
| **Radix UI**       | Accessible UI-Primitiven (Avatar, ScrollArea) |
| **Framer Motion**  | UI-Animationen                                |
| **react-markdown** | Markdown-Rendering der komplexen AI-Antworten |

### Was wurde gebaut?

#### 1. Komponentenstruktur

Die UI ist modular aufgebaut (`ChatContainer`, `MessageList`, `ChatInput`). Ein zentraler Container verwaltet den Zustand und reicht ihn an die untergeordneten Darstellungskomponenten weiter.

#### 2. State Management mit Zustand (`store.ts`)

Ich verzichte auf Redux-Overhead und React-Context-Hell. `Zustand` bietet einen globalen Store für Chat-Nachrichten, UI-Ladezustände und Fehler an, der performant von allen Komponenten gelesen und geschrieben werden kann.

#### 3. API-Client mit Axios (`api.ts`)

Zentralisierte Axios-Instanz generiert saubere Request/Response-Logs. Perfekt für konsistente Error-Behandlung in Kombination mit dem Backend.

#### 4. Markdown & Animationen

Die Antworten von Gemini (häufig Code-Blöcke, Listen, fettes Layout) werden mittels `react-markdown` gerendert. Begleitet von flüssigen Einblend-Animationen via `framer-motion`, was für eine moderne UX sorgt.

---

## 🐳 Infrastruktur & Docker

Die für das Backend benötigten Systemdienste sind in einer `docker-compose.yml` orchestriert:

- **PostgreSQL**: Relationelles Datastore (`16-alpine`)
- **ChromaDB**: Vektordatenbank (vollständig lokal und persistent via Volume)

Das Backend und Frontend selbst besitzen ebenfalls eigene `Dockerfile`s zur Vorbereitung für künftige Produktions-Deployments.

---

## 🔐 Sicherheit & Best Practices

| Prinzip                  | Umsetzung                                                                                                                                                                                                   |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **No secrets in code**   | Alle Keys und Datenbank-URIs liegen in einer `.env` Datei. Echte Keys gelangen nie in die Source Control. (Hinweis: Default Docker nutzt "secret" als dummy Passwort, das vor Prod gewechselt werden muss). |
| **Environment Examples** | Bereitstellung von `.env.example` Templates zur einfachen Konfiguration für andere Entwickler.                                                                                                              |
| **CORS**                 | Explizit konfiguriert (nur `localhost:3000` und `localhost:5500`), keine Wildcards.                                                                                                                         |
| **SQL-Injection Schutz** | Nutzung moderner ORM-Datenbankabfragen (SQLAlchemy `Mapped` Types) verhindert das direkte Executen von Raw SQL inkl. Escaping.                                                                              |
| **TypeScript Strict**    | Das gesamte Frontend ist stark typisiert. Keine überraschenden `any` Laufzeitfehler.                                                                                                                        |

---

## 📁 Projektstruktur (Übersicht)

```
AI-Bridge/
├── backend/                  # Python FastAPI Backend
│   ├── main.py               # App Einstiegspunkt & Server Config
│   ├── config.py             # Pydantic Enviroment Settings
│   ├── db.py                 # PostgreSQL ORM Models
│   ├── routers/              # HTTP Endpunkte (chat, memory, documents)
│   ├── services/             # Geschäftslogik (Gemini, RAG, Context)
│   ├── prompts/              # Markdown basierte KI-Persönlichkeiten
│   └── tests/                # Backend Tests
├── frontend/                 # Next.js Frontend
│   ├── app/                  # App Router Pages
│   ├── components/           # React Komponenten
│   ├── lib/                  # Utilities (Axios, Zustand Store)
│   └── .env.example          # Beispiel Env Variables
├── docker-compose.yml        # Infrastruktur Setup (Postgres, ChromaDB)
└── README.md                 # Setup Guide
```

---

## 💡 Zusammenfassung: Warum diese Entscheidungen?

| Entscheidung                   | Begründung                                                                                            |
| ------------------------------ | ----------------------------------------------------------------------------------------------------- |
| **FastAPI** statt Django/Flask | Modern, extrem schnell, typsicher und bietet Auto-Documentation.                                      |
| **PostgreSQL** statt SQLite    | Echte ID-Relationen (UUIDs), JSONB Datentyp für flexible Chat-Verläufe und Multi-User tauglich.       |
| **ChromaDB** statt Pinecone    | Vollständig lokal hostbar via Docker, Open Source, keine Limits oder Cloud-Vendor-Lock-in beim Start. |
| **SQLAlchemy 2.0**             | Typsicherheit und Vermeidung klassischer SQL-Injections.                                              |
| **Gemini 2.5 Flash**           | Sehr schnell, moderner Context-Window-Support, State of the Art.                                      |
| **Next.js** statt Vite(React)  | Direkter App-Router Support, exzellentes SEO (zukunftssicher) und schnelle Optimierung von Haus aus.  |
| **Zustand** statt Redux        | Wesentlich übersichtlicher, schneller aufzusetzen, ausreichend für Chat Apps.                         |
| **Tailwind CSS 4**             | Schnelles Prototyping direkt im JSX ohne CSS-File-Ping-Pong.                                          |
