"""Run the LangGraph agent on one question entered in the terminal."""

from agent import answer_question


if __name__ == "__main__":
    question = input("Question: ").strip()
    if not question:
        raise SystemExit("Please enter a question.")

    print(answer_question(question))
