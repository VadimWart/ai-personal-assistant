# 🤖 AI Assistant - Projektanalyse & Dokumentation

Diese Dokumentation bietet eine detaillierte Übersicht über die Architektur, die implementierten Funktionen und den aktuellen Entwicklungsstand des "AI Personal Assistant" Projekts.

---

## 🏗️ Architektur & Technologie-Stack

Das Projekt ist als moderne Full-Stack-Anwendung konzipiert, die strikt in Frontend und Backend getrennt ist. Diese Separation of Concerns (SoC) ermöglicht eine unabhängige Skalierung und Entwicklung der Komponenten.

### 🌐 Frontend (Next.js)
Das Frontend ist eine Single-Page-Application (SPA) gebaut mit Next.js.
*   **Framework:** Next.js 16 (App Router)
*   **Sprache:** TypeScript (für typsicheren Code)
*   **Styling:** Tailwind CSS v4 für Utility-First Styling
*   **UI-Komponenten:** Radix UI (für zugängliche Komponenten-Primitive)
*   **Animationen:** Framer Motion (für flüssige UI-Übergänge)
*   **State Management:** Zustand (für einen leichtgewichtigen, globalen State)
*   **HTTP-Client:** Axios (für API-Kommunikation)
*   **Markdown:** `react-markdown` zur Darstellung von formatierten AI-Antworten.

### ⚙️ Backend (FastAPI)
Das Backend ist in Python geschrieben und nutzt FastAPI für eine performante, asynchrone REST-API.
*   **Framework:** FastAPI (Python 3.12+)
*   **ORM:** SQLAlchemy 2.0 (typsichere Datenbankabfragen)
*   **Relationale Datenbank:** PostgreSQL (Speicherung von Nutzern, Chat-Verläufen und Profilen)
*   **Vektordatenbank:** ChromaDB (Lokal, für Retrieval-Augmented Generation / RAG)
*   **AI Integration:** Google GenAI SDK (Gemini 2.5 Flash für Chat, Gemini Embeddings für RAG)
*   **Dokumentenverarbeitung:** PyMuPDF (Textextraktion aus PDFs)
*   **Konfigurationsmanagement:** Pydantic Settings (Validierung von `.env` Variablen)

### 🐳 Infrastruktur
*   **Containerisierung:** Docker Compose wird verwendet, um PostgreSQL und ChromaDB bereitzustellen.

---

## 🛠️ Funktionen & Implementierungsdetails

### 1. Chat-Funktionalität & KI-Integration (`routers/chat.py`, `services/gemini.py`)
*   **Wofür:** Ermöglicht die Echtzeit-Kommunikation mit dem AI-Modell.
*   **Wie umgesetzt:**
    *   Der Endpunkt `/api/chat` nimmt Benutzernachrichten entgegen.
    *   Die `build_context` Funktion (`services/context_builder.py`) baut dynamisch einen Prompt zusammen. Dieser besteht aus:
        1.  Dem Core Memory des Nutzers.
        2.  Einer Langzeitzusammenfassung (`RoleSummary`).
        3.  Relevanten Dokumentenausschnitten (RAG Chunks).
        4.  Dem aktuellen Chat-Verlauf (Sliding Window der letzten 5 Nachrichten).
    *   Der Prompt wird zusammen mit einer rollenspezifischen Systemanweisung (aus `prompts/*.md`) an das Gemini-Modell gesendet (`generate_response`).
    *   Die Antwort wird an das Frontend zurückgegeben und asynchron in der PostgreSQL-Datenbank gespeichert.

### 2. Rollenmanagement & Personas (`prompts/*.md`, `routers/chat.py`)
*   **Wofür:** Die KI kann verschiedene Persönlichkeiten (z.B. Fitness-Coach, Security-Experte, Entwickler) annehmen.
*   **Wie umgesetzt:**
    *   System-Prompts sind als Markdown-Dateien im Ordner `backend/prompts/` hinterlegt.
    *   Der Endpunkt `/api/switch-role` ermöglicht das Wechseln der Rolle und optional das Zurücksetzen des Rollen-spezifischen Chat-Verlaufs.
    *   Jede Rolle hat ihren eigenen Chat-Verlauf und eine eigene Langzeitzusammenfassung in der Datenbank (`RoleHistory`, `RoleSummary`).

### 3. Gedächtnis (Memory) & Datenbank (`db.py`, `services/memory.py`)
*   **Wofür:** Die KI soll sich an den Nutzer und vergangene Gespräche erinnern können.
*   **Wie umgesetzt:**
    *   **Core Memory:** Ein Textfeld im `User`-Modell für statische Fakten über den Nutzer (z.B. Name, Präferenzen).
    *   **Kurzzeitgedächtnis (Sliding Window):** Die Tabelle `RoleHistory` speichert die letzten *N* Nachrichten (aktuell 10 Nachrichten = 5 Interaktionen) als JSONB.
    *   **Langzeitgedächtnis:** Die Tabelle `RoleSummary` speichert eine komprimierte Textzusammenfassung älterer Konversationen, um Token zu sparen.

