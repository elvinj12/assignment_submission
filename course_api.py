"""Small client for the Hugging Face Agents Course Unit 4 scoring API."""

from pathlib import Path
import os
from typing import Any
from urllib.parse import quote

import requests


API_BASE = "https://agents-course-unit4-scoring.hf.space"


def get_questions() -> list[dict[str, Any]]:
    """Fetch the 20 public evaluation questions (answers are not included)."""
    response = requests.get(f"{API_BASE}/questions", timeout=30)
    response.raise_for_status()
    return response.json()


def download_task_file(
    task_id: str,
    file_name: str | None,
    destination: Path = Path("data/files"),
) -> Path:
    """Download a task's attached file and return its local path."""
    response = requests.get(
        f"{API_BASE}/files/{quote(str(task_id), safe='')}", timeout=60
    )
    if response.status_code == 404:
        # The scoring Space currently advertises attachments but may not map
        # them locally. The GAIA files live beside validation metadata.
        if not file_name:
            response.raise_for_status()
        encoded_name = quote(Path(file_name).name, safe="")
        dataset_url = (
            "https://huggingface.co/datasets/gaia-benchmark/GAIA/resolve/"
            f"main/2023/validation/{encoded_name}"
        )
        headers = {}
        if token := os.getenv("HF_TOKEN"):
            headers["Authorization"] = f"Bearer {token}"
        response = requests.get(dataset_url, headers=headers, timeout=120)
        if response.status_code in (401, 403):
            raise PermissionError(
                "The course file endpoint returned 404 and the GAIA dataset "
                "requires accepted access terms plus an HF_TOKEN with read "
                "access. See https://huggingface.co/datasets/gaia-benchmark/GAIA."
            )
    response.raise_for_status()

    # Keep the server-provided name inside our local download folder.
    safe_name = Path(file_name or "").name
    if not safe_name:
        safe_name = f"{task_id}.bin"
    destination.mkdir(parents=True, exist_ok=True)
    local_path = destination / safe_name
    local_path.write_bytes(response.content)
    return local_path


def submit_answers(
    username: str,
    agent_code: str,
    answers: list[dict[str, str]],
) -> dict[str, Any]:
    """Submit answer records and return the aggregate score response."""
    payload = {
        "username": username,
        "agent_code": agent_code,
        "answers": answers,
    }
    response = requests.post(f"{API_BASE}/submit", json=payload, timeout=60)
    response.raise_for_status()
    return response.json()
