"""Fetch one course question and answer it locally."""

import argparse

from agent import answer_question
from course_api import get_questions


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-id", help="Course task ID; default is first text-only question")
    args = parser.parse_args()

    questions = get_questions()
    if args.task_id:
        question = next(
            (item for item in questions if item["task_id"] == args.task_id), None
        )
        if question is None:
            raise SystemExit(f"Unknown task ID: {args.task_id}")
    else:
        question = next(item for item in questions if not item.get("file_name"))

    print(f"Task ID: {question['task_id']}")
    print(
        answer_question(
            question["question"],
            task_id=question["task_id"],
            file_name=question.get("file_name"),
        )
    )
