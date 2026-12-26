# Athena development log

What was built, why, what failed, and what is still unverified. Git shows the code changes, and the [blueprint](ATHENA_MASTER_BLUEPRINT.md) holds the plan.

**Rules:** add an entry after each finished piece of work, newest first. Keep it short. Leave out a line that has nothing to say. This repository is public, so never write keys, passwords, or private details here.

---

## 2026-12-26: Notes about chunking, embeddings, Qdrant, and MCP

- **Built:** four learning notes in `docs/notes/`. Each one explains the topic, gives examples, and shows how Athena uses it.
- **Tested:** the Python examples, against a real Qdrant 1.20.4, the OpenAI API, and the MCP SDK. Also all links.
- **Learned:** Athena never tested other chunk sizes. 2,600 characters is a start value.
- **Learned:** the small library has too few vectors for the fast index (HNSW), so Qdrant compares all of them. The results are exact.
- **Not verified:** the commands for the MCP Inspector and for Claude.

## 2026-12-26: Answers from PDFs, with sources (Phase 5)

- **Built:** the chat searches your PDFs through the MCP server. Each answer shows small numbers, and a list of documents and pages. The sources are saved with the chat.
- **Decided:** the model cites passage IDs and never writes page numbers. Athena removes an ID that it did not give, before you see it.
- **Decided:** one loop and no agent registry, because there is only one agent. No document selection, no excerpts, and no neighbouring passages.
- **Failed, then fixed:** the model answered some follow-ups without a search, and invented claims with citations that looked correct. The automatic check gave 24 of 24 for that run. Only a comparison with the pages showed the problem. A better instruction was not enough, so a follow-up to a cited answer must now start with a search.
- **Failed, then fixed:** a question about "my garden plan" did not start a search, because it did not contain the word "document".
- **Tested:** 23 of 24 answers supported by their pages, 6 of 6 unanswerable questions declined, and 10 of 10 general questions without a search. Also all backend and frontend tests, Chrome at desktop and phone sizes, and a PDF with harmful instructions, which the model ignored.
- **Not verified:** a check of the answers by a person, and results on new questions. The instructions were improved with the same questions.
- **Known limits:** the model sometimes answers a book question from its own knowledge, without sources. A valid source does not prove that the sentence is correct.

## 2026-12-26: The MCP server (Phase 4)

- **Built:** one MCP server inside Athena with three tools that only read: `list_documents`, `get_outline`, and `search_documents`. A search can be limited to one document or chapter. The chat does not use the tools yet.
- **Decided:** Athena sets the user for each call, outside the arguments. The model cannot choose the user.
- **Decided:** the server has no port, so no other program can reach it.
- **Decided:** no `get_document_info`, because `list_documents` gives the same data. No `ask_knowledge_base` until an external client needs it.
- **Decided:** a wrong document or chapter ID is an error and not an empty result. An empty result would look as if the book says nothing.
- **Tested:** all backend tests, with calls from two users at the same time, and the tools in the full Docker setup with a real book.

## 2026-12-26: Chapters with smaller titles

- **Fixed:** Athena found no chapters in a PDF without bookmarks, because its titles are only 1.4 times the size of the normal text. The limit was 1.5 and is now 1.3.
- **Tested:** Athena finds all 19 chapters in that PDF. The results for the three test books did not change.
- **Known limit:** a PDF that is already saved keeps its old result. Delete it and upload it again.

## 2026-12-26: Search in PDFs (Phase 3, part 2)

- **Built:** after Athena reads a PDF, OpenAI turns its text into vectors, and Qdrant 1.20.4 stores them. A search combines meaning and exact words. The chat does not use it yet.
- **Decided:** Qdrant scores the keywords itself, so Athena needs no other library for this.
- **Decided:** after the update, saved PDFs wait until the user chooses **Try again**. Their text must not go to OpenAI without a decision.
- **Decided:** if Qdrant is down, documents wait. Athena checks this before it pays for vectors.
- **Measured:** the correct page is in the top 5 for 21 of 24 questions (target: 20). Vectors alone find 22. For 100 random names from the books, hybrid search finds 95 and vectors alone find 45.
- **Changed a rule after a result:** hybrid search had to find at least as many pages as vectors alone, and it found one fewer. The names test was added after that, and it is the reason to keep the keyword search.
- **Tested:** 124 backend and 12 frontend tests, and the full Docker setup with a real book.
- **Known limit:** search did not find a number in a table (question 20).
- **Known limit:** **Try again** pays for all vectors of a document again.

## 2026-12-26: 24 questions to test search (Phase 3)