### 4. Retrieval-Augmented Generation (RAG) (`routers/documents.py`, `services/rag.py`)
*   **Wofür:** Einbindung eigener PDF-Dokumente als Kontext für die KI.
*   **Wie umgesetzt:**
    *   PDFs werden hochgeladen und mit PyMuPDF in Text extrahiert.
    *   Der Text wird in überlappende Chunks (Wort-basiert) aufgeteilt (`chunk_text`).
    *   Für jeden Chunk werden Embeddings mit `gemini-embedding-001` generiert.
    *   Die Chunks und Embeddings werden in einer lokalen ChromaDB gespeichert.
    *   Bei einer Chat-Anfrage wird die Benutzernachricht ebenfalls eingebettet und die ähnlichsten Chunks (Top 3) aus ChromaDB abgerufen (`query_chunks`) und dem Prompt hinzugefügt.
    *   Dokumente können "global" (für alle Rollen) oder spezifisch für eine bestimmte Rolle zugänglich gemacht werden (`role_scope`).

### 5. Frontend UI (`components/ChatContainer.tsx`, `components/MessageList.tsx`)
*   **Wofür:** Die grafische Benutzeroberfläche für den Nutzer.
*   **Wie umgesetzt:**
    *   Ein Zustand-Store (`useChatStore`) verwaltet die Nachrichten, den Ladezustand und Fehler.
    *   Optimistisches UI-Update: Die Benutzernachricht wird sofort angezeigt, bevor die API-Antwort eintrifft.
    *   Eine Ladeanimation (pulsierende Punkte) zeigt an, dass die KI "denkt".
    *   Automatisches Scrollen ans Ende der Nachrichtenliste (`ScrollArea`).

---

## 🚦 Projektstatus: Was ist fertig, was fehlt?

### ✅ Was ist schon fertig?

1.  **Backend-Infrastruktur:** FastAPI-Setup, PostgreSQL-Anbindung (SQLAlchemy), Docker Compose für Datenbanken.
2.  **KI-Kernlogik:** Integration von Gemini 2.5 Flash, Prompt-Building (Context Builder), Sliding-Window History.
3.  **RAG-Pipeline:** PDF-Textextraktion, Chunking, Embeddings, Speicherung und semantische Suche in ChromaDB.
4.  **Datenbankmodelle:** `User`, `RoleHistory`, `RoleSummary` sind definiert und funktionsfähig.
5.  **Rollen-System:** Markdown-Prompts für verschiedene Personas existieren, API-Endpunkt zum Wechseln ist vorhanden.
6.  **Frontend-Grundgerüst:** Next.js App Router Setup, Zustand-Store, Basis-Komponenten (Chat-Input, Nachrichtenliste, Ladeanimation).
7.  **API-Client:** Konfigurierte Axios-Instanz für die Kommunikation zwischen Frontend und Backend.

### 🚧 Was ist noch nicht fertig (WIP / Missing Features)?

1.  **Authentifizierung & Autorisierung:**
    *   *Status:* Das Datenbankschema (`clerk_id` im `User`-Modell) bereitet Clerk-Auth vor. Aktuell wird in den Routern jedoch ein Hardcoded `"dev-user"` verwendet (Phase 5 in Kommentaren).
    *   *To Do:* Integration von Clerk im Frontend (Next.js) und JWT-Validierung im Backend (FastAPI Dependencies).

2.  **Langzeitgedächtnis-Zusammenfassung (Summarization-Logik):**
    *   *Status:* Das Datenbankmodell `RoleSummary` existiert, und der Context Builder bindet es ein.
    *   *To Do:* Die Logik, die periodisch (z.B. wenn der Sliding Window History voll ist) alte Nachrichten an die KI sendet, um eine neue Zusammenfassung zu generieren und in `RoleSummary` zu speichern, fehlt noch.

3.  **Frontend: Rollen-Wechsler UI (Role Switcher):**
    *   *Status:* Der Backend-Endpunkt `/api/switch-role` funktioniert.
    *   *To Do:* Im Frontend ist die Rolle beim API-Call aktuell hardcoded auf `"main"`. Es fehlt ein Dropdown oder Menü im UI, um die Rolle zu wechseln.

4.  **Frontend: Dokumenten-Upload UI:**
    *   *Status:* Backend-Router (`documents.py`) für PDF-Upload, Auflistung und Löschung existieren (angenommen, basierend auf Architektur-Doku, Code im Router nicht explizit ausgelesen, aber in Services vorhanden).
    *   *To Do:* Eine UI-Komponente im Frontend (z.B. ein Drawer oder Modal) zum Hochladen von PDFs und Verwalten der Dokumente fehlt.

5.  **Frontend: Error Handling & Edge Cases:**
    *   *Status:* Grundlegendes Error Handling im Chat (`catch` Block) vorhanden.
    *   *To Do:* Bessere visuelle Darstellung von Fehlern (z.B. Toasts, die aktuell auskommentiert sind), Retry-Mechanismen für fehlgeschlagene API-Calls.

6.  **Streaming von KI-Antworten:**
    *   *Status:* Aktuell wird auf die komplette Antwort gewartet (`response.text`).
    *   *To Do:* Umstellung auf Server-Sent Events (SSE) im Backend und Frontend, um die Antwort Zeichen für Zeichen ("Typewriter-Effekt") anzuzeigen, was die wahrgenommene Latenz massiv verbessert.
