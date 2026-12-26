# Chunking: learning notes

How to split documents into small parts for search, which method to choose, and how to test it.

**Checked on 2026-12-26** against research papers, the reports by Chroma and Anthropic, and the code in Athena. All Python examples were run. They need no library. They build on each other, so run them from top to bottom.

**How to use this note:** start with [section 1](#1-which-method-do-i-need). Then read [section 11](#11-test-your-chunks), because no method is the best for all documents. The next step after chunking is in the [embeddings notes](embeddings.md).

## Contents

1. [Which method do I need?](#1-which-method-do-i-need)
2. [Key words](#2-key-words)
3. [Why we split text](#3-why-we-split-text)
4. [How large?](#4-how-large)
5. [Overlap](#5-overlap)
6. [The methods](#6-the-methods)
7. [Code: from simple to good](#7-code-from-simple-to-good)
8. [Keep the source](#8-keep-the-source)
9. [Give a chunk its context](#9-give-a-chunk-its-context)
10. [PDFs, tables, and code](#10-pdfs-tables-and-code)
11. [Test your chunks](#11-test-your-chunks)
12. [What research says](#12-what-research-says)
13. [When you need no chunks](#13-when-you-need-no-chunks)
14. [Common mistakes](#14-common-mistakes)
15. [How Athena makes chunks](#15-how-athena-makes-chunks)
16. [Sources](#16-sources)

---

## 1. Which method do I need?

| My documents | Start with | Section |
|---|---|---|
| Normal text, notes, articles | Paragraphs, joined up to a size limit | [7](#7-code-from-simple-to-good) |
| Books and long PDFs | The same, but never across a chapter | [10](#10-pdfs-tables-and-code) |
| Markdown or HTML | Split at headings, then at paragraphs | [6](#6-the-methods) |
| Source code | Split at functions and classes | [10](#10-pdfs-tables-and-code) |
| Tables | Keep rows together, and repeat the header | [10](#10-pdfs-tables-and-code) |
| Short items: FAQ, products, messages | One item is one chunk | [13](#13-when-you-need-no-chunks) |
| Everything fits into the prompt | No chunks | [13](#13-when-you-need-no-chunks) |

**A good start for most projects:** 400 to 800 tokens, split at paragraphs, with a small overlap or none. Save the page and the heading with each chunk. Then test with your own questions.

## 2. Key words

| Word | Simple meaning |
|---|---|
| **Chunk** | One small part of a document. Search returns chunks, not documents |
| **Token** | A piece of a word. In English, one token is about 4 characters |
| **Overlap** | Text that is at the end of one chunk and again at the start of the next |
| **RAG** | Retrieval-Augmented Generation: search first, and then let the AI model answer with the results |
| **Retrieval** | The search step |
| **Boundary** | The place where one chunk ends and the next starts |
| **Metadata** | Facts about the chunk: document, page, heading |
| **Recall** | How much of the correct text the search found |
| **Precision** | How much of the found text was useful |
| **Semantic chunking** | Split where the topic changes. An embedding model finds these places |
| **Parent chunk** | A larger part around a small chunk |

## 3. Why we split text

You could make one vector for a full book. It would not work, for three reasons:

1. **One vector has one meaning.** A book has thousands of topics. Its vector is a mix of all, and matches no question well.
2. **The model has a limit.** `text-embedding-3-small` accepts 8,192 tokens for one text. A book has 200,000 or more.
3. **The answer needs little text.** The AI model reads what you send, and you pay for each token. Text that does not help can also confuse it.

So chunking is a balance:

| Chunks too small | Chunks too large |
|---|---|
| "It grew by 3%." What grew? | Several topics in one vector |
| An answer is split over two chunks | Much useless text in the prompt |
| More vectors to save | Fewer different sources fit into the prompt |

**The rule of thumb:** a person who reads only this chunk should understand it.

## 4. How large?

| Size | Good for |
|---|---|
| 64 to 128 tokens | Short facts: names, dates, numbers |
| 200 to 400 tokens | Precise search, and little useless text |
| 400 to 800 tokens | Explanations. A good start for books and guides |
| 512 to 1,024 tokens | Questions that need more context |
| More than 1,000 tokens | Rarely. The meaning becomes a mix |

These are starting points, not laws. One study found that the best size changes with the documents **and** with the embedding model.

**Characters or tokens?**

| Count | Plus | Minus |
|---|---|---|
| Characters | Simple, fast, no library | Not exact |
| Tokens | Exact for limits and cost | Needs the tokenizer of the model |

The number of tokens depends on the language. This was measured with `cl100k_base`, the tokenizer of `text-embedding-3-small`:

| Text | Characters | Tokens |
|---|---|---|
| The cat sleeps on the sofa. | 27 | 7 |
| बिल्ली सोफे पर सो रही है। (Hindi) | 25 | 25 |
| બિલાડી સોફા પર સૂવે છે. (Gujarati) | 23 | 37 |

So 2,600 characters are about 650 tokens in English. In Gujarati, the same number can be more than 4,000. If you count characters, check that your largest chunk is still below the model limit.

## 5. Overlap

Overlap repeats some text, so a sentence at a boundary is complete in one of the two chunks.

```text
Chunk 1:  [ A  B  C  D ]
Chunk 2:           [ D  E  F  G ]
Chunk 3:                    [ G  H  I ]
```

| Plus | Minus |
|---|---|
| An answer at a boundary is not cut | More chunks, more vectors, more cost |
| | The same text can come back twice |

**Is it necessary?** It depends:

- In the Chroma report, chunks of 400 tokens **without** overlap were as good as with 200 tokens of overlap, and wasted less.
- In the same report, a small embedding model with chunks of 250 tokens found more **with** overlap, but only with one of the two methods.
- If you split at paragraphs, you need less overlap, because you do not cut sentences.

**Start with 0% to 15%.** An overlap of 50% almost doubles your cost, and the tests do not show a clear gain.

## 6. The methods

| Method | How it splits | Plus | Minus |
|---|---|---|---|
| **Fixed size** | Every N characters | Three lines of code | Cuts words and sentences. Weak in tests |
| **Recursive** | At paragraphs. If a part is too large, at lines, then sentences, then words | Simple and good | Does not know headings |
| **Paragraph groups** | Joins paragraphs up to a limit | Follows the ideas of the writer. Strong in tests | The text needs real paragraphs |
| **Structure** | At headings, chapters, or functions | The chunk has a clear topic and a title | Needs a clean format |
| **Semantic** | Where the meaning changes | Works for text without structure | An extra embedding for each sentence. Often not better |
| **AI model** | A language model chooses the boundaries | Can be very good inside one document | Slow and expensive |
| **Late chunking** | First the model reads the full text, and then you split its result | Each vector knows the context | Needs a special model. Not possible with the OpenAI API |

**The best simple choice is structure first, and paragraphs inside it.** Try the expensive methods only if a test shows that you need them.

## 7. Code: from simple to good

The example text:

```python
TEXT = """Cats sleep a lot. An adult cat sleeps 12 to 16 hours a day.

They hunt in the early morning. That is why your cat wakes you up.

Food

A kitten needs four small meals a day. An adult cat needs two."""
```

**Fixed size.** This shows the problem:

```python
def fixed(text: str, size: int) -> list[str]:
    return [text[start : start + size] for start in range(0, len(text), size)]


for part in fixed(TEXT, 50)[:2]:
    print(repr(part))
# -> 'Cats sleep a lot. An adult cat sleeps 12 to 16 hou'
# -> 'rs a day.\n\nThey hunt in the early morning. That is'
```

It cuts the word "hours". Nobody can find "16 hours" now.

**Recursive.** Split at the best separator. Go to a weaker one only if a part is still too large.

```python
def recursive(text: str, size: int, separators=("\n\n", "\n", ". ", " ")) -> list[str]:
    if len(text) <= size:
        return [text.strip()] if text.strip() else []
    if not separators:
        return fixed(text, size)
    first, *others = separators
    chunks, current = [], ""
    for part in text.split(first):
        if len(current) + len(first) + len(part) <= size:
            current = f"{current}{first}{part}" if current else part
            continue
        chunks += recursive(current, size, others)
        current = part
    return chunks + recursive(current, size, others)


for part in recursive(TEXT, 70):
    print(repr(part))
# -> 'Cats sleep a lot. An adult cat sleeps 12 to 16 hours a day.'
# -> 'They hunt in the early morning. That is why your cat wakes you up.'
# -> 'Food\n\nA kitten needs four small meals a day. An adult cat needs two.'
```

With a limit of 70 characters, each idea stays complete. In a real project, use a limit of about 2,000 characters.

**With overlap.** Work with lines or sentences, not with characters. Then the repeated text is readable too.

```python
def with_overlap(sentences: list[str], per_chunk: int, repeat: int) -> list[str]:
    step = per_chunk - repeat
    last = max(len(sentences) - repeat, 1)
    return [" ".join(sentences[start : start + per_chunk]) for start in range(0, last, step)]


print(with_overlap(["A.", "B.", "C.", "D.", "E."], per_chunk=3, repeat=1))
# -> ['A. B. C.', 'C. D. E.']
```

**A library or your own code?** LangChain has `RecursiveCharacterTextSplitter`, and there are others. For one type of document, 30 lines of your own code are enough. You also know exactly where each page starts. If you use the one from LangChain, look at its separators: Chroma got better results after they added sentence ends.

## 8. Keep the source

Save these facts with every chunk:

| Fact | Why |
|---|---|
| Document ID | To delete or update all chunks of a document |
| Owner | So users see only their own text |
| First and last page | For a citation such as "page 12" |
| Chapter or heading | Context for the AI model, and a filter for the search |
| Position in the document | To load the chunk before and after |
| The exact text | You cannot get it back from a vector |

```python
from dataclasses import dataclass


@dataclass
class Chunk:
    text: str
    page_start: int
    page_end: int
    heading: str | None


chunk = Chunk("Cats sleep a lot.", page_start=12, page_end=12, heading="Sleep")
print(f"{chunk.heading}, page {chunk.page_start}: {chunk.text}")
# -> Sleep, page 12: Cats sleep a lot.
```

**You must collect the page while you split.** You cannot add it later without errors, because the same sentence can be on several pages.

If you change the chunk size, all old chunks are wrong. Delete them, make new ones, and pay for new vectors.

## 9. Give a chunk its context

A chunk can lose its meaning. "The company's revenue grew by 3%" does not say which company or which year. There are five solutions. Start with the cheapest.

**1. Put the heading in front.** This is free.

```python
def with_heading(chunk: Chunk, document: str) -> str:
    return f"{document} > {chunk.heading}\n\n{chunk.text}"


print(with_heading(chunk, "Cat care").splitlines()[0])
# -> Cat care > Sleep
```

Embed this longer text, but show the user the original text.

**2. Load the neighbours.** Search with small chunks. Then also give the AI model the chunk before and after.

**3. Parent chunks.** Search with small chunks of 200 tokens. Give the AI model the full section around the best one. You get a precise search **and** enough context.

**4. Contextual retrieval.** An AI model reads the document, and writes 50 to 100 tokens of context for each chunk. You embed this text together with the chunk. Anthropic measured how often the search missed the correct chunk in the first 20 results:

| Method | Failed searches |
|---|---|
| Normal vectors | 5.7% |
| Vectors with context | 3.7% |
| Vectors and BM25, both with context | 2.9% |
| The same, and reranking | 1.9% |

The company sells the model that writes the context, so test it on your own data. It costs one model call for each chunk. Prompt caching makes this cheaper.

**5. Late chunking.** A long-context embedding model reads the full text first. Then you make one vector for each chunk from its result. You need access to the inside of the model, so the normal OpenAI API cannot do it. `voyage-context-4` is a service with a similar idea.

## 10. PDFs, tables, and code

**PDFs** are the most difficult. A PDF stores the position of letters, not paragraphs.

| Problem | What to do |
|---|---|
| Lines end in the middle of a sentence | Do not trust single line breaks |
| Words with a hyphen at the line end | Join the two parts |
| Page headers and page numbers in the text | Remove lines that repeat on every page, if they harm the search |
| Two columns | Check that the text has the correct order |
| Scanned pages | They have no text. You need OCR, which reads text from pictures |
| Chapters | Read the bookmarks of the PDF first. Then look for large text |

**Look at the extracted text before you change the chunk size.** Many "chunking problems" are extraction problems.

**Tables:** a row without its header has no meaning. Keep the table in one chunk. If it is too large, repeat the header in each part. You can also write each row as a sentence: "Plan Basic: price 5 USD, storage 10 GB".

**Source code:** split at functions and classes, not in the middle. Keep the file name and the class name with the chunk. Tree-sitter is a tool that finds these places for many languages.

**Chats and meetings:** keep the name of the speaker. Split at a new topic or after a long pause.

**Web pages:** remove the menu, footer, and cookie text first.

## 11. Test your chunks

Without a test, you only guess. A small test needs one hour, and you can use it for years.

1. **Write 20 to 50 real questions.** Use the words of a user, not the words of the document.
2. **Write down the correct place:** the document and page, or a short exact quote.
3. **Search, and count.** Is the correct place in the first 5 results?
4. **Change one thing,** for example the size. Run it again.

```python
def hit_rate(results: dict[str, list[int]], correct: dict[str, int], k: int) -> float:
    """How many questions have the correct page in the first k results?"""
    hits = sum(correct[question] in pages[:k] for question, pages in results.items())
    return hits / len(results)


results = {"How long do cats sleep?": [12, 40, 7], "How often do I feed a kitten?": [3, 9, 31]}
correct = {"How long do cats sleep?": 12, "How often do I feed a kitten?": 31}
print(hit_rate(results, correct, k=1), hit_rate(results, correct, k=3))
# -> 0.5 1.0
```

| Measure | Question it answers |
|---|---|
| **Hit rate at 5** | Is the correct chunk in the first 5? Start with this |
| **MRR** | How high is the first correct result? |
| **Recall** | Did we find all the necessary text? |
| **Precision** | How much of the found text was useful? |
| **nDCG** | Are the best results at the top? Research papers use this |

**Be careful:**

- With 24 questions, one question is 4%. A difference of one question proves nothing.
- Compare with a fixed number of **tokens**, not only of chunks. Five large chunks contain more text than five small ones, so they win too easily.
- Use quotes or pages as the correct answer, not chunk IDs. The IDs change when you change the chunks.
- Read the failures yourself. They tell you more than the number.

## 12. What research says

| Study | Result |
|---|---|
| [36 methods, 6 subjects, 5 models](https://arxiv.org/abs/2603.06976) (2026) | Paragraph groups were the best: nDCG@5 of about 0.46. Fixed characters were below 0.25. The best method was different for each subject |
| [Taxonomy of chunking](https://arxiv.org/abs/2602.16974) (2026) | To search many documents, simple structure methods beat AI models. To search inside one document, an AI method was the best |
| [Is semantic chunking worth it?](https://arxiv.org/abs/2410.13070) (2024) | The higher cost of semantic chunking did not bring a constant gain |
| [Chunk size](https://arxiv.org/abs/2505.21700) (2025) | 64 to 128 tokens for short facts. 512 to 1,024 when the question needs more context |
| [Chroma report](https://www.trychroma.com/research/evaluating-chunking) (2024) | See the table below |

Some rows from Chroma, with 5 results and `text-embedding-3-large`:

| Method | Size in tokens | Overlap | Recall | Precision |
|---|---|---|---|---|
| Recursive | 800 | 400 | 85.4% | 1.5% |
| Recursive | 400 | 200 | 88.1% | 3.3% |
| Recursive | 400 | 0 | 89.5% | 3.6% |
| Recursive | 200 | 0 | 88.1% | 7.0% |
| Semantic (Kamradt) | About 660 | 0 | 83.6% | 1.5% |
| Groups of similar parts (Cluster) | 400 | 0 | 91.3% | 4.5% |
| AI model | About 240 | 0 | 91.9% | 3.9% |

**What we can learn:**

- The recall of all methods is close: 84% to 92%. The results for single questions vary much more than that.
- Smaller chunks waste less text. The recall stays almost the same.
- Good simple chunks are nearly as good as expensive ones.
- Three of the studies say it directly: **the best method depends on your documents and your task.**

## 13. When you need no chunks

- **The text is short.** Send all of it to the AI model. Anthropic gives a limit of about 200,000 tokens, or 500 pages. With prompt caching, a repeated text costs less. But the model can miss facts in the middle of a very long prompt.
- **One item is one idea.** An FAQ entry, a product, or a support ticket is already a chunk.
- **The question needs the full document.** "Summarize this book" cannot work with 5 chunks. Make a summary of each chapter, and then join them.
- **The data has columns.** For "How many orders in May?", use SQL.

## 14. Common mistakes

| Mistake | Result | Do this |
|---|---|---|
| Split every 1,000 characters | Words and sentences are cut | Split at paragraphs first |
| Chunks from bad PDF text | The search fails, and nobody knows why | Read the extracted text first |
| No page number | You cannot show the source | Save it while you split |
| 50% overlap "to be safe" | Double cost, and double results | 0% to 15% |
| One chunk with two chapters | A mixed meaning, and a wrong title | Stop at each chapter |
| Semantic chunking on day one | Slow and expensive, maybe not better | Paragraphs first, then test |
| Size copied from a blog | It fits their documents, not yours | Your own 20 questions |
| New chunk size, old vectors | Two kinds of chunks in one search | Delete, and make all again |
| Empty or tiny chunks | Useless results | Drop empty ones, and join tiny ones |
| Only the vector is saved | You cannot read the text again | Save the text too |

## 15. How Athena makes chunks

| Part | Where |
|---|---|
| Reads the PDF, finds chapters, makes chunks | [`services/knowledge/extract.py`](../../backend/app/services/knowledge/extract.py) |
| Saves the chunks, and starts the embedding | [`services/knowledge/ingestion.py`](../../backend/app/services/knowledge/ingestion.py) |
| The test questions | [`evaluation/questions.json`](../../backend/evaluation/questions.json) |

**Method:** structure first, then lines. Athena finds the chapters. Inside a chapter, it adds line after line up to 2,600 characters. Then it repeats up to 400 characters in the next chunk.

| Choice | Reason |
|---|---|
| 2,600 characters | About 610 tokens in the test books. The largest chunk had 1,320 tokens |
| Characters, not tokens | Needs no tokenizer |
| 400 characters of overlap | About 15%. A sentence at a boundary stays complete |
| Never across a chapter | A chunk has one title, and a search can use one chapter |
| Lines, not paragraphs | A PDF often does not show where a paragraph ends |
| Chapters from bookmarks, then from large text | Most books have bookmarks |
| A separate process | A damaged PDF cannot stop Athena |

**Result:** three books gave 786 chunks. The correct page was in the first 5 results for 21 of 24 questions.

**Known limits:**

- Athena did not find a number inside a table.
- It cannot read scanned pages.
- It did not test other chunk sizes. 2,600 is a start value, not a measured best value.

**Ideas for later, not decisions:** put the book and chapter title in front of the text before the embedding. This is free, and the 24 questions can show if it helps.

## 16. Sources

| Topic | Link |
|---|---|
| Report by Chroma | <https://www.trychroma.com/research/evaluating-chunking> |
| 36 methods compared | <https://arxiv.org/abs/2603.06976> |
| Taxonomy of chunking methods | <https://arxiv.org/abs/2602.16974> |
| Cost of semantic chunking | <https://arxiv.org/abs/2410.13070> |
| Chunk size | <https://arxiv.org/abs/2505.21700> |
| Late chunking | <https://arxiv.org/abs/2409.04701> |
| Contextual retrieval | <https://www.anthropic.com/engineering/contextual-retrieval> |
| Models miss facts in the middle | <https://arxiv.org/abs/2307.03172> |
| Token counter by OpenAI | <https://github.com/openai/tiktoken> |

The numbers from the arXiv papers come from their summaries. The Chroma and Anthropic numbers come from the full reports.
