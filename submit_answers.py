"""Submit reviewed local answers to the Unit 4 scoring API."""

import argparse
import json
from pathlib import Path

from course_api import get_questions, submit_answers


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", required=True, help="Hugging Face username")
    parser.add_argument(
        "--agent-code",
        required=True,
        help="Public source URL, such as a static Hugging Face Space tree URL",
    )
    parser.add_argument("--answers", type=Path, default=Path("answers.json"))
    args = parser.parse_args()

    answers = json.loads(args.answers.read_text(encoding="utf-8"))
    expected_ids = {item["task_id"] for item in get_questions()}
    submitted_ids = [item["task_id"] for item in answers]
    if len(submitted_ids) != len(set(submitted_ids)):
        raise SystemExit("answers.json contains duplicate task IDs.")
    if set(submitted_ids) != expected_ids:
        raise SystemExit(
            "answers.json must contain exactly the 20 course task IDs before submission."
        )

    result = submit_answers(args.username, args.agent_code, answers)
    print(json.dumps(result, indent=2, ensure_ascii=False))