- **Built:** 24 questions about three free books, with short answers and the correct pages. A small script downloads the books and checks each quote.
- **Decided:** write the questions before search exists, so the search cannot influence them.
- **Decided:** accept every page that answers a question. For example, three pages in Pro Git explain `git fetch` and `git pull`.
- **Tested:** every quote is on its page and complete in one chunk. The check fails for a wrong page and for another edition of a book.
- **Known limit:** all three books are in English and about programming or statistics. Good results do not prove that search works for other books.

## 2026-12-26: Accounts, and a personal assistant

- **Built:** a page to log in or create an account. Athena knows the name of the person and acts as their own assistant. Each account has its own chats, PDFs, and costs.
- **Decided:** an account has a username, an email address, and a password. People log in with the username or the email. Athena sends no email yet, so it does not confirm the address.
- **Decided:** the first account takes over the built-in user, so data from before the login is not lost.
- **Decided:** keep logins in the database and not in a signed token. Then a logout really ends the login, and `.env` needs no new secret.
- **Tested:** 109 backend and 12 frontend tests, and the full Docker setup in Chrome with two accounts and a real GLM answer.
- **Known limit:** anyone who can open Athena can create an account and use the API keys. Wrong passwords have no limit. This is acceptable only while Athena is limited to one machine.
- **Known limit:** Athena knows the name, but nothing else from earlier chats. That needs the memory feature.

## 2026-12-26: New design and logo

- **Built:** a new neutral design for all screens, in the style of a Mac app. It follows the light or dark setting of the system. A simple one-color owl replaces the detailed owl and crescent.
- **Decided:** no accent color, and one font (Inter). The brand pack no longer applies.
- **Tested:** every screen in Chrome with sample data, in light and dark, and on phone widths of 390 and 320 px.

## 2026-12-26: Athena reads PDFs (Phase 3, part 1)

- **Built:** after an upload, Athena reads the PDF, finds its chapters, and saves its text in chunks. The Library shows the chapters, or the reason for a failure and a **Try again** button. Nothing leaves the machine yet.
- **Decided:** use PDFium (`pypdfium2`) and not PyMuPDF. The text and the speed are the same, and the license is simpler for a public repository.
- **Decided:** read each PDF in a separate process with a limit of 10 minutes, 2 GB of memory, and 2,000 pages. This process gets no keys.
- **Decided:** save only chapters, without the smaller parts inside them. Leave out `knowledge_bases` until a second one is necessary.
- **Learned:** without bookmarks, the size of the first line on a page finds the chapters. It found every chapter in three books.
- **Tested:** 91 backend and 10 frontend tests, and the full Docker setup in Chrome with real books. After a forced stop during the work, Athena continued by itself. While it read 1,503 pages, a typical request took 27 ms.
- **Known limit:** repeated page headers stay in the text. Remove them only if they make search worse.
- **Known limit:** if a chapter starts in the middle of a page, the text above it goes to the new chapter.

## 2026-12-26: PDF upload with RustFS

- **Built:** a Library screen to upload, list, and delete PDFs. RustFS 1.1.0 holds the files, and PostgreSQL holds the list. This completes Phase 2.
- **Decided:** Athena finds a duplicate by its content (SHA-256), not by its name.
- **Decided:** save the file before the record, and delete the file before the record. After a failure, the list never shows a document without its file, except if the last step of a delete fails. Then you can delete it again.
- **Decided:** add the document status, page count, and knowledge bases in Phase 3, because nothing uses them yet.
- **Decided:** chat starts and works also when the file storage does not.
- **Tested:** 72 backend and 10 frontend tests with a real RustFS, and the full Docker setup in Chrome: upload, duplicate, wrong file, large file, restart, delete, and storage outage.
- **Fixed:** the third link did not fit in the phone header. On a phone, the links now have no icons.
- **Known limit:** Athena checks only the start of the file. A damaged, encrypted, or scanned PDF is accepted, and Phase 3 will find it.
- **Known limit:** a crash in the middle of an upload can leave an unused file in the storage.

## 2026-12-26: FastAPI learning notes

- **Built:** [a note](notes/fastapi.md) about FastAPI, from the official docs and the installed version. Every Python example was run.
- **Learned:** FastAPI has no size limit for requests by default. Set `max_body_size` before Athena accepts PDF files.

## 2026-12-26: SQLModel, and notes about Pydantic and SQLModel

- **Built:** the 4 tables are now SQLModel classes, and all queries use a session. The database itself did not change, so no migration is needed.
- **Built:** learning notes for [Pydantic](notes/pydantic.md) and [SQLModel](notes/sqlmodel.md).
- **Decided:** use SQLModel from the start, before Phase 3 adds more linked tables. Before this, Athena used SQLAlchemy Core.
- **Decided:** keep the API models separate from the table classes, so a private column cannot reach the browser by accident.
- **Fixed:** new migrations would have stopped with a `NameError`, because they can contain SQLModel types. The template now imports `sqlmodel`.
- **Learned:** a table class does not check its data when it is created. Outside data must go through an API model first.
- **Tested:** all 62 backend tests, the Docker image, a trial migration with a new table, and every Python example in the notes.
- **Known limit:** SQLModel is still at version 0.0.x, so its version is locked. Read the release notes before an update.

