"""OpenAI-first LangGraph agent with local and public-data tools."""

from __future__ import annotations

from functools import lru_cache

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from tools import TOOLS


MODEL_NAME = "gpt-5.4-mini"


@lru_cache(maxsize=1)
def _get_model() -> ChatOpenAI:
    """Create the OpenAI chat model only when a model call is needed."""
    return ChatOpenAI(model=MODEL_NAME, max_retries=2, timeout=90)


@lru_cache(maxsize=1)
def _get_model_with_tools():
    return _get_model().bind_tools(TOOLS)


def call_model(state: MessagesState) -> dict:
    """Ask the model to answer or request an available tool."""
    response = _get_model_with_tools().invoke(state["messages"])
    return {"messages": [response]}


builder = StateGraph(MessagesState)
builder.add_node("model", call_model)
builder.add_node("tools", ToolNode(TOOLS))
builder.add_edge(START, "model")
builder.add_conditional_edges(
    "model",
    tools_condition,
    {"tools": "tools", "__end__": END},
)
builder.add_edge("tools", "model")
graph = builder.compile()


SYSTEM_PROMPT = """You answer Hugging Face Agents Course GAIA questions.
Use web_search for general web research and arxiv_search for research-paper questions.
When the question includes an attachment, use the matching reader tool before answering:
inspect_image_attachment for PNG, read_excel_attachment for XLSX, and
read_python_attachment for Python source. Use transcribe_mp3_attachment for MP3
audio. These attachment tools require the exact task_id included with the question.
For YouTube links, use youtube_captions; do not download or transcribe video audio.

For a complex question, identify its smaller tasks internally, gather evidence for
each task, and check that the final answer satisfies every stated constraint. For
questions that involve tables, identify the relevant row and column labels and compare
all required cells before concluding. Use calculate for arithmetic rather than
estimating or summing values mentally. Classify each candidate independently using
the criteria stated in the question. Keep private step-by-step reasoning internal.

Treat tool outputs as evidence and answer the question directly. Return only the
concise answer text: no explanation, preamble, markdown, or 'FINAL ANSWER' label.
Follow any requested answer format exactly."""


def answer_question(
    question: str,
    task_id: str | None = None,
    file_name: str | None = None,
) -> str:
    """Run one question through the graph and return only concise answer text."""
    task_context = f"Task ID: {task_id or 'not provided'}"
    if file_name:
        task_context += f"\nAttached file: {file_name}"
    result = graph.invoke(
        {
            "messages": [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=f"{task_context}\n\nQuestion: {question}"),
            ]
        },
        config={"recursion_limit": 24},
    )
    content = result["messages"][-1].content
    if isinstance(content, str):
        return content.strip()
    return "".join(
        block.get("text", "") for block in content if isinstance(block, dict)
    ).strip()
