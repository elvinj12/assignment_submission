"""Answer the course questions and save local records for review/submission."""

import argparse
import json
from pathlib import Path

from agent import answer_question
from course_api import get_questions


ANSWERS_PATH = Path("answers.json")


def load_existing_answers() -> dict[str, dict[str, str]]:
    if not ANSWERS_PATH.exists():
        return {}
    items = json.loads(ANSWERS_PATH.read_text(encoding="utf-8-sig"))
    return {item["task_id"]: item for item in items}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-answer every task instead of resuming from answers.json",
    )
    parser.add_argument(
        "--task-id",
        action="append",
        default=[],
        help="Re-answer only this task ID; repeat to select multiple tasks",
    )
    args = parser.parse_args()

    all_questions = get_questions()
    requested_ids = set(args.task_id)
    all_task_ids = {question["task_id"] for question in all_questions}
    unknown_ids = requested_ids - all_task_ids
    if unknown_ids:
        raise SystemExit(f"Unknown task ID(s): {', '.join(sorted(unknown_ids))}")
    if len(args.task_id) != len(requested_ids):
        raise SystemExit("Each --task-id may be specified only once.")

    questions = (
        [question for question in all_questions if question["task_id"] in requested_ids]
        if requested_ids
        else all_questions
    )
    # Targeted reruns preserve other saved answers and replace selected records.
    answers = (
        load_existing_answers()
        if requested_ids
        else ({} if args.force else load_existing_answers())
    )
    positions = {
        question["task_id"]: index
        for index, question in enumerate(all_questions, start=1)
    }
    for question in questions:
        index = positions[question["task_id"]]
        task_id = question["task_id"]
        if task_id in answers and task_id not in requested_ids:
            print(f"[{index}/{len(all_questions)}] {task_id}: already saved, skipping")
            continue
        print(f"[{index}/{len(all_questions)}] Answering {task_id} ...")
        submitted_answer = answer_question(
            question["question"],
            task_id=task_id,
            file_name=question.get("file_name"),
        )
        answers[task_id] = {
            "task_id": task_id,
            "submitted_answer": submitted_answer,
        }
        ordered = [
            answers[item["task_id"]]
            for item in all_questions
            if item["task_id"] in answers
        ]
        ANSWERS_PATH.write_text(
            json.dumps(ordered, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Answer: {submitted_answer}")

    print(f"Saved {len(answers)} answers in {ANSWERS_PATH}.")