## 2026-12-25: Chat with GLM from Together AI

- **Built:** `CHAT_MODEL` in `.env` selects the chat model. A name with a slash uses Together AI, and other names use OpenAI. Each provider has its own key.
- **Decided:** use `zai-org/GLM-5.3-Flash` for now, and possibly go back to `gpt-6-luna` later. Embeddings stay with OpenAI.
- **Fixed:** when OpenAI credit ran out or a spending limit was reached, Athena said "Wait, then try again". OpenAI has new error codes for this, and Athena now knows them.
- **Learned:** Together AI supports the same Responses API, so the OpenAI SDK and most of the code did not change.
- **Known limit:** Together AI often gives only 2 or 3 weeks of notice before it removes a model.

## 2026-12-25: Embedding model chosen

- **Decided:** use OpenAI `text-embedding-3-small` in Phase 3. A book of 235,000 tokens costs about $0.005, and Athena needs no extra service.
- **Decided against:** Together AI, because it has no pay-per-token embedding model. A local model keeps the text private, but this computer has no NVIDIA GPU.
- **Known limit:** OpenAI receives the full text of every document.
- **Not verified:** search quality on real books.

## 2026-12-25: OpenAI learning notes

- **Built:** [a note](notes/openai-sdk.md) about what the OpenAI API offers, from the official docs and the installed SDK.
- **Learned:** the Assistants, Evals, and Videos APIs and self-serve fine-tuning are retired, but the SDK still contains code for them.
- **Known limit:** prices and models change. The note shows the date when it was checked.

## 2026-12-25: Saved conversations

- **Built:** chats are saved in PostgreSQL. The sidebar lists them, and you can open, continue, and delete them. Each chat has its own address, so a refresh keeps it.
- **Decided:** the server loads the history. The browser sends only the new message, or asks for a retry.
- **Decided:** save the question and an empty answer before the call to OpenAI. A retry removes that answer, so an old answer that is saved late cannot come back.
- **Decided:** one built-in user owns every chat, and each chat query checks the owner. This makes it easier to add a login later.
- **Decided:** deleting a chat keeps its costs, because the money is already spent.
- **Tested:** 55 backend and 6 frontend tests, a database upgrade that keeps old costs, a full Docker restart, and Chrome with a fake model: refresh, Stop, retry, delete, and phone size.
- **Not verified:** a real OpenAI answer in a saved chat.
- **Known limit:** opening another chat stops an answer that is still being written. The part that was written is saved.

## 2026-12-25: Redesign of the chat and cost pages (`bb84b90`)

- **Built:** a sidebar, a new start screen, and a 30-day cost chart. The logo's crescent marks each answer.
- **Decided:** build the interface ourselves. The affectUI items put their styles inside the page, and Athena's security policy blocks that.
- **Failed, then fixed:** links broke in the middle of a word.
- **Tested:** 45 backend and 6 frontend tests, the production build, and Chrome at desktop and phone sizes with a fake model.
- **Not verified:** a real OpenAI answer in the new design, and browsers other than Chrome.

## 2026-12-25: Cost tracking (`209a096`)

- **Built:** PostgreSQL, a record for each OpenAI call, and a cost page at `/dashboard`.
- **Decided:** Athena counts its own tokens, so the costs cover only Athena. The page shows the price paid and the full price without caching.
- **Decided:** save the record before the call to OpenAI, so no answer can cost money without a record. As a result, chat needs the database.
- **Failed, then fixed:** the app and the database read the password from different places. Docker Compose now gives both the same one.
- **Learned:** the first restart test compared two empty answers, so it proved nothing. Check that a test has real data.
- **Known limit:** the cost is unknown when an answer is stopped, fails, or uses a model without a saved price.

## 2026-12-25: Phase 1, chat with OpenAI (`8e3ef89`)

- **Built:** answers that appear word by word, with Stop, retry, and clear errors.
- **Decided:** answers never load remote images or run HTML, and links show their full address. A harmful answer could use these to leak private text.
- **Failed, then fixed:** the browser still showed the old page after an update, most likely from its cache. The server now tells it to check for a new version.
- **Known limits:** a page refresh clears the chat. The model sees only the last 20 messages.

## 2026-12-25: Phase 0, foundation (`cc638d6` to `dd9cfa8`)

- **Built:** the blueprint, the backend, the web page, and one Docker command that starts Athena.
- **Decided:** one app with clear parts, not many small services. The storage is PostgreSQL, Qdrant, and RustFS, and each one is added only when a phase needs it.
