"""Ask Athena the 24 questions, 6 that the books cannot answer, and 10 general ones.

It writes evaluation/answers.md. Read it, because only a person can check if a source supports an answer.
It uses the real chat model: one run costs a few US cents, plus the books if they are new.

Run it in backend/, with PostgreSQL, RustFS, and Qdrant: .venv/bin/python -m evaluation.answers
"""

import asyncio
import json
import logging

from app.adapters.database import User
from app.core.config import settings
from app.orchestrator import chat
from app.services import conversations, costs
from evaluation.check import FOLDER
from evaluation.search import USER, add_books, use_own_storage


class RemovedCitations(logging.Handler):
    count = 0

    def emit(self, record):
        self.count += record.getMessage() == "citation removed"


async def ask(questions: list[str]) -> dict:
    """Ask the questions in one conversation. Return the last answer."""
    conversation_id = None
    for question in questions:
        turn = await conversations.start_turn(USER, conversation_id, question)
        conversation_id = turn.conversation_id
        text, tools, sources = "", [], []
        async for event, data in chat.answer(turn, User(id=USER, display_name="Asha")):
            text += data.get("text", "")
            tools += [data["name"]] if event == "tool_started" else []
            sources += [data] if event == "source" else []
    return {"text": text, "tools": tools, "sources": sources}


def accepted(question: dict, sources: list[dict], ids: dict[str, int]) -> bool:
    """Is there a source with an accepted page for each part of the evidence?"""
    return all(
        any(
            source["document_id"] == ids[question["book"]]
            and any(source["page_start"] <= int(page) <= source["page_end"] for page in part)
            for source in sources
        )
        for part in question["evidence"]
    )


async def main() -> None:
    data = json.loads((FOLDER / "questions.json").read_text())
    ids = await add_books(data["books"])
    removed = RemovedCitations()
    chat.logger.addHandler(removed)
    limit = asyncio.Semaphore(4)

    async def run(kind: str, question: dict | str) -> dict:
        if kind == "book":
            # The words "my books" are how a user asks for a search.
            asked = [f"What do my books say? {question.get('previous', question['question'])}"]
            if "previous" in question:
                asked.append(question["question"])
        else:
            asked = [question]
        async with limit:
            result = await ask(asked)
        if kind == "book":
            result["expected"] = question["answer"]
            result["page"] = accepted(question, result["sources"], ids)
        return {"kind": kind, "asked": asked, **result}

    kinds = {"book": data["questions"], "unanswerable": data["unanswerable"], "general": data["general"]}
    results = await asyncio.gather(*(run(kind, q) for kind, questions in kinds.items() for q in questions))

    total = (await costs.report(USER))["total"]
    summary = [
        f"Model: {settings.chat_model}",
        f"Book questions with an accepted page in the sources: {sum(r.get('page', False) for r in results)} of 24",
        f"Unanswerable questions without a source: {sum(not r['sources'] for r in results if r['kind'] == 'unanswerable')} of 6",
        f"General questions without a tool: {sum(not r['tools'] for r in results if r['kind'] == 'general')} of 10",
        f"Citations removed: {removed.count}",
        f"All runs so far: {total['paid_usd']:.4f} US dollars",
    ]
    lines = ["# Answers", "", *(f"- {line}" for line in summary)]
    for number, result in enumerate(results, 1):
        lines += ["", f"## {number}. {' → '.join(result['asked'])}", ""]
        if result["kind"] == "book":
            lines += [f"**Expected:** {result['expected']}", f"**Accepted page:** {result['page']}", ""]
        lines += [result["text"], "", f"Tools: {result['tools']}"]
        lines += [
            f"{n}. {s['document']}, pages {s['page_start']}-{s['page_end']}"
            for n, s in enumerate(result["sources"], 1)
        ]
    (FOLDER / "answers.md").write_text("\n".join(lines) + "\n")
    print("\n".join(summary))


if __name__ == "__main__":
    use_own_storage()
    asyncio.run(main())
