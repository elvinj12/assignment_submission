"""List the public Unit 4 questions and their optional attachment names."""

from course_api import get_questions


if __name__ == "__main__":
    questions = get_questions()
    for index, item in enumerate(questions, start=1):
        print(f"\n{index}. Task ID: {item['task_id']}")
        print(f"   Level: {item.get('Level', 'unknown')}")
        print(f"   Attachment: {item.get('file_name') or '(none)'}")
        print(f"   Question: {item['question']}")
