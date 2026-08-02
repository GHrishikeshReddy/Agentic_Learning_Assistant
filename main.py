from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel
from pathlib import Path
from fastapi.templating import Jinja2Templates
from starlette.requests import Request
from starlette.middleware.sessions import SessionMiddleware

import jwt
import bcrypt
import os
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

from subtopics_generator import subtopics_generator
from yt_search_agent import get_best_videos
from notes_agent.notes_agent.main import run
from db import (
    create_user,
    get_user,
    get_user_history,
    get_main_topic_document,
    save_main_topic_roadmap,
    get_cached_videos,
    save_cached_videos,
    get_cached_notes,
    save_cached_notes,
)

# loading env variables
load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET", "super-secret-jwt-key")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

app = FastAPI()

# Allow the frontend to call the API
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

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# Models
class Query(BaseModel):
    main_topic: str
    topic: str
    sub_topic: str

class AuthUser(BaseModel):
    user_id: str
    password: str

# Helpers for JWT and Password
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def get_password_hash(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return encoded_jwt

# Dependency
async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception
    
    user = await get_user(user_id)
    if user is None:
        raise credentials_exception
    return user_id

# Routes
@app.get("/")
def index(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={},
    )

@app.get("/welcome")
def root(request: Request):
    # This is protected via frontend redirecting if no token is found in localStorage
    return FileResponse(FRONTEND_DIR / "index.html")

# Auth API Endpoints
@app.post("/api/auth/signup", status_code=status.HTTP_201_CREATED)
async def signup(user_data: AuthUser):
    hashed_password = get_password_hash(user_data.password)
    success = await create_user(user_data.user_id, hashed_password)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User ID already exists"
        )
    
    # Generate token immediately after signup to auto-login
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user_data.user_id}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer", "user_id": user_data.user_id}


@app.post("/api/auth/login")
async def login(user_data: AuthUser):
    user = await get_user(user_data.user_id)
    if not user or not verify_password(user_data.password, user["password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect User ID or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.get("user_id")}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer", "user_id": user.get("user_id")}

@app.get("/api")
def api_info():
    return {"message": "Welcome to Agentic Learning Assistant."}


# MongoDB History Endpoints
@app.get("/api/history")
async def get_history(user_id: str = Depends(get_current_user)):
    history = await get_user_history(user_id)
    return {"history": history, "user_id": user_id}

@app.get("/api/history/{main_topic}")
async def get_topic_history(main_topic: str, user_id: str = Depends(get_current_user)):
    doc = await get_main_topic_document(user_id, main_topic)
    if doc:
        return doc
    raise HTTPException(status_code=404, detail="Main topic record not found in MongoDB.")

# Main Generation Endpoints with MongoDB Atlas Caching
@app.post("/main")
async def create_subtopics(query: Query, user_id: str = Depends(get_current_user)):
    main_topic = query.main_topic.strip()

    # Check MongoDB Atlas first
    existing_doc = await get_main_topic_document(user_id, main_topic)
    if existing_doc and "roadmap" in existing_doc:
        return existing_doc["roadmap"]

    # Generate via Groq LLM if not found
    result = subtopics_generator(main_topic)

    # Save to MongoDB Atlas
    await save_main_topic_roadmap(user_id, main_topic, result)
    return result

@app.post("/videos")
async def get_video(query: Query, user_id: str = Depends(get_current_user)):
    main_topic = query.main_topic.strip()
    key = f"{main_topic}_{query.topic}_{query.sub_topic}"

    # Check MongoDB Atlas cache first
    cached = await get_cached_videos(user_id, main_topic, key)
    if cached is not None:
        return cached

    # Search & Rank via yt-dlp + Groq LLM
    videos_res = get_best_videos(main_topic, query.topic, query.sub_topic)
    video_list = videos_res.videos if hasattr(videos_res, "videos") else videos_res

    # Save to MongoDB Atlas
    await save_cached_videos(user_id, main_topic, key, video_list)
    return video_list

@app.post("/notes")
async def get_notes(query: Query, user_id: str = Depends(get_current_user)):
    main_topic = query.main_topic.strip()
    key = f"{main_topic}_{query.topic}_{query.sub_topic}"

    # Check MongoDB Atlas cache first
    cached = await get_cached_notes(user_id, main_topic, key)
    if cached is not None:
        return cached

    # Generate via LangGraph Notes Agent
    task = f"{main_topic}  {query.topic}  {query.sub_topic}"
    notes_content = run(task)

    # Save to MongoDB Atlas
    await save_cached_notes(user_id, main_topic, key, notes_content)
    return notes_content