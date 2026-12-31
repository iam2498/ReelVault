<div align="center">

# 🎬 ReelVault

### AI-Powered Instagram Reel Archiver & Multimodal Knowledge Base

**Save it. Understand it. Search it anytime.**

ReelVault transforms ephemeral short-form video into a structured, searchable personal knowledge base. By combining speech-to-text transcription, computer vision scene understanding, vector embeddings, and LLM summarization, ReelVault makes Instagram reels searchable by concept, dialogue, and visual content.

---

[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.3-61DAFB.svg?logo=react&logoColor=black)](https://react.dev)
[![Vite](https://img.shields.io/badge/Vite-5.4-646CFF.svg?logo=vite&logoColor=white)](https://vitejs.dev)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3.4-38B2AC.svg?logo=tailwind-css&logoColor=white)](https://tailwindcss.com)
[![SigLIP 2](https://img.shields.io/badge/SigLIP_2-Local_Visual_Search-FF9900.svg?logo=huggingface&logoColor=white)](https://huggingface.co/google/siglip2-base-patch16-224)
[![Gemini 3.5](https://img.shields.io/badge/Google_Gemini-3.5_Flash--Lite-4285F4.svg?logo=google&logoColor=white)](https://aistudio.google.com)
[![Whisper](https://img.shields.io/badge/OpenAI-Whisper-412991.svg?logo=openai&logoColor=white)](https://github.com/openai/whisper)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector_Store-FF6600.svg)](https://www.trychroma.com)
[![MongoDB](https://img.shields.io/badge/MongoDB-Document_Store-47A248.svg?logo=mongodb&logoColor=white)](https://www.mongodb.com)

</div>

---

## 📸 Showcase & Screenshots

### 1. Main Dashboard & Library Grid
Clean, minimalist interface with immediate reel preview, collection filters, search bar, and background processing indicator.

![ReelVault Dashboard](docs/screenshots/dashboard_v2.png)

---

### 2. Comprehensive Reel Detail Modal
Inspect any archived reel with an embedded video player, metadata tags, and three detailed analytical tabs.

![Reel Detail Modal](docs/screenshots/reel_detail_modal_v2.png)

---

### 3. Custom Collection Picker & Organization
Organize reels into preset or custom collections (`Coding`, `Fitness`, `Recipes`, `Startup`, or your own) directly from any card or modal using a floating portal-based picker.

![Collection Picker](docs/screenshots/collection_picker_v2.png)

---

### 4. Real-Time Semantic Search & Filtering
Search your library naturally by meaning, spoken topics, or visual descriptions rather than exact keywords.

![Search and Filter](docs/screenshots/search_filter_v2.png)

---

## ✨ Key Features

* ⚡ **Instant Download & Quick UI Refresh**  
  Reel metadata, direct video, and thumbnails download in **1–2 seconds** using `yt-dlp`. The card immediately appears on the grid while the heavier AI pipeline runs asynchronously in the background.

* 🎙️ **Speech Transcription (OpenAI Whisper)**  
  Audio is extracted from the video via FFmpeg and automatically transcribed with timestamp awareness and silence handling.

* 👁️ **Local Visual Frame Search (SigLIP 2)**  
  Keyframes are extracted via FFmpeg (`0.5 fps`) and embedded locally with `google/siglip2-base-patch16-224` into ChromaDB (`reel_visual_siglip2`)—enabling direct visual search (e.g., `"car"`, `"person"`) without any paid vision API.

* 🧠 **Multimodal Hybrid Search (RRF)**  
  Transcript embeddings (`all-MiniLM-L6-v2`) + keyword matching are merged with SigLIP 2 visual frame search via Reciprocal Rank Fusion (RRF), with a configurable `MIN_VISUAL_SCORE` threshold applied before fusion.

* 📝 **AI Transcript Summarization**  
  Generates concise 2-sentence summaries for reels with speech using Google Gemini LLM (silent reels are labeled `"No speech detected in this reel."` and still visually indexed).

* 🗂️ **Collections & Persistence**  
  Filter reels by preset categories (*Coding, Fitness, Recipes, Startup*) or create custom collections, and move any reel between collections via `CollectionPicker` (persisted in MongoDB & `localStorage`).

* 🧹 **Zero-Bloat Automatic Storage Cleanup**  
  Lightweight local thumbnails (`*_thumb.jpg`) are saved permanently so expired CDN links never break the UI, while temporary extracted frames and `.wav` audio files are automatically deleted once ChromaDB & MongoDB indexing completes.

* 🗑️ **Safe Cascading Deletion**  
  Deleting a reel completely removes its MongoDB record, ChromaDB vector embeddings, downloaded MP4, audio files, and extracted frame images—leaving other reels unaffected.

---

## 🏗️ Architecture & Pipeline

```
                       User pastes Instagram Reel URL
                                    │
                                    ▼
                         FastAPI: /reels/process
                                    │
          ┌─────────────────────────┴─────────────────────────┐
          │ Synchronous (1-2s)                                │
          ▼                                                   ▼
     yt-dlp Download                               Save to MongoDB
  (MP4 Video & Thumbnail)                        (Status: "processing")
          │                                                   │
          ▼                                                   ▼
  Return HTTP 200                                Immediate UI Render
  (Video & Thumbnail)                         (⚡ "Processing AI..." badge)
          │
          ▼  FastAPI BackgroundTasks
  ┌───────────────────────────────────────────────────────────┐
  │ 1. extract_audio (FFmpeg audio extraction)                │
  │ 2. transcribe_audio (OpenAI Whisper Speech-to-Text)       │
  │ 3. extract_frames (FFmpeg frame extraction @ 0.5 fps)    │
  │ 4. store_visual_embeddings (Local SigLIP 2 -> ChromaDB)   │
  │ 5. index_transcript (MiniLM -> ChromaDB)                  │
  │ 6. summarize_reel (Gemini LLM for speech transcripts)     │
  │ 7. finalize_processing (MongoDB Status: "completed")       │
  └─────────────────────────────┬─────────────────────────────┘
                                │
                                ▼
                       Frontend Polling (3s)
                                │
                                ▼
                   Card Updates with AI Summary!
```

---

## 🛠️ Tech Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite, Tailwind CSS, Lucide Icons, Fetch API |
| **Backend API** | FastAPI, Uvicorn, LangGraph, PyMongo |
| **AI Models** | SigLIP 2 (`google/siglip2-base-patch16-224`), OpenAI Whisper, `all-MiniLM-L6-v2`, Google Gemini 3.5 Flash-Lite (summaries) |
| **Databases** | MongoDB (Document Storage), ChromaDB (Vector Store) |
| **Media Processing** | FFmpeg, yt-dlp |

---

## 📂 Project Structure

```text
ReelVault/
├── backend/
│   ├── app/
│   │   ├── database/
│   │   │   └── db.py                  # MongoDB connection (PyMongo)
│   │   ├── graph/
│   │   │   ├── nodes.py               # LangGraph pipeline processing nodes
│   │   │   ├── state.py               # ReelGraph state schema
│   │   │   └── workflow.py            # LangGraph workflow definition
│   │   ├── rag/
│   │   │   ├── rag.py                 # Speech transcript embeddings & ChromaDB
│   │   │   └── visual_rag.py          # SigLIP 2 visual embeddings & ChromaDB
│   │   ├── routes/
│   │   │   └── process.py             # Reel processing, search, library & delete routes
│   │   ├── services/
│   │   │   ├── download_reel.py       # yt-dlp Instagram reel downloader
│   │   │   ├── extract_audio.py       # FFmpeg audio extractor
│   │   │   ├── extract_frames.py      # FFmpeg frame extractor
│   │   │   ├── transcribe.py          # OpenAI Whisper transcription
│   │   │   ├── visual_embeddings.py   # Local SigLIP 2 image/text embeddings
│   │   │   ├── summarize.py           # Gemini LLM transcript summarizer
│   │   │   ├── search.py              # Hybrid RRF search (text + SigLIP 2)
│   │   │   └── reel_store.py          # Reel database persistence & delete
│   │   └── main.py                    # FastAPI entrypoint & static mount
│   ├── scripts/
│   │   └── reindex_siglip2.py         # Re-index existing reels into SigLIP 2
│   ├── .env.example                   # Backend environment template
│   ├── .gitignore                     # Backend gitignore rules
│   └── requirements.txt               # Backend Python dependencies
│
├── frontend/
│   ├── public/                        # Static assets
│   ├── src/
│   │   ├── components/
│   │   │   ├── AddReelForm.jsx        # Non-blocking reel link input & background indicator
│   │   │   ├── CollectionPicker.jsx   # Portal-based custom collection dropdown
│   │   │   ├── CollectionsBar.jsx     # Category pills & collection modal
│   │   │   ├── DeleteConfirmModal.jsx # Delete confirmation dialog
│   │   │   ├── EmptyState.jsx         # Empty library illustration
│   │   │   ├── Header.jsx             # Top bar navigation & search
│   │   │   ├── NewCollectionPopup.jsx # Custom collection creator
│   │   │   ├── ReelCard.jsx           # Grid reel card with status badges
│   │   │   ├── ReelDetailModal.jsx    # Video player & tabbed inspector
│   │   │   ├── ReelGrid.jsx           # Responsive reel cards grid
│   │   │   ├── SaveToast.jsx          # Notification toast component
│   │   │   └── SearchBar.jsx          # Debounced semantic search input
│   │   ├── api.js                     # Backend API client
│   │   ├── utils.js                   # Date formatters & helpers
│   │   ├── App.jsx                    # Root application component
│   │   ├── main.jsx                   # React DOM entrypoint
│   │   └── index.css                  # Tailwind directives & styles
│   ├── .env.example                   # Frontend environment template
│   ├── tailwind.config.js             # Tailwind configuration
│   ├── vite.config.js                 # Vite build & proxy config
│   └── package.json                   # Frontend dependencies & scripts
│
├── docs/
│   └── screenshots/                   # Application showcase screenshots
│       ├── dashboard_v2.png
│       ├── collection_picker_v2.png
│       ├── reel_detail_modal_v2.png
│       └── search_filter_v2.png
│
├── .gitignore                         # Project-wide gitignore
└── README.md                          # Project documentation
```

---

## 🚀 Getting Started

### Prerequisites

* **Python 3.10+**
* **Node.js 18+** & npm
* **MongoDB** (running locally on `mongodb://localhost:27017`)
* **FFmpeg** installed and accessible in your system `PATH`
* **Google Gemini API Key** ([Get a key here](https://aistudio.google.com/))

---

### 1. Clone the Repository

```bash
git clone https://github.com/iam2498/ReelVault.git
cd ReelVault
```

---

### 2. Backend Setup

1. **Navigate to the backend directory**:
   ```bash
   cd backend
   ```

2. **Create and activate a virtual environment**:
   * **Windows**:
     ```bash
     python -m venv venv
     venv\Scripts\activate
     ```
   * **macOS / Linux**:
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**:
   Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
   Fill in your configuration:
   ```env
   # MongoDB Connection
   MONGO_URI=mongodb://localhost:27017
   MONGO_DB_NAME=reelvault

   # Runtime Data Directories
   DOWNLOADS_DIR=downloads
   AUDIO_DIR=audio
   FRAMES_DIR=downloads
   CHROMA_DB_PATH=chroma_db

   # Gemini API Key (used for transcript summarization)
   GEMINI_API_KEY=your_gemini_api_key_here

   # Gemini Summary Model
   GEMINI_SUMMARY_MODEL=gemini-3.5-flash-lite

   # Minimum SigLIP 2 cosine similarity for visual search
   MIN_VISUAL_SCORE=0.08
   ```

5. **Start the backend server**:
   ```bash
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```

   The backend will be available at: `http://127.0.0.1:8000`  
   Interactive Swagger API documentation: `http://127.0.0.1:8000/docs`

---

### 3. Frontend Setup

1. **Navigate to the frontend directory**:
   ```bash
   cd ../frontend
   ```

2. **Install dependencies**:
   ```bash
   npm install
   ```

3. **Configure environment variables**:
   Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
   Ensure the backend API URL is set:
   ```env
   VITE_API_URL=http://localhost:8000
   ```

4. **Start the Vite development server**:
   ```bash
   npm run dev
   ```

   Open `http://localhost:5173` in your browser.

---

## 📡 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/reels/process` | Download reel, create record, and trigger background AI pipeline |
| `GET` | `/reels/library` | Retrieve all saved reels sorted by creation date |
| `POST` | `/reels/search` | Hybrid RRF search across speech transcripts & SigLIP 2 visuals |
| `POST` | `/reels/visual-search` | Direct SigLIP 2 visual frame search grouped by reel |
| `PATCH` | `/reels/{reel_id}/collection` | Assign or move a specific reel to a collection |
| `DELETE` | `/reels/{video_id}` | Cascading deletion of reel data, vectors, and local media files |
| `GET` | `/downloads/{filepath}` | Static file serving for video MP4s and local thumbnails |

---

## 🛡️ Security & Privacy

* Sensitive files such as `.env`, downloaded MP4 videos, audio tracks, and ChromaDB vector files are **excluded from version control** via comprehensive `.gitignore` rules.
* Use `.env.example` templates to configure credentials in production or local environments.

---

## 📄 License

This project is open-source and available under the [MIT License](LICENSE).
