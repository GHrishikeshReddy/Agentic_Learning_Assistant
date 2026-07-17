# Agentic Learning Assistant

An AI-powered learning assistant that automatically creates a structured learning path for any topic.

Instead of simply searching the web, the assistant behaves like a teacher:

1. Breaks a topic into an ordered learning roadmap.
2. Recommends the best educational YouTube videos for every subtopic.
3. Generates grounded notes using a RAG-powered Notes Agent.
4. Provides everything through a simple web interface built with HTML, CSS, JavaScript and FastAPI.

---

# Demo Workflow

```
User enters:
    Machine Learning

            │
            ▼

Generate Ordered Subtopics
            │
            ▼

Select a Topic
            │
            ▼

Choose a Mini Topic
      ┌───────────────┐
      │               │
      ▼               ▼

Best Videos      Generate Notes
      │               │
      ▼               ▼

LLM Ranked      Grounded RAG Notes
Recommendations
```

---

# Features

## 1. Intelligent Topic Breakdown

Given a learning topic, the assistant uses an LLM to generate an ordered roadmap instead of an alphabetical list.

Example:

```
Machine Learning

├── Mathematics
│     ├── Linear Algebra
│     ├── Calculus
│     └── Probability
│
├── Supervised Learning
│
├── Unsupervised Learning
│
├── Neural Networks
│
└── Deep Learning
```

Each topic also contains its important mini-topics.

This helps learners follow a logical progression.

---

## 2. Best YouTube Video Recommendations

Instead of directly searching YouTube, the assistant performs multiple reasoning steps.

### Step 1

Generate an optimized YouTube search query using an LLM.

Inputs:

- Main Topic
- Topic
- Subtopic

↓

Example output:

```
Best Neural Networks tutorial for beginners
with practical implementation
```

### Step 2

Search YouTube using **yt-dlp**

Metadata collected:

- Title
- Channel
- Description
- Views
- Likes
- Upload date
- Duration
- URL

### Step 3

An LLM ranks the search results by considering:

- Educational quality
- Relevance
- Trusted creators
- Completeness
- Views
- Likes
- Description quality
- Upload date

instead of simply sorting by popularity.

The API finally returns the **Top 3 videos** with explanations.

---

## 3. Grounded Notes Generation (RAG)

The project integrates a dedicated Notes Agent that generates grounded notes instead of hallucinating.

The Notes Agent:

- Searches the web
- Scrapes relevant webpages
- Builds a temporary vector database
- Retrieves only relevant chunks
- Generates notes strictly from retrieved evidence
- Removes unsupported statements using an embedding-based grounding check
- Produces Markdown notes with source URLs

Unlike many RAG systems, the Notes Agent validates every generated line before saving the final notes. :contentReference[oaicite:1]{index=1}

---

# Architecture

```
                        User

                          │

                          ▼

                  FastAPI Backend

      ┌──────────────┼───────────────┐

      ▼              ▼               ▼

Subtopic Agent   Video Agent     Notes Agent

      │              │               │

      ▼              ▼               ▼

Groq LLM       yt-dlp Search    LangGraph RAG

      │              │               │

      ▼              ▼               ▼

Structured     Ranked Videos    Markdown Notes
Output
```

---

# Project Structure

```
Agentic-Learning-Assistant/

│
├── frontend/
│   ├── index.html
│   └── static/
│       ├── style.css
│       └── script.js
│
├── notes_agent/
│
├── subtopics_generator.py
│
├── yt_search_agent.py
│
├── main.py
│
├── requirements.txt
│
└── README.md
```

---

# Tech Stack

### Backend

- FastAPI
- Python
- Pydantic

### AI

- LangChain
- Groq LLM
- Structured Outputs

### Video Search

- yt-dlp

### Notes Generation

- LangGraph
- FAISS
- Sentence Transformers
- DuckDuckGo Search
- BeautifulSoup

### Frontend

- HTML
- CSS
- JavaScript

---

# API Endpoints

## Generate Learning Roadmap

```
POST /main
```

Request

```json
{
    "main_topic":"Machine Learning"
}
```

Response

```json
{
    "Mathematics":[
        "Linear Algebra",
        "Calculus"
    ],

    "Supervised Learning":[
        "Regression",
        "Classification"
    ]
}
```

---

## Get Best Videos

```
POST /videos
```

Request

```json
{
    "main_topic":"Machine Learning",
    "topic":"Neural Networks",
    "sub_topic":"Backpropagation"
}
```

Returns

```json
[
   {
      "rank":1,
      "title":"...",
      "url":"...",
      "reason":"..."
   }
]
```

---

## Generate Notes

```
POST /notes
```

Request

```json
{
    "main_topic":"Machine Learning",
    "topic":"Neural Networks",
    "sub_topic":"Backpropagation"
}
```

Returns

```
Path of generated Markdown notes
```

---

# Running the Project

## Clone

```bash
git clone https://github.com/<your-username>/Agentic-Learning-Assistant.git

cd Agentic-Learning-Assistant
```

---

## Install Dependencies

```bash
pip install -r requirements.txt
```

---

## Create Environment Variables

Create a `.env` file.

```
GROQ_API_KEY=your_api_key
```

---

## Start the Server

```bash
uvicorn main:app --reload
```

Open

```
http://127.0.0.1:8000
```

---

# Notes Agent Pipeline

The integrated Notes Agent follows the workflow below:

```
plan_queries

      │

      ▼

web_search

      │

      ▼

scrape

      │

      ▼

build_vector_index

      │

      ▼

retrieve

      │

      ▼

generate_notes

      │

      ▼

grounding_check

      │

      ▼

save_markdown
```

The vector database is rebuilt for every request, ensuring fresh retrieval without relying on stale knowledge. :contentReference[oaicite:2]{index=2}

---

# Future Improvements

- User authentication
- Learning progress tracking
- Personalized study plans
- Quiz generation
- Flashcards
- PDF export
- Video transcript summarization
- Multi-language support
- Cloud deployment
- Persistent vector database

---

# Why This Project?

Most educational assistants either:

- search YouTube,
- generate notes,
- or produce learning roadmaps.

This project combines all three into a single AI-powered workflow.

Instead of giving isolated answers, it guides learners through an organized learning journey by:

- generating a structured roadmap,
- recommending high-quality learning resources,
- producing grounded notes backed by retrieved evidence.

---

