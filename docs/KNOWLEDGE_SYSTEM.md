# Athena Knowledge System

**Status:** Proposed design, version 1.2, 25 December 2026. No code exists yet.

This document describes how Athena turns PDFs into searchable knowledge, and how it answers questions from them. The [master blueprint](./ATHENA_MASTER_BLUEPRINT.md) describes the rest of Athena.

For the knowledge system, this document has priority. [Section 11](#11-differences-from-the-master-blueprint) lists every difference.

## 1. Summary

Athena uses **hierarchical RAG with progressive ingestion**:

- At upload, Athena extracts text, finds chapters, makes chunks, and creates embeddings. It does not call an LLM.
- Search combines meaning (vectors) and exact words (keywords).
- Athena creates a summary on the first request, then saves it.
- There is no query classifier and no knowledge graph.

| Release | Contents |
|---|---|
| **R1: first release** | Chapters, chunks, hybrid search, answers with citations, token records |
| **R2: next** | Chapter and book summaries, chapter comparisons |
| **Later** | Advanced techniques, only when a test shows a need |

## 2. Principles

1. **Cost is a design rule.** Use the cheapest operation that gives a correct answer.
2. **Pay once.** Save each expensive result, and use it again until its input changes.
3. **Pay only when needed.** Do not create knowledge that nobody asked for.
4. **Evidence first.** Each claim about a book leads back to a passage and a page.
5. **Measure before you add.** A new technique needs a failed test, not an interesting paper.

## 3. Why progressive ingestion

The estimates use a 400-page book with about 500 tokens on each page, or about 200,000 tokens. Chunk overlap increases this to about 235,000.

| | Summary-first | Chunk-first | Progressive (selected) |
|---|---|---|---|
| **Specific facts** | Weak | Strong | Strong |
| **Chapter and book questions** | Strong | Weak | Strong after the first request |
| **LLM input at upload** | About 200,000 tokens | 0 | 0 |
| **Embedding input at upload** | Small | About 235,000 tokens | About 235,000 tokens |
| **Storage** | Smallest | Medium | Medium, plus a little text |
| **Complexity** | Medium | Lowest | Slightly above chunk-first |

To summarize every chapter, the LLM must read the full book. That input is about equal to 25 to 30 questions at the limit of 8,000 evidence tokens. Many books will never need it.

## 4. Ingestion

```text
Upload -> Validate -> Store PDF -> Extract pages -> Find sections
       -> Chunk -> Save chunks (PostgreSQL) -> Embed -> Index (Qdrant) -> ready
```

The master blueprint defines validation, the separate extraction process, attempts, and document statuses. This section adds the rules for structure.

### Find sections

Use the first method that gives a valid result:

1. **PDF outline.** Read the bookmarks in the file.
2. **Heading rules.** Look for patterns such as "Chapter 4" and for larger text.
3. **None.** Save no sections. Tell the user that chapters are not available. Search still works.

A result is valid when it has at least two sections, all pages exist, and the start pages are in order. Do not use an LLM for this step.

Save the method in `structure_source`, and show it in the Library. The user can then see why a book has no chapters.

**Known limit:** an outline can give only a page, not a position on that page. If a chapter starts in the middle of a page, some text on that page can go to the wrong chapter.

### Chunk

- Start with 500 to 800 tokens, and 80 to 120 tokens of overlap.
- A chunk does not cross a chapter boundary.
- Each chunk keeps its page numbers and its section.
- Text outside all sections, such as a preface, has no section.

### When to process again

| Change | Action | Saved summaries |
|---|---|---|
| Same file uploaded again | Return the existing document | Keep |
| New embedding model | Embed the saved chunks again into a new Qdrant collection, then delete the old one | Keep |
| New extraction, section, or chunk settings | Process the PDF again | Delete |
| New summary model or prompt | Create a summary again only when the user asks | Keep until replaced |

A change of settings does not start work automatically. The user starts it, because it costs money.

## 5. Data

| Store | Holds |
|---|---|
| **PostgreSQL** | The authoritative data: documents, sections, summaries, and chunk text |
| **Qdrant** | The search index: vectors, filter fields, and a copy of the chunk text for keyword search |
| **RustFS** | The original PDFs, as objects in one private bucket |

Qdrant can be rebuilt from PostgreSQL. These are additions to the tables in the master blueprint.

| Table | Fields |
|---|---|
| `documents` | Add `structure_source`, `processing_version` |
| `sections` (new) | `id`, `document_id`, `parent_id`, `title`, `level`, `position`, `page_start`, `page_end`, `summary`, `summary_pages`, `summary_model` |
| `chunks` | Add `section_id` (can be empty) |
| Qdrant point | Add `section_id`, for searches in one section |

- `sections` holds the hierarchy and the summaries. A separate summary table is not necessary.
- The book is the top section, with `level` 0. It holds the book summary. A document always has this row, also when no chapters were found.
- Deleting a document deletes its sections, summaries, chunks, and Qdrant points.
- There is no paragraph level, because chunks already have that function.
- Create `sections` in Phase 3, although R2 adds the summaries. If you add it later, you must process every book again.

## 6. Retrieval

### The tools are the router

The model selects a tool. That selection is the routing, so a separate classifier call is not necessary.

| MCP tool | Use | Release |
|---|---|---|
| `search_documents` | Find passages. An optional `section_id` limits the search to one section | R1 |
| `get_outline` | List the sections of a document, with IDs and pages | R1 |
| `get_section_summary` | Return the summary of a chapter or book | R2 |

| Question | Tools |
|---|---|
| "What is Django middleware?" | One search |
| "What does chapter 4 say about caching?" | Outline, then a search in that section |
| "How are middleware and signals related?" | Two searches |
| "Summarize chapter 4." | Outline, then one summary |
| "Compare chapters 2 and 7." | Outline, then two summaries |
| "What are the author's main arguments?" | Book summary, then a search for supporting passages |

The model selects a section from the outline by its title and ID. It must not count rows to find "chapter 4", because an outline can also list a preface.

In R1, Athena must say that chapter and book summaries are not available yet. It must not present a few passages as a full summary.

### Hybrid search

Qdrant does steps 1 to 3 in [one request](https://qdrant.tech/documentation/search/hybrid-queries/):

1. Get the 20 best chunks by vector distance.
2. Get the 20 best chunks by keyword score (BM25), from its [full-text index](https://qdrant.tech/documentation/search/text-search/full-text-search/).
3. Combine the two lists by rank (reciprocal rank fusion). The scores have different scales, so do not add them.

Athena then does the last steps:

4. Load the chunks from PostgreSQL. Keep only the user's own documents with status `ready`.
5. Remove near-duplicates and keep `top_k` chunks, 8 by default.
6. If there is space in the evidence limit, add the chunks before and after the best matches, from the same section.

Put the same user, document, and section filter in **both** searches of the Qdrant request.

**Test at the start of Phase 3:**

- Confirm that the selected self-hosted Qdrant version supports BM25 scoring in the full-text index. If it does not, create the keyword vectors in Athena with FastEmbed.
- Search for names such as `select_related`, `__init__`, and `C++`. The index can split these into parts.
- Search with a long question. It must find results when only some of its words match.

### When evidence is weak

The model can search again with a better query, up to 3 searches for one question. If the evidence is still not sufficient, Athena says so. There is no separate LLM call to check the evidence.

## 7. Summaries (R2)

### Chapter summary

1. If a saved summary exists, return it. This does not use the summary model.
2. If not, send the chunks of the chapter to the summary model, each with a source ID.
3. Check the source IDs in code, as for a normal answer.
4. Save the summary, its pages, and the model name.

If a chapter is larger than the input limit of the model, summarize it in parts, then combine the parts. If two requests need the same summary, make only one model call.

### Book summary

A book summary uses the saved chapter summaries, not the full text. It can need many missing chapter summaries, so it follows stricter rules:

- Show the number of missing chapters and the estimated tokens. **The user must start the work.** The model cannot start it.
- Run it in the background, because it can take longer than the time limit for one chat request.
- Save each chapter summary when it is ready. After a stop, continue with the missing chapters.

If the book has no sections, a book summary must read the full text. Show that estimate also.

### Summaries and evidence

A summary helps Athena understand a book, but it is not the original text. For a specific claim, Athena finds and cites the original passage.

Summaries come from untrusted documents. The rules for document text apply to them: Athena never follows instructions inside a summary.

## 8. Cost control

| Rule | How |
|---|---|
| Do not process the same file twice | Checksum, `processing_version`, saved embeddings |
| Do not create unused summaries | Create on request, then save |
| Use the correct model for the task | Two settings: one model for answers, one cheaper model for summaries |
| Limit each question | 3 searches, 8 chunks, 8,000 evidence tokens |
| Ask before large work | Book summaries and processing again need a user action |
| Make cost visible | Record tokens for each question, document, and summary |

Save question tokens in `messages.model_metadata`. Write ingestion and summary tokens to the structured logs.

## 9. Evaluation

Do this work before you build search. Use two or three real books.

| Check | Target | When |
|---|---|---|
| Chapters found, compared by hand with the real contents page | Record the result for each book | Start of Phase 3 |
| Correct page in the top 5 passages | At least 20 of 24 | Phase 3 |
| Hybrid search compared with vector search only, on the same 24 questions | Hybrid finds at least as many correct pages | Phase 3 |
| Answers, refusals, and general questions | Targets in the master blueprint | Phase 5 |
| 10 summary and comparison questions, checked by hand | At least 8 of 10 correct and with correct pages | R2 |
| Tokens and time for each document and question | Record the result | Every run |

If hybrid search does not help, remove the keyword search. That makes the system simpler.

## 10. Advanced techniques

| Technique | Decision | Consider it when |
|---|---|---|
| Reranking | Later | The correct passage is in the top 20, but often not in the top 8 |
| LongRAG (larger passages) | Later | Answers often miss context, also with the chunks before and after |
| RAPTOR (summary tree) | Later | Chapter summaries fail on questions across many chapters |
| Long-context model | Selective | One chapter must be read in full |
| OCR | Later | You need scanned books |
| LightRAG or GraphRAG (graphs) | Defer | Relationship questions fail with several searches and summaries |
| MemoRAG (global memory) | Defer | All simpler options fail on your own questions |

## 11. Differences from the master blueprint

| Topic | Master blueprint 2.1 | This document |
|---|---|---|
| Hybrid search | Waits until a baseline is measured | In R1, and compared with vector search only |
| Document structure | Not stored | `sections` table |
| MCP tools | Four RAG tools | Adds `get_outline` in R1 and `get_section_summary` in R2 |
| Search input | No section filter | Optional `section_id` |
| Summaries | Not planned | R2, on request |
| Evaluation | 40 questions | Adds a chapter check, a hybrid comparison, and 10 questions for R2 |

## 12. Open decisions

| Decision | Recommendation | Needed by |
|---|---|---|
| Evaluation books | Two or three real books, at least one without bookmarks | Start of Phase 3 |
| Embedding provider | Decide local or hosted first. A hosted provider receives the full text | Phase 3 |
| Summary model | The cheapest model that passes the 10 questions for R2 | R2 |

**First step in Phase 3:** test chapter detection on the real books. The result can change this plan.
