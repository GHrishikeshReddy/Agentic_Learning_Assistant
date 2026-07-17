from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pathlib import Path

from subtopics_generator import subtopics_generator
from yt_search_agent import get_best_videos
from notes_agent.notes_agent.main import run

app = FastAPI()

# Allow the frontend to call the API. Tighten allow_origins in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"

# Serves style.css / script.js from frontend/static at /static/*
app.mount("/static", StaticFiles(directory=FRONTEND_DIR / "static"), name="static")


class Query(BaseModel):
    main_topic: str
    topic: str
    sub_topic: str


@app.get("/")
def root():
    # Serves the frontend's index page instead of the old JSON welcome message.
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api")
def api_info():
    return {"message": "Welcome to Agentic Learning Assistant."}


@app.post("/main")
def create_subtopics(query: Query):
    main_topic = query.main_topic
    result = subtopics_generator(main_topic)
    return result


@app.post("/videos")
def get_video(query: Query):
    videos = get_best_videos(query.main_topic, query.topic, query.sub_topic)
    return videos.videos


@app.post("/notes")
def get_notes(query: Query):
    task = query.main_topic + "  " + query.topic + "  " + query.sub_topic
    notes_path = run(task)
    return notes_path