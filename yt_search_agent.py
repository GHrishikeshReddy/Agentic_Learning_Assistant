import os
import json
from typing import List

from dotenv import load_dotenv
from yt_dlp import YoutubeDL

from pydantic import BaseModel, Field
from langchain_groq import ChatGroq


# -----------------------------
# Load API Key
# -----------------------------
load_dotenv()
import os
api_key = os.getenv("GROQ_API3_KEY")

# -----------------------------
# LLM Output Schema
# -----------------------------
class VideoRecommendation(BaseModel):
    rank: int = Field(description="Rank of the recommended video")
    title: str
    url: str
    reason: str


class BestVideos(BaseModel):
    videos: List[VideoRecommendation]


# -----------------------------
# Search YouTube
# -----------------------------
def search_youtube(query: str, num_results: int = 5):

    ydl_opts = {
        "quiet": True,
        "skip_download": True,
        "ignoreerrors": True,
    }

    with YoutubeDL(ydl_opts) as ydl:
        try:
            results = ydl.extract_info(
                f"ytsearch{num_results}:{query}",
                download=False,
            )
        except Exception as e:
            print(e)
            return []
    videos = []

    for video in results["entries"]:

        if video is None:
            continue

        videos.append(
            {
                "title": video.get("title"),
                "channel": video.get("channel"),
                "description": video.get("description"),
                "views": video.get("view_count"),
                "likes": video.get("like_count"),
                "duration_seconds": video.get("duration"),
                "upload_date": video.get("upload_date"),
                "tags": video.get("tags"),
                "url": video.get("webpage_url"),
            }
        )

    return videos


# -----------------------------
# Rank Videos Using LLM
# -----------------------------
def recommend_best_videos(query: str, videos):

    llm = ChatGroq(
        model="llama-3.1-8b-instant",
        #temperature=0,
        api_key=api_key
    )

    structured_llm = llm.with_structured_output(BestVideos)

    prompt = f"""
You are an expert technical educator.

A user searched YouTube for:

"{query}"

Below are the search results.

Choose ONLY the BEST THREE videos.

Consider:

- Relevance to the query
- Educational quality
- Completeness
- Trusted creator/channel
- Views
- Likes (if available)
- Upload date
- Duration
- Description quality

Do NOT simply sort by views.

Return exactly THREE videos.

Search Results:

{json.dumps(videos, indent=2)}
"""

    response = structured_llm.invoke(prompt)

    return response



def yt_search_query_generator(main_topic:str, topic:str, sub_topic:str):
    llm = ChatGroq(model="openai/gpt-oss-20b")
    prompt = f"""
            You are a responsible YOUTUBE VIDEOS SEARCH EXPERT.
            Your Task:
            User wants to get the best youtube videos for a particular topic.
            He gives you the main topic, topic and sub topic.
            You should generate a quality prompt (which user will use it in youtube search engine).
            You should generate prompt in such a way that it targets for best quality(and informative) vidoes for the subtopic.
            DO Not Give any extra sentences. Output should be only the PROMPT.
            DO NOT GIVE ANY ADDITIONAL SENTENCE. OUTPUT SHOULD ONLY BE THE PROMPT WHICH USER WILL USE IN YOUTUBE SEARCH DIRECTLY

            main topic : {main_topic}
            topic: {topic}
            sub topic: {sub_topic}
            """
    result = llm.invoke(prompt)
    return result.content

# main_topic = "Ancient Indian History"
# topic = "Gupta Empire"
# sub_topic = "Gupta Administration"
# print(yt_search_query_generator(main_topic, topic, sub_topic))

# # -----------------------------
# # Main
# # -----------------------------
# if __name__ == "__main__":

#     query = input("Search Topic: ")

#     videos = search_youtube(query)

#     recommendations = recommend_best_videos(query, videos)

#     print("\n\n===== BEST VIDEOS =====\n")

#     for video in recommendations.videos:

#         print(f"Rank   : {video.rank}")
#         print(f"Title  : {video.title}")
#         print(f"URL    : {video.url}")
#         print(f"Reason : {video.reason}")
#         print("-" * 80)

def get_best_videos(main_topic:str, topic:str, sub_topic:str):
    query = yt_search_query_generator(main_topic, topic, sub_topic)
    print(query)
    videos = search_youtube(query)
    recommendations = recommend_best_videos(query, videos)
    return recommendations

# task = input("Enter topic: ")
# videos = get_best_videos(task)
# for video in videos.videos:
#     print(video.url)