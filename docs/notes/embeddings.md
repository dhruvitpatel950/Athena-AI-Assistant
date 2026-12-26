# Embeddings: learning notes

How to turn text into numbers that describe its meaning, how to compare them, and which model to use.

**Checked on 2026-12-26** against the official docs and the version in Athena: `openai` 3.76.1 with `text-embedding-3-small`. All Python examples were run with the real API. Your numbers can be a little different.

**How to use this note:** start with [section 1](#1-which-part-do-i-need) to find the right part. Then read only that section. To split long text first, see the [chunking notes](chunking.md). To save and search the vectors, see the [Qdrant notes](qdrant.md).

## Contents

1. [Which part do I need?](#1-which-part-do-i-need)
2. [Key words](#2-key-words)
3. [Your first embedding](#3-your-first-embedding)
4. [Compare two texts](#4-compare-two-texts)
5. [What a score means](#5-what-a-score-means)
6. [What embeddings cannot do](#6-what-embeddings-cannot-do)
7. [Questions and documents](#7-questions-and-documents)
8. [Fewer dimensions](#8-fewer-dimensions)
9. [Tokens, limits, and batches](#9-tokens-limits-and-batches)
10. [Cost](#10-cost)
11. [Choose a model](#11-choose-a-model)
12. [Reranking](#12-reranking)
13. [Change the model](#13-change-the-model)
14. [Privacy](#14-privacy)
15. [Errors](#15-errors)
16. [Common mistakes](#16-common-mistakes)
17. [Old code: do not copy](#17-old-code-do-not-copy)
18. [How Athena uses embeddings](#18-how-athena-uses-embeddings)
19. [Official links](#19-official-links)

---

## 1. Which part do I need?

| I want to... | Use | Section |
|---|---|---|
| Search by meaning | Embed the texts and the question, then compare | [4](#4-compare-two-texts) |
| Find an exact name or code | Not embeddings alone. Add a word search | [6](#6-what-embeddings-cannot-do) |
| Know if a score is good | Test with your own questions | [5](#5-what-a-score-means) |
| Save memory | The `dimensions` option | [8](#8-fewer-dimensions) |
| Embed many texts quickly | A list in one request | [9](#9-tokens-limits-and-batches) |
| Know the price | Tokens × price | [10](#10-cost) |
| Pick a model | The model table | [11](#11-choose-a-model) |
| Get a better order of results | A reranker | [12](#12-reranking) |
| Use another model | Embed everything again | [13](#13-change-the-model) |

Other uses, with the same vectors: find duplicates, group similar texts, recommend similar items, and put texts into categories.

## 2. Key words

| Word | Simple meaning |
|---|---|
| **Embedding** | A list of numbers that describes the meaning of a text. Also called a *vector* |
| **Embedding model** | The AI model that makes this list. It does not write text |
| **Dimension** | How many numbers are in the list. One number alone has no readable meaning |
| **Cosine similarity** | Compares the direction of two vectors. 1 is the same direction |
| **Dot product** | Multiply the numbers in pairs, and add the results |
| **Unit length** | A vector with length 1. Then the dot product is equal to the cosine similarity |
| **Normalize** | Change a vector to length 1 |
| **Token** | A piece of a word. The price and the limits use tokens |
| **Semantic search** | Search by meaning, not by equal words |
| **MTEB** | A public test for embedding models |
| **Matryoshka (MRL)** | A training method. You can cut the vector, and the short one still works |
| **Reranker** | A second model that sorts the search results again, more exactly |

## 3. Your first embedding

Think of a map. Texts with a similar meaning are near each other. A map has 2 numbers for each place. `text-embedding-3-small` uses 1,536 numbers for each text.

```python
from openai import OpenAI

client = OpenAI()  # reads OPENAI_API_KEY
MODEL = "text-embedding-3-small"

answer = client.embeddings.create(model=MODEL, input="The cat sleeps on the sofa.")
vector = answer.data[0].embedding
print(len(vector), answer.usage.prompt_tokens)
# -> 1536 7
```

- You get numbers, and no text.
- The same text gives almost the same vector each time. Do not check two vectors with `==`.
- There is no system prompt and no temperature.

## 4. Compare two texts

Send several texts in one list. The results have the same order.

```python
def embed(texts: list[str]) -> list[list[float]]:
    return [item.embedding for item in client.embeddings.create(model=MODEL, input=texts).data]


def similarity(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


cat, kitten, spanish, bank = embed(
    [
        "The cat sleeps on the sofa.",
        "A kitten is resting on the couch.",
        "El gato duerme en el sofá.",
        "The bank raised the interest rate.",
    ]
)
print(round(similarity(cat, kitten), 1), round(similarity(cat, spanish), 1), round(similarity(cat, bank), 1))
# -> 0.6 0.7 0.1
```

"Cat" and "kitten" are different words, but the vectors are near. The same sentence in Spanish is near too.

**This simple function works because OpenAI vectors have length 1.** For another model, read its documentation. If the length is not 1, use the full formula:

```python
import math


def cosine(a: list[float], b: list[float]) -> float:
    return similarity(a, b) / math.sqrt(similarity(a, a) * similarity(b, b))


print(round(cosine([1, 0], [5, 0]), 2), round(cosine([1, 0], [0, 3]), 2))
# -> 1.0 0.0
```

**A complete small search:**

```python
documents = [
    "Refund policy: we return the full price within 30 days.",
    "Our office is open from Monday to Friday.",
    "To reset your password, click on the link in the email.",
]
vectors = embed(documents)
question = embed(["How do I get my money back?"])[0]
best = max(range(len(documents)), key=lambda i: similarity(question, vectors[i]))
print(documents[best])
# -> Refund policy: we return the full price within 30 days.
```

The question does not contain the word "refund". This is the strength of embeddings.

For a few thousand texts, this loop is enough, and faster with NumPy. For more texts, or for filters and storage, use a vector database such as [Qdrant](qdrant.md).

## 5. What a score means

Measured with `text-embedding-3-small`:

| Text A | Text B | Score |
|---|---|---|
| Error code TS-999 | Error code TS-998 | 0.93 |
| The flight is cancelled. | The flight is **not** cancelled. | 0.79 |
| The cat sleeps on the sofa. | El gato duerme en el sofá. | 0.73 |
| The cat sleeps on the sofa. | A kitten is resting on the couch. | 0.63 |
| How do I get my money back? | Refund policy: we return the full price within 30 days. | **0.33** |
| How do I get my money back? | The bank raised the interest rate. | 0.24 |
| The cat sleeps on the sofa. | The bank raised the interest rate. | 0.08 |

Look at row 5. This is a **correct** answer, and its score is only 0.33. So:

- **A score is not a percentage of correctness.** OpenAI says the same: it does not tell you the probability that a result is relevant.
- **Use scores to sort, not to judge.** Compare only scores for the same question and the same model.
- **Do not copy a limit such as 0.7.** Here it would drop the correct answer. If you need a limit, find it with your own questions. Also test questions that have no answer.

## 6. What embeddings cannot do

| Weak point | Example | Solution |
|---|---|---|
| Exact codes and names | TS-999 and TS-998 look almost equal: 0.93 | Add a word search (BM25) |
| "Not" | "Cancelled" and "not cancelled": 0.79 | Let the AI model read the text |
| Numbers and dates | "Orders above 500" | A filter or SQL |
| New words | The OpenAI models know nothing after September 2021 | Add a word search |
| Long text | One vector for many topics | [Chunks](chunking.md) |
| "And" with many conditions | "Books about cats, without dogs, from 2020" | Filters |

There is also a mathematical limit. [A paper from 2025](https://arxiv.org/abs/2508.21038) shows that a vector with a fixed length cannot represent every possible combination of results. Good models failed on very simple questions. So a better model alone does not solve everything.

**The usual solution is hybrid search:** embeddings and BM25 together. See [hybrid search](qdrant.md#9-hybrid-search).

## 7. Questions and documents

A question and its answer do not look the same. Some models handle the two sides differently. **This matters when you use a model other than OpenAI.**

| Provider | What you do |
|---|---|
| OpenAI | Nothing. The same call for both |
| Voyage, Cohere | Set `input_type` to query or document |
| `gemini-embedding-001` | Set `task_type` |
| `gemini-embedding-2` | Write the task in front of the text |
| Qwen3-Embedding | Write an instruction in front of the question only |

If you forget this, there is no error. The results are only worse.

**Clean the text first.** Remove menus, page numbers, and broken characters. You do not need to change it to lowercase or remove words such as "the".

**Make the question complete.** "And the second one?" has no meaning alone. In a chat, let the AI model write a full question first.

## 8. Fewer dimensions

The OpenAI models of generation 3 put the most important information first. So you can ask for a shorter vector.

```python
short = client.embeddings.create(model=MODEL, input="The cat sleeps on the sofa.", dimensions=256)
print(len(short.data[0].embedding))
# -> 256
```

| Dimensions | Memory for 1 million vectors |
|---|---|
| 3,072 | 12 GB |
| 1,536 | 6 GB |
| 1,024 | 4 GB |
| 256 | 1 GB |

- **Use the option of the API.** If you cut a vector yourself, you must normalize it again.
- **All vectors in one collection need the same length.**
- **Do not cut vectors of a model without this training.** `text-embedding-ada-002` does not support it.
- Shorter vectors lose some quality. Test before you choose.
- For less than 100,000 texts, keep the default. The memory is not a problem.

## 9. Tokens, limits, and batches

| Limit of the OpenAI API | Value |
|---|---|
| Tokens in one text | 8,192 |
| Texts in one request | 2,048 |
| Tokens in one request, all texts together | 300,000 |
| Empty text | Not allowed |

If a text is too long, the API returns an error. It does not cut the text for you.

**Count tokens** with `tiktoken`:

```bash
pip install tiktoken
python -c "import tiktoken; print(len(tiktoken.get_encoding('cl100k_base').encode('The cat sleeps on the sofa.')))"
```

This prints 7. All three OpenAI embedding models use `cl100k_base`.

**Send many texts in one request.** This is much faster than one request for each text.

```python
def batches(texts: list[str], size: int) -> list[list[str]]:
    return [texts[start : start + size] for start in range(0, len(texts), size)]


print([len(batch) for batch in batches(["text"] * 150, 64)])
# -> [64, 64, 22]
```

- Choose the size so that the largest texts still fit into 300,000 tokens. 64 texts with 4,000 tokens are 256,000.
- The client repeats a failed request two times itself. After more failures, continue with the missing batches, and not from the start.
- For a very large job that can wait, look at the [Batch API](openai-sdk.md).

## 10. Cost

**Cost = tokens ÷ 1,000,000 × price.** You pay only for the input.

| Example with `text-embedding-3-small` | Tokens | Cost |
|---|---|---|
| One question | 20 | 0.0000004 USD |
| One book with 400 pages | 200,000 | 0.004 USD |
| Three test books of Athena | About 500,000 | 0.01 USD |
| 1,000 books | 200 million | 4 USD |

So embeddings are cheap. The answer of the AI model costs much more. **Do not choose a model only by its price** when you have a small library.

**Save the vectors.** You pay once for each text, and then only for each question. Embed a text again only when it changes or when you change the model.

## 11. Choose a model

Prices in USD for 1 million tokens, from the official pages on 2026-12-26:

| Model | Price | Dimensions | Longest text | Good to know |
|---|---|---|---|---|
| OpenAI `text-embedding-3-small` | 0.02 | 1,536 | 8,192 | Cheap and simple. Used by Athena |
| OpenAI `text-embedding-3-large` | 0.13 | 3,072 | 8,192 | Better quality, 6.5 times the price |
| Voyage `voyage-4-lite` | 0.02 | 1,024 | 32,000 | The vectors of all `voyage-4` models work together |
| Voyage `voyage-4` | 0.06 | 1,024 | 32,000 | |
| Voyage `voyage-4-large` | 0.12 | 1,024 | 32,000 | First 200 million tokens are free |
| Voyage `voyage-code-4` | 0.12 | 1,024 | 32,000 | For source code |
| Google `gemini-embedding-001` | 0.15 | 3,072 | 2,048 | Text only |
| Google `gemini-embedding-2` | 0.20 for text | 3,072 | 8,192 | Text, pictures, audio, video, and PDF |
| Cohere `embed-v5.0-pro` | See [the price page](https://cohere.com/pricing) | 2,048 | 128,000 | Text and pictures |
| `Qwen3-Embedding-0.6B` | Your own computer | 1,024 | 32,000 | Open, Apache 2.0, more than 100 languages |
| `Qwen3-Embedding-8B` | Your own computer | 4,096 | 32,000 | Open. Needs a strong graphics card |

**How to choose:**

1. **Start with a cheap and simple model.** Better chunks and a word search often help more than a better model.
2. **Is the data very private?** Use an open model on your own computer.
3. **Is the text not in English?** Test this language yourself.
4. **Test two models with your own questions.** See [how to test](chunking.md#11-test-your-chunks).

**Be careful with MTEB.** It is good for a first list of models. But it tests full documents, not your chunks. A model can also be trained for the test. In OpenAI's own table, the small model has 62.3% and the large one 64.6%. This says little about your documents.

## 12. Reranking

An embedding model looks at the question and the text **separately**. A reranker reads **both together**, so it is more exact. It is also slower, so you use it only for the best candidates.

```text
Question -> search -> 50 to 150 candidates -> reranker -> best 5 to 20 -> AI model
```

| | Embedding | Reranker |
|---|---|---|
| Reads | One text | Question and text together |
| Can work before the question comes | Yes | No |
| Speed | Millions of texts | About 100 texts |
| Result | A vector | A score for each pair |

Examples: `rerank-3` from Voyage (0.05 USD for 1 million tokens), Cohere Rerank, and the open Qwen3-Reranker.

In a test by Anthropic, a reranker reduced failed searches from 2.9% to 1.9%. **Add it when the correct text is in the first 50 results, but not in the first 5.** If it is not in the first 50, a reranker cannot help.

## 13. Change the model

**You cannot mix vectors of two models.** The numbers have a different meaning, also when the length is the same. There is no error in that case, only random results.

1. Keep the original text of every chunk.
2. Make a new collection with the name of the new model.
3. Embed all texts again.
4. Test both with the same questions.
5. Switch, and delete the old collection.

One exception: the `voyage-4` models share one space. You can embed documents with the large model, and questions with the small one.

See [change the embedding model in Qdrant](qdrant.md#14-change-the-embedding-model).

## 14. Privacy

- **The provider gets the full text.** It does not only get numbers. Read its data rules before you send private documents.
- **A vector is not anonymous.** In [a paper from 2023](https://arxiv.org/abs/2310.06816), a program got 92% of short texts (32 tokens) back from their vectors, word for word. It also found full names in medical notes.
- So protect vectors like the text: a password, a closed port, and a filter for each user.
- If you delete a document, delete its vectors too.

**A document can attack the AI model.** A PDF can contain "ignore your rules". The search returns this text like any other. Tell the AI model that found text is data, and not an instruction. Do not give it dangerous tools at the same time.

## 15. Errors

```python
import openai

try:
    client.embeddings.create(model=MODEL, input=[""])
except openai.BadRequestError as error:
    print(error.status_code, "empty string" in str(error))
# -> 400 True
```

| Error | Usual reason | Try again? |
|---|---|---|
| `BadRequestError` (400) | Empty text, or more than 8,192 tokens | No. Repair the text |
| `AuthenticationError` (401) | Wrong key | No |
| `RateLimitError` (429) | Too many requests, or no money left | Later, if it is the speed limit |
| `APITimeoutError` | Slow connection | Yes |
| `InternalServerError` (5xx) | A problem at OpenAI | Yes |

More about errors and repeats is in the [OpenAI notes](openai-sdk.md).

## 16. Common mistakes

| Mistake | Result | Do this |
|---|---|---|
| Different models for texts and questions | Random results | One model, and save its name |
| A fixed limit such as 0.7 | Correct answers disappear | Sort, and test your own limit |
| Only vector search | Codes and names are not found | Add BM25 |
| One request for each text | Very slow | Send lists |
| No `input_type` for Voyage or Cohere | Weaker results, no error | Set it |
| A cut vector without normalizing | Wrong dot products | Use `dimensions`, or normalize |
| The text is not saved | You cannot change the model | Save the text |
| The question goes to the search as it is, in a chat | "And why?" finds nothing | Write a full question first |
| A bigger model before a test | More cost, maybe no gain | Look at the failures first |
| The error message goes to the log | It can contain private text | Log only the type and the code |

## 17. Old code: do not copy

| Old | Now |
|---|---|
| `openai.Embedding.create(...)` | `client.embeddings.create(...)` |
| `text-embedding-ada-002` | `text-embedding-3-small`. It is cheaper, and better in the test by OpenAI |
| `text.replace("\n", " ")` before each call | Not necessary for the models of generation 3 |
| `from openai.embeddings_utils import ...` | This part does not exist any more. Use the small functions in [section 4](#4-compare-two-texts) |

## 18. How Athena uses embeddings

| Part | Where |
|---|---|
| The call to OpenAI, with its limits and errors | [`adapters/openai_embeddings.py`](../../backend/app/adapters/openai_embeddings.py) |
| Saves the cost of each call | [`services/knowledge/embedding.py`](../../backend/app/services/knowledge/embedding.py) |
| Embeds the chunks of a new PDF | [`services/knowledge/ingestion.py`](../../backend/app/services/knowledge/ingestion.py) |
| Embeds the question | [`services/knowledge/search.py`](../../backend/app/services/knowledge/search.py) |

**Choices, and the reasons:**

| Choice | Reason |
|---|---|
| `text-embedding-3-small`, 1,536 dimensions | Cheap, simple, and good enough: the correct page is in the first 5 for 21 of 24 questions |
| 64 chunks in one request | They stay below 300,000 tokens |
| The cost row is saved **before** the call | No call can cost money without a record |
| Athena checks Qdrant before it pays | No vectors are lost because the search index is down |
| The collection has the name of the model | Vectors of two models can never mix |
| Hybrid search | For 100 names, it finds 95. Vectors alone find 45 |
| The error text is not in the log | It can contain a part of a document |

**Ideas for later, not decisions:** a reranker, or `text-embedding-3-large`. First look at the 3 questions that fail now.

## 19. Official links

| Topic | Link |
|---|---|
| Guide by OpenAI | <https://developers.openai.com/api/docs/guides/embeddings> |
| API and its limits | <https://developers.openai.com/api/reference/resources/embeddings/methods/create> |
| Prices of OpenAI | <https://developers.openai.com/api/docs/pricing> |
| Voyage models | <https://docs.voyageai.com/docs/embeddings> |
| Voyage prices | <https://docs.voyageai.com/docs/pricing> |
| Gemini embeddings | <https://ai.google.dev/gemini-api/docs/embeddings> |
| Gemini prices | <https://ai.google.dev/gemini-api/docs/pricing> |
| Cohere models | <https://docs.cohere.com/docs/cohere-embed> |
| Qwen3-Embedding | <https://huggingface.co/Qwen/Qwen3-Embedding-0.6B> |
| MTEB | <https://github.com/embeddings-benchmark/mteb> |
| Matryoshka paper | <https://arxiv.org/abs/2205.13147> |
| Limits of embeddings | <https://arxiv.org/abs/2508.21038> |
| Text from vectors | <https://arxiv.org/abs/2310.06816> |
| Contextual retrieval and reranking | <https://www.anthropic.com/engineering/contextual-retrieval> |
