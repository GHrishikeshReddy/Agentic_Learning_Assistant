from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel
from pathlib import Path
from fastapi.templating import Jinja2Templates
from starlette.requests import Request
from starlette.middleware.sessions import SessionMiddleware
from authlib.integrations.starlette_client import OAuth, OAuthError

from subtopics_generator import subtopics_generator
from yt_search_agent import get_best_videos
from notes_agent.notes_agent.main import run
from db import (
    get_user_history,
    get_main_topic_document,
    save_main_topic_roadmap,
    get_cached_videos,
    save_cached_videos,
    get_cached_notes,
    save_cached_notes,
)

import os
from dotenv import load_dotenv

# loading env variables
load_dotenv()

CLIENT_ID = os.getenv("client_id")
CLIENT_SECRET = os.getenv("client_secret")

app = FastAPI()

# Allow the frontend to call the API. Tighten allow_origins in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(
    SessionMiddleware,
    secret_key="**d%$&*(***)[]",
)

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"

# Serves style.css / script.js from frontend/static at /static/*
app.mount("/static", StaticFiles(directory=FRONTEND_DIR / "static"), name="static")

templates = Jinja2Templates(directory=FRONTEND_DIR)

# OAuth Configuration
oauth = OAuth()

oauth.register(
    name="google",
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    client_kwargs={
        "scope": "openid email profile",
        "redirect_uri": "https://agenticlearningassistant-production-984a.up.railway.app/auth",
    },
)

 
class Query(BaseModel):
    main_topic: str
    topic: str
    sub_topic: str


def get_user_email(request: Request) -> str:
    """Returns the email of logged-in user, or defaults to guest@local for unauthenticated local testing."""
    user = request.session.get("user")
    if user and isinstance(user, dict) and user.get("email"):
        return user["email"]
    return "guest@local"


# routes
@app.get("/")
def index(request: Request):
    user = request.session.get("user")
    if user:
        return RedirectResponse("welcome")

    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={},
    )


@app.get("/welcome")
def root(request: Request):
    user = request.session.get("user")
    if not user:
        return RedirectResponse("/")
    # Serves the frontend's index page instead of the old JSON welcome message.
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/login")
async def login(request: Request):
    url = request.url_for("auth")
    print("Redirect URI:", url)
    return await oauth.google.authorize_redirect(request, url)


@app.get("/auth")
async def auth(request: Request):
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError as e:
        return templates.TemplateResponse(
            name="error.html", context={"request": request, "error": e.error}
        )
    user = token.get("userinfo")
    if user:
        request.session["user"] = dict(user)
    return RedirectResponse("welcome")


@app.get("/logout")
def logout(request: Request):
    if "user" in request.session:
        request.session.pop("user")
    request.session.clear()
    return RedirectResponse("/")


@app.get("/api")
def api_info():
    return {"message": "Welcome to Agentic Learning Assistant."}


# MongoDB History Endpoints
@app.get("/api/history")
async def get_history(request: Request):
    user_email = get_user_email(request)
    history = await get_user_history(user_email)
    return {"history": history, "user_email": user_email}


@app.get("/api/history/{main_topic}")
async def get_topic_history(main_topic: str, request: Request):
    user_email = get_user_email(request)
    doc = await get_main_topic_document(user_email, main_topic)
    if doc:
        return doc
    return {"error": "Main topic record not found in MongoDB."}


# Main Generation Endpoints with MongoDB Atlas Caching
@app.post("/main")
async def create_subtopics(query: Query, request: Request):
    user_email = get_user_email(request)
    main_topic = query.main_topic.strip()

    # Check MongoDB Atlas first
    existing_doc = await get_main_topic_document(user_email, main_topic)
    if existing_doc and "roadmap" in existing_doc:
        return existing_doc["roadmap"]

    # Generate via Groq LLM if not found
    result = subtopics_generator(main_topic)

    # Save to MongoDB Atlas
    await save_main_topic_roadmap(user_email, main_topic, result)
    return result


@app.post("/videos")
async def get_video(query: Query, request: Request):
    user_email = get_user_email(request)
    main_topic = query.main_topic.strip()
    key = f"{main_topic}_{query.topic}_{query.sub_topic}"

    # Check MongoDB Atlas cache first
    cached = await get_cached_videos(user_email, main_topic, key)
    if cached is not None:
        return cached

    # Search & Rank via yt-dlp + Groq LLM
    videos_res = get_best_videos(main_topic, query.topic, query.sub_topic)
    video_list = videos_res.videos if hasattr(videos_res, "videos") else videos_res

    # Save to MongoDB Atlas
    await save_cached_videos(user_email, main_topic, key, video_list)
    return video_list


@app.post("/notes")
async def get_notes(query: Query, request: Request):
    user_email = get_user_email(request)
    main_topic = query.main_topic.strip()
    key = f"{main_topic}_{query.topic}_{query.sub_topic}"

    # Check MongoDB Atlas cache first
    cached = await get_cached_notes(user_email, main_topic, key)
    if cached is not None:
        return cached

    # Generate via LangGraph Notes Agent
    task = f"{main_topic}  {query.topic}  {query.sub_topic}"
    notes_content = run(task)

    # Save to MongoDB Atlas
    await save_cached_notes(user_email, main_topic, key, notes_content)
    return notes_content