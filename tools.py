"""Tools available to the Hugging Face Agents Course GAIA agent."""

from __future__ import annotations

import base64
from functools import lru_cache
import math
import mimetypes
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from statistics import mean
from typing import Literal
from urllib.parse import parse_qs, urlparse

import requests
from ddgs import DDGS
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from openai import OpenAI
from openpyxl import load_workbook
from youtube_transcript_api import YouTubeTranscriptApi

from course_api import download_task_file, get_questions


MODEL_NAME = "gpt-5.4-mini"


@lru_cache(maxsize=1)
def _get_vision_model() -> ChatOpenAI:
    """Create the vision model only when an image question needs it."""
    return ChatOpenAI(model=MODEL_NAME, max_retries=2, timeout=90)


@lru_cache(maxsize=1)
def _get_openai_client() -> OpenAI:
    """Create the transcription client only when an MP3 needs it."""
    return OpenAI(max_retries=2, timeout=120)


def _task_attachment(task_id: str, expected_extension: str) -> Path:
    """Find and download a task's attachment, checking its type first."""
    item = next(
        (question for question in get_questions() if question["task_id"] == task_id),
        None,
    )
    if item is None:
        raise ValueError(f"Unknown course task ID: {task_id}")

    file_name = item.get("file_name")
    if not file_name:
        raise ValueError("This task has no attached file.")
    if Path(file_name).suffix.lower() != expected_extension:
        raise ValueError(f"The task attachment is not a {expected_extension} file.")

    return download_task_file(task_id, file_name)


@tool
def calculate(
    operation: Literal[
        "addition",
        "subtraction",
        "multiplication",
        "division",
        "average",
        "minimum",
        "maximum",
    ],
    values: list[float],
) -> str:
    """Calculate a basic operation over numeric values.

    Subtraction and division are evaluated from left to right. Addition,
    multiplication, average, minimum, and maximum accept one or more values;
    subtraction and division require at least two.
    """
    if not values:
        return "Error: provide at least one numeric value."
    if any(not math.isfinite(value) for value in values):
        return "Error: all values must be finite numbers."

    if operation == "addition":
        result = sum(values)
    elif operation == "multiplication":
        result = math.prod(values)
    elif operation == "average":
        result = mean(values)
    elif operation == "minimum":
        result = min(values)
    elif operation == "maximum":
        result = max(values)
    elif operation == "subtraction":
        if len(values) < 2:
            return "Error: subtraction requires at least two values."
        result = values[0]
        for value in values[1:]:
            result -= value
    elif operation == "division":
        if len(values) < 2:
            return "Error: division requires at least two values."
        result = values[0]
        for value in values[1:]:
            if value == 0:
                return "Error: division by zero."
            result /= value
    else:  # The Literal schema prevents this for normal tool calls.
        return f"Error: unsupported operation {operation!r}."

    return format(result, ".15g")


@tool
def web_search(query: str) -> str:
    """Search the web for relevant pages and short text snippets."""
    try:
        results = DDGS().text(query, max_results=5)
    except Exception as exc:
        return f"Web search is temporarily unavailable ({type(exc).__name__})."

    return "\n\n".join(
        f"{item.get('title', '')}\n{item.get('href', '')}\n{item.get('body', '')}"
        for item in results
    ) or "No search results found."


@tool
def arxiv_search(query: str) -> str:
    """Search arXiv papers and return titles, abstracts, and paper links."""
    try:
        response = requests.get(
            "https://export.arxiv.org/api/query",
            params={"search_query": f"all:{query}", "start": 0, "max_results": 5},
            timeout=30,
        )
        response.raise_for_status()
        root = ET.fromstring(response.text)
    except Exception as exc:
        return f"arXiv search is temporarily unavailable ({type(exc).__name__})."

    namespace = {"atom": "http://www.w3.org/2005/Atom"}
    entries = root.findall("atom:entry", namespace)
    if not entries:
        return "No matching arXiv papers found."

    papers = []
    for entry in entries:
        title = " ".join(
            entry.findtext("atom:title", default="", namespaces=namespace).split()
        )
        abstract = " ".join(
            entry.findtext("atom:summary", default="", namespaces=namespace).split()
        )
        link = entry.findtext("atom:id", default="", namespaces=namespace)
        papers.append(f"Title: {title}\nURL: {link}\nAbstract: {abstract}")
    return "\n\n".join(papers)


@tool
def inspect_image_attachment(task_id: str, focus: str) -> str:
    """Inspect the PNG attached to a course task and describe relevant details."""
    try:
        image_path = _task_attachment(task_id, ".png")
        mime_type = mimetypes.guess_type(image_path.name)[0] or "image/png"
        encoded_image = base64.b64encode(image_path.read_bytes()).decode("ascii")
        response = _get_vision_model().invoke(
            [
                SystemMessage(
                    content="Inspect the provided image carefully. Report only visual facts relevant to the question."
                ),
                HumanMessage(
                    content=[
                        {"type": "text", "text": focus},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime_type};base64,{encoded_image}"
                            },
                        },
                    ]
                ),
            ]
        )
        return str(response.content).strip()
    except Exception as exc:
        return f"Could not inspect the image attachment: {exc}"


@tool
def read_excel_attachment(task_id: str) -> str:
    """Read sheets and cell values from the XLSX attached to a course task."""
    try:
        workbook_path = _task_attachment(task_id, ".xlsx")
        workbook = load_workbook(workbook_path, read_only=True, data_only=True)
        output: list[str] = []
        remaining_chars = 24000
        try:
            for sheet in workbook.worksheets:
                output.append(f"Sheet: {sheet.title}")
                for row in sheet.iter_rows(values_only=True):
                    line = "\t".join("" if value is None else str(value) for value in row)
                    output.append(line)
                    remaining_chars -= len(line) + 1
                    if remaining_chars <= 0:
                        output.append("[Workbook text truncated to fit the tool output limit.]")
                        return "\n".join(output)
        finally:
            workbook.close()
        return "\n".join(output) or "The workbook contains no cell values."
    except Exception as exc:
        return f"Could not read the Excel attachment: {exc}"


@tool
def read_python_attachment(task_id: str) -> str:
    """Read the Python attachment as source text; this tool never executes it."""
    try:
        source_path = _task_attachment(task_id, ".py")
        source = source_path.read_text(encoding="utf-8", errors="replace")
        if len(source) > 24000:
            return source[:24000] + "\n[Source text truncated.]"
        return source
    except Exception as exc:
        return f"Could not read the Python attachment: {exc}"


@tool
def transcribe_mp3_attachment(task_id: str) -> str:
    """Transcribe the MP3 attached to a course task with OpenAI audio models."""
    try:
        audio_path = _task_attachment(task_id, ".mp3")
        with audio_path.open("rb") as audio_file:
            transcription = _get_openai_client().audio.transcriptions.create(
                model="gpt-transcribe",
                file=audio_file,
                response_format="text",
            )
        return str(transcription).strip() or "The audio transcription is empty."
    except Exception as exc:
        return f"Could not transcribe the MP3 attachment: {exc}"


def _youtube_video_id(video_url: str) -> str:
    """Extract a video ID from common YouTube URL forms or a bare ID."""
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_url.strip()):
        return video_url.strip()
    parsed = urlparse(video_url)
    host = parsed.netloc.lower().removeprefix("www.")
    if host == "youtu.be":
        video_id = parsed.path.strip("/").split("/")[0]
    elif host.endswith("youtube.com"):
        video_id = parse_qs(parsed.query).get("v", [""])[0]
        if not video_id and parsed.path.startswith("/shorts/"):
            video_id = parsed.path.split("/")[2]
    else:
        video_id = ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("Please provide a valid YouTube video URL or ID.")
    return video_id


@tool
def youtube_captions(video_url: str) -> str:
    """Fetch available YouTube captions; do not download or transcribe audio."""
    try:
        video_id = _youtube_video_id(video_url)
        transcript = YouTubeTranscriptApi().fetch(video_id)
        text = " ".join(segment.text for segment in transcript)
        return text[:24000] if text else "The video transcript is empty."
    except Exception as exc:
        return f"YouTube captions are unavailable ({type(exc).__name__})."


TOOLS = [
    calculate,
    web_search,
    arxiv_search,
    inspect_image_attachment,
    read_excel_attachment,
    read_python_attachment,
    transcribe_mp3_attachment,
    youtube_captions,
]
