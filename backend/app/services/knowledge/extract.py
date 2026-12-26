"""Read one PDF and print its chapters and chunks as JSON.

Run this as its own process: a bad PDF can crash the PDF library or use too much memory.
"""

import json
import re
import resource
import sys
from collections import Counter

import pypdfium2
from pypdfium2.raw import FPDF_ERR_PASSWORD

MAX_PAGES = 2000
MAX_MEMORY_BYTES = 2 * 1024**3
# About 650 and 100 tokens of English. Characters need no tokenizer, and stay below the
# embedding limit of 8,191 tokens in every language.
CHUNK_CHARS = 2600
OVERLAP_CHARS = 400


class Unreadable(Exception):
    """The message is for the user."""


def read(path: str) -> dict:
    try:
        pdf = pypdfium2.PdfDocument(path)
    except pypdfium2.PdfiumError as error:
        if error.err_code == FPDF_ERR_PASSWORD:
            raise Unreadable("This PDF is protected with a password.") from None
        raise Unreadable("This PDF is damaged.") from None
    if len(pdf) > MAX_PAGES:
        raise Unreadable(f"This PDF has more than {MAX_PAGES:,} pages.")

    pages = [_clean(page.get_textpage().get_text_range()) for page in pdf]
    if sum(bool(page.strip()) for page in pages) * 2 < len(pages) or not any(map(str.strip, pages)):
        raise Unreadable("Most pages have no text. Athena cannot read scanned pages yet.")

    source, starts = "outline", _outline(pdf)
    if not _valid(starts, len(pdf)):
        source, starts = "headings", _headings(pdf)
    if not _valid(starts, len(pdf)):
        source, starts = None, []
    return {
        "page_count": len(pdf),
        "structure_source": source,
        "sections": [
            {"title": title, "page_start": page, "page_end": max(page, end - 1)}
            for (title, page), (_, end) in zip(starts, [*starts[1:], ("", len(pdf) + 1)])
        ],
        "chunks": chunk(pages, [page for _, page in starts]),
    }


def _clean(text: str) -> str:
    # PDFium marks a hyphen at the end of a line with U+FFFE. Join the two parts of the word.
    text = re.sub("\ufffe(\r\n)?", "", text).replace("\r\n", "\n")
    # PostgreSQL cannot store a zero character or half of a surrogate pair.
    return re.sub("[\x00-\x08\x0b-\x1f\ud800-\udfff]", "", text)


def _valid(starts: list[tuple[str, int]], page_count: int) -> bool:
    pages = [page for _, page in starts]
    return len(pages) >= 2 and pages == sorted(pages) and 1 <= pages[0] and pages[-1] <= page_count


def _outline(pdf: pypdfium2.PdfDocument) -> list[tuple[str, int]]:
    """Return the title and first page of each chapter in the bookmarks."""
    entries = []
    for bookmark in pdf.get_toc():
        target = bookmark.get_dest()
        index = target.get_index() if target else None
        title = " ".join(_clean(bookmark.get_title()).split())
        if index is not None and title:
            entries.append((bookmark.level, title, index + 1))
    if sum(level == 0 for level, *_ in entries) == 1:  # only the book title is at the top
        entries = [(level - 1, title, page) for level, title, page in entries if level > 0]

    chapters, chapter_level = [], 0
    for level, title, page in entries:
        if level == 0:
            chapter_level = 0
        if level <= chapter_level:
            chapters.append((title, page))
            if re.match(r"part\b", title, re.IGNORECASE):  # the chapters are one level below
                chapter_level = level + 1
    return chapters


def _headings(pdf: pypdfium2.PdfDocument) -> list[tuple[str, int]]:
    """Return the pages that start with large text. Use the most common large size as the limit."""
    text_sizes, pages = Counter(), []
    for page in pdf:
        textpage = page.get_textpage()
        position, lines = 0, []
        for line in textpage.get_text_range().split("\r\n"):
            if title := _clean(line).strip():
                size = _height(textpage, position + len(line) - len(line.lstrip()))
                text_sizes[size] += len(title)
                lines.append((title, size))
            position += len(line) + 2
        pages.append(lines)

    body = text_sizes.most_common(1)[0][0]
    large = Counter(round(lines[0][1]) for lines in pages if lines and lines[0][1] >= 1.5 * body)
    if not large:
        return []
    limit = large.most_common(1)[0][0] - 1
    starts = []
    for number, lines in enumerate(pages, 1):
        title = []
        for text, size in lines[:4]:  # a title can have more than one line
            if size < limit:
                break
            title.append(text)
        if title:
            starts.append((" ".join(title), number))
    return starts


def _height(textpage: pypdfium2.PdfTextPage, index: int) -> float:
    try:
        _, bottom, _, top = textpage.get_charbox(index, loose=True)
    except pypdfium2.PdfiumError:
        return 0
    return round(top - bottom, 1)


def chunk(pages: list[str], section_starts: list[int]) -> list[dict]:
    """Split the pages into overlapping chunks. A chunk never contains text from two sections."""
    chunks, lines, size, section = [], [], 0, None

    def save() -> None:
        if text := "\n".join(line for _, line in lines).strip():
            chunks.append(
                {
                    "section": section,
                    "page_start": lines[0][0],
                    "page_end": lines[-1][0],
                    "text": text,
                }
            )

    for number, page in enumerate(pages, 1):
        if number in section_starts:
            save()
            lines, size = [], 0
            # The last one, if two sections start on this page.
            section = len(section_starts) - 1 - section_starts[::-1].index(number)
        for full_line in page.splitlines():
            line = full_line.rstrip()
            for start in range(0, len(line), CHUNK_CHARS):
                part = line[start : start + CHUNK_CHARS]
                if size + len(part) > CHUNK_CHARS:
                    save()
                    # Repeat the last lines, so a sentence at the border stays complete in one chunk.
                    while lines and (size > OVERLAP_CHARS or size + len(part) > CHUNK_CHARS):
                        size -= len(lines.pop(0)[1]) + 1
                lines.append((number, part))
                size += len(part) + 1
    save()
    return chunks


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY_BYTES, MAX_MEMORY_BYTES))
    try:
        result = read(sys.argv[1])
    except Unreadable as error:
        result = {"error": str(error)}
    json.dump(result, sys.stdout)
