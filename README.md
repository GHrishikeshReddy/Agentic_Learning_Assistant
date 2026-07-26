# Agentic Learning Assistant (The Study Atlas)

An AI-powered learning assistant and interactive field guide that automatically creates structured learning paths, recommends high-yield educational YouTube tutorials, generates grounded RAG study notes, and syncs user learning history to **MongoDB Atlas**.

---

## 🌟 Key Features

### 1. Intelligent Topic Breakdown
Given any learning topic, the assistant uses an LLM to generate an ordered, logical roadmap instead of an arbitrary list:
```
Machine Learning
├── Mathematics
│   ├── Linear Algebra
│   └── Calculus
├── Supervised Learning
│   ├── Regression
│   └── Classification
└── Neural Networks
    └── Backpropagation
```

### 2. AI-Curated YouTube Tutorial Search
- **Query Optimization**: Formulates targeted YouTube search queries for specific subtopics.
- **Metadata Extraction**: Fetches titles, channels, view counts, likes, upload dates, and durations using `yt-dlp`.
- **LLM Ranking & Evaluation**: Evaluates candidate videos based on educational depth, clarity, and creator reputation rather than pure view count, returning top recommendations with reasons.

### 3. Grounded Notes Generation (LangGraph RAG)
A dedicated agentic RAG pipeline built with **LangGraph**:
- Performs targeted web searches (DuckDuckGo).
- Scrapes text content from web pages.
- Builds an in-memory **FAISS** vector index using `SentenceTransformers`.
- Retrieves context passages and synthesizes structured Markdown notes.
- **Grounding Check**: Verifies line-by-line similarity between generated notes and retrieved evidence, automatically dropping ungrounded or hallucinated statements.

### 4. MongoDB Atlas Cloud Integration & Caching
- **User Learning History**: Persists generated roadmaps, video lists, and notes in MongoDB Atlas under each user's profile (`user_email`).
- **Instant Caching**: Re-accessing previously generated topics or subtopics fetches data instantly from MongoDB without repeating LLM calls or web scraping.
- **OAuth Session Sync**: Connects with Google OAuth user sessions, defaulting to `guest@local` during local testing.

### 5. Modern Two-Column UI (The Study Atlas)
- **Left Sidebar**: Displays the user's past topic history, email badge, and a pinned **Logout button** at the bottom-left.
- **Interactive Roadmap Navigation**: Clicking any historical main topic in the sidebar instantly loads its full subtopics dictionary grid.
- **Redesigned Landing Page**: Sleek landing page featuring Google Sign-In authentication.

---

## 🚀 Architecture & Workflow

```
                          User Interface (HTML/CSS/JS)
                                       │
                                       ▼
                             FastAPI Backend Server
                                       │
             ┌─────────────────────────┼─────────────────────────┐
             ▼                         ▼                         ▼
    Subtopic Generator           Video Search Agent          Notes Agent
  (Groq LLM Structured)          (yt-dlp + Groq LLM)       (LangGraph RAG)
             │                         │                         │
             └─────────────────────────┼─────────────────────────┘
                                       │
                                       ▼
                             MongoDB Atlas Storage
               (Roadmaps, Video Links, Notes, & User History)
```

---

## 📁 Project Structure

```text
Agentic-Learning-Assistant/
│
├── db.py                       # MongoDB Atlas connection & helper functions
├── main.py                     # FastAPI backend & Google OAuth routes
├── subtopics_generator.py      # Subtopic roadmap generator
├── yt_search_agent.py          # YouTube query generation, search, & LLM ranking
├── requirements.txt            # Python dependencies (including motor & pymongo)
├── .env.example                # Environment variables template
├── README.md                   # Project documentation
│
├── notes_agent/                # LangGraph RAG Agent
│   └── notes_agent/
│       ├── main.py             # Notes Agent execution entrypoint
│       ├── config.py           # Configuration & threshold settings
│       ├── agent/              # State graph nodes, prompts, & workflow graph
│       └── tools/              # Web search, scraper, & FAISS vectorstore
│
└── frontend/                   # Web Interface
    ├── index.html              # Main atlas app dashboard & sidebar
    ├── home.html               # Landing & login page
    ├── error.html              # OAuth error display page
    └── static/
        ├── style.css           # Styling system & dark sidebar layout
        └── script.js            # Frontend logic, history fetching, & API handler
```

---

## 🛠️ Tech Stack

- **Backend**: Python 3.11+, FastAPI, Uvicorn, Starlette, Pydantic, Authlib
- **Database**: MongoDB Atlas (`motor` async driver, `pymongo`)
- **AI & Orchestration**: LangChain, LangGraph, Groq (`llama-3.3-70b-versatile`, `llama-3.1-8b-instant`)
- **RAG & Search**: DuckDuckGo Search (`ddgs`), BeautifulSoup4, FAISS, Sentence-Transformers (`all-MiniLM-L6-v2`)
- **Video Extraction**: `yt-dlp`
- **Frontend**: HTML5, Vanilla CSS3 (Custom Design System), JavaScript (ES6+)

---

## 📡 API Endpoints

### 1. Generate Learning Roadmap
```http
POST /main
```
**Request Body:**
```json
{
  "main_topic": "Machine Learning",
  "topic": "",
  "sub_topic": ""
}
```
**Response:**
```json
{
  "Mathematics": ["Linear Algebra", "Calculus"],
  "Supervised Learning": ["Regression", "Classification"]
}
```

### 2. Get Ranked YouTube Videos
```http
POST /videos
```
**Request Body:**
```json
{
  "main_topic": "Machine Learning",
  "topic": "Neural Networks",
  "sub_topic": "Backpropagation"
}
```
**Response:**
```json
[
  {
    "rank": 1,
    "title": "Neural Networks & Backpropagation Explained",
    "url": "https://www.youtube.com/watch?v=...",
    "reason": "Clear visual explanations with step-by-step mathematical breakdown."
  }
]
```

### 3. Generate Grounded Notes
```http
POST /notes
```
**Request Body:**
```json
{
  "main_topic": "Machine Learning",
  "topic": "Neural Networks",
  "sub_topic": "Backpropagation"
}
```
**Response:** Markdown notes text string backed by web evidence.

### 4. Fetch User Learning History
```http
GET /api/history
```
**Response:**
```json
{
  "history": [
    { "main_topic": "Machine Learning", "created_at": "2026-07-26T15:00:00Z" }
  ],
  "user_email": "user@gmail.com"
}
```

### 5. Fetch Topic from History
```http
GET /api/history/{main_topic}
```
**Response:** Full stored document including roadmap and cached results.

---

## ⚙️ Installation & Setup

### 1. Clone the Repository
```bash
git clone https://github.com/<your-username>/Agentic-Learning-Assistant.git
cd Agentic-Learning-Assistant
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables
Create a `.env` file in the root directory:
```env
GROQ_API_KEY="your_groq_api_key"
GROQ_API3_KEY="your_groq_api_key"

client_id="your_google_oauth_client_id"
client_secret="your_google_oauth_client_secret"

MONGO_URI="mongodb+srv://<username>:<password>@cluster0.xxxx.mongodb.net/?retryWrites=true&w=majority"
MONGO_DB_NAME="learning_assistant_db"
```

### 4. Start the Application
```bash
uvicorn main:app --reload
```

Open your browser and navigate to:
```text
http://127.0.0.1:8000
```
