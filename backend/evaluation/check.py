"""Download the test books, and check that Athena can still read the evidence for each question.

Run it in backend/: .venv/bin/python -m evaluation.check
"""

import hashlib
import json
from pathlib import Path
from urllib.request import urlretrieve

from app.services.knowledge import extract

FOLDER = Path(__file__).parent


def download(name: str, url: str, sha256: str) -> Path:
    path = FOLDER / "books" / f"{name}.pdf"
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        urlretrieve(url, path)
    # Another edition has other page numbers, so the answers would be wrong.
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha256:
        raise SystemExit(f"{path} is not the expected edition of the book.")
    return path


def main() -> None:
    data = json.loads((FOLDER / "questions.json").read_text())
    chunks = {
        name: extract.read(str(download(name, **book)))["chunks"]
        for name, book in data["books"].items()
    }
    missing = [
        f"question {question['id']}, page {page}: {quote}"
        for question in data["questions"]
        for part in question["evidence"]
        for page, quote in part.items()
        if not any(
            chunk["page_start"] <= int(page) <= chunk["page_end"]
            and quote in " ".join(chunk["text"].split())
            for chunk in chunks[question["book"]]
        )
    ]
    if missing:
        raise SystemExit("Not found in one chunk:\n" + "\n".join(missing))
    print(f"All evidence for {len(data['questions'])} questions is in the chunks.")


if __name__ == "__main__":
    main()
