# Qdrant: learning notes

How to store vectors in Qdrant, how to search them, and which settings matter.

**Checked on 2026-12-26** against the official docs and the versions in Athena: Qdrant server 1.20.4 and `qdrant-client` 1.20.1. All Python examples were run on a real server. They build on each other, so run them from top to bottom.

**Newer version:** Qdrant 1.21.0 came out on 2026-12-21. The official docs already describe it. This note marks such parts with **1.21**, because Athena does not have them yet.

**How to use this note:** start with [section 1](#1-which-part-do-i-need) to find the right part. Then read only that section. If vectors are new to you, read the [embeddings notes](embeddings.md) first.

## Contents

1. [Which part do I need?](#1-which-part-do-i-need)
2. [Key words](#2-key-words)
3. [Start Qdrant and connect](#3-start-qdrant-and-connect)
4. [Collections](#4-collections)
5. [Points: save data](#5-points-save-data)
6. [Search by meaning](#6-search-by-meaning)
7. [Filters](#7-filters)
8. [Search by words: BM25](#8-search-by-words-bm25)
9. [Hybrid search](#9-hybrid-search)
10. [Read, change, delete](#10-read-change-delete)
11. [Several users in one collection](#11-several-users-in-one-collection)
12. [How the fast search works](#12-how-the-fast-search-works)
13. [Memory and compression](#13-memory-and-compression)
14. [Change the embedding model](#14-change-the-embedding-model)
15. [Backups and updates](#15-backups-and-updates)
16. [Security](#16-security)
17. [Errors](#17-errors)
18. [Tests](#18-tests)
19. [Common mistakes](#19-common-mistakes)
20. [Old code: do not copy](#20-old-code-do-not-copy)
21. [How Athena uses Qdrant](#21-how-athena-uses-qdrant)
22. [Official links](#22-official-links)

---

## 1. Which part do I need?

| I want to... | Use | Section |
|---|---|---|
| Make a place for vectors | `create_collection` | [4](#4-collections) |
| Save or replace vectors | `upsert` | [5](#5-points-save-data) |
| Find text with a similar meaning | `query_points(query=vector)` | [6](#6-search-by-meaning) |
| Search only some of the data | `Filter` and a payload index | [7](#7-filters) |
| Find an exact name or code | `TextQuery` on a text index | [8](#8-search-by-words-bm25) |
| Do both, and join the results | `Prefetch` and `RrfQuery` | [9](#9-hybrid-search) |
| Count, list, or delete points | `count`, `scroll`, `delete` | [10](#10-read-change-delete) |
| Keep the data of users apart | A `user_id` filter in every search | [11](#11-several-users-in-one-collection) |
| Use less memory | Memory tiers and quantization | [13](#13-memory-and-compression) |
| Use another embedding model | A new collection | [14](#14-change-the-embedding-model) |
| Save a backup | Snapshots, or rebuild from your database | [15](#15-backups-and-updates) |

## 2. Key words

| Word | Simple meaning |
|---|---|
| **Vector** | A list of numbers that describes the meaning of a text. An embedding model makes it |
| **Dimension** | How many numbers are in one vector, for example 1,536 |
| **Collection** | A named group of points, similar to a table |
| **Point** | One saved item: an ID, a vector, and a payload. Similar to a row |
| **Payload** | JSON data next to the vector, for example the text and the user ID |
| **Distance** | The rule that compares two vectors, for example cosine |
| **Score** | How well a point matches. Cosine and BM25 scores have different scales |
| **Payload index** | A helper structure that makes a filter on one field fast |
| **HNSW** | The graph that finds near vectors quickly, without a look at each one |
| **ANN** | Approximate nearest neighbours: a fast search that can miss a few results |
| **BM25** | A classic score for word search. Rare words count more |
| **Hybrid search** | Search by meaning and by words, with one joined result |
| **RRF** | Reciprocal Rank Fusion: joins result lists by position, not by score |
| **Segment** | An internal part of a collection. Qdrant builds and joins them itself |
| **Quantization** | A smaller, less exact copy of the vectors |
| **Sparse vector** | A vector with almost only zeros. One number for each word |

## 3. Start Qdrant and connect

```bash
docker run --rm -p 127.0.0.1:6399:6333 \
  -e QDRANT__SERVICE__API_KEY=learn-only \
  -e QDRANT__TELEMETRY_DISABLED=true \
  qdrant/qdrant:v1.20.4-unprivileged
```

This example keeps nothing after a stop. For real data, add a volume: `-v qdrant-data:/qdrant/storage`.

| Port | For |
|---|---|
| 6333 | REST and the web page at `/dashboard` |
| 6334 | gRPC, a faster protocol. Use it with `prefer_grpc=True` |

The example uses port 6399 on your computer, so it does not disturb another Qdrant.

```python
from qdrant_client import QdrantClient, models

client = QdrantClient(url="http://localhost:6399", api_key="learn-only", timeout=30)
print(client.get_collections().collections)
# -> []
```

- The client warns about an API key without HTTPS. This is fine on one computer. It is not fine over a network.
- There is also an `AsyncQdrantClient` with the same methods, for `async` code.

## 4. Collections

A collection needs two facts: the length of the vectors, and how to compare them.

```python
client.create_collection(
    "library",
    vectors_config=models.VectorParams(size=3, distance=models.Distance.COSINE),
)
print(client.collection_exists("library"))
# -> True
```

Real vectors have hundreds of numbers. The examples here use 3, so you can read them.

| Distance | Use it when |
|---|---|
| `COSINE` | The normal choice for text. Only the direction counts |
| `DOT` | The model documentation asks for it, or the length of the vector has a meaning |
| `EUCLID`, `MANHATTAN` | The model documentation asks for it |

- With `COSINE`, Qdrant changes each vector to length 1 when you save it. If you read the vector back, the numbers can be different from yours.
- **You cannot change `size` or `distance` later.** Make a new collection.
- Use **one collection for all users**, and a filter for each user. Many collections cost memory. See [section 11](#11-several-users-in-one-collection).

## 5. Points: save data

First make the payload indexes, and then save the data. Qdrant adds helper links for a filter only while it builds the vector index, so a late payload index does not get them.

```python
client.create_payload_index("library", "user_id", models.PayloadSchemaType.INTEGER, wait=True)

rows = [
    (1, [0.9, 0.1, 0.0], 1, 2020, "Cats sleep most of the day"),
    (2, [0.8, 0.2, 0.1], 1, 2024, "A kitten needs warm food"),
    (3, [0.0, 0.1, 0.9], 1, 2023, "Error TS-999 means that the disk is full"),
    (4, [0.9, 0.1, 0.05], 2, 2022, "My private cat diary"),
]
result = client.upsert(
    "library",
    [
        models.PointStruct(id=id, vector=vector, payload={"user_id": user, "year": year, "text": text})
        for id, vector, user, year, text in rows
    ],
    wait=True,
)
print(result.status.value)
# -> completed
```

- **Upsert** means "update or insert". The same ID replaces the old point. So you can safely repeat a failed upload.
- **An ID** is a whole number from 0, or a UUID. Other strings are not allowed. Use the ID from your own database, so you can find the row again.
- **`wait=True`** returns when the data can be searched. Without it, Qdrant has saved the request but not applied it yet.
- **Many points:** send 64 to 256 in one request. `client.upload_points(..., batch_size=256)` does this for you.
- **The payload** can have text, numbers, `true` or `false`, dates, lists, and objects.

## 6. Search by meaning

You search with a vector, not with text. Use **the same embedding model** for the question and for the saved texts.

```python
question = [1.0, 0.0, 0.0]  # in real code, the embedding of "What do cats do?"
found = client.query_points("library", query=question, limit=2, with_payload=["text"])
for point in found.points:
    print(point.id, round(point.score, 2), point.payload["text"])
# -> 1 0.99 Cats sleep most of the day
# -> 4 0.99 My private cat diary
```

Point 4 belongs to another user. The next section solves this.

| Option | Meaning |
|---|---|
| `limit` | How many results at most |
| `with_payload` | `True`, `False`, or a list of fields. Ask only for what you need |
| `with_vectors` | Return the vectors too. Off by default |
| `score_threshold` | Drop weaker results. Test the value first: there is no good value for all models |
| `offset` | Skip results, for a second page |
| `query=5` | Use the saved vector of point 5 as the question: "more like this" |

**A vector search always finds something.** It returns the nearest points, also when no point is a good answer. Your code or the AI model must be able to say "I found nothing useful".

## 7. Filters

A filter is a hard rule. A point that does not match is never in the result.

```python
def only(user_id: int) -> models.Filter:
    return models.Filter(
        must=[models.FieldCondition(key="user_id", match=models.MatchValue(value=user_id))]
    )


found = client.query_points("library", query=question, query_filter=only(1), limit=2)
print([point.id for point in found.points])
# -> [1, 2]
```

| Part | Meaning |
|---|---|
| `must` | All conditions are true (AND) |
| `should` | One or more conditions are true (OR) |
| `must_not` | No condition is true (NOT) |

| Condition | Example |
|---|---|
| Equal | `match=MatchValue(value="pdf")` |
| One of several | `match=MatchAny(any=["pdf", "docx"])` |
| None of several | `match=MatchExcept(**{"except": ["draft"]})` |
| Number range | `range=Range(gte=2023)` |
| Date range | `range=DatetimeRange(gte="2026-01-01T00:00:00Z")` |
| Contains words | `match=MatchText(text="disk full")` |
| These IDs | `HasIdCondition(has_id=[1, 2])` |

```python
recent = models.Filter(
    must=[models.FieldCondition(key="year", range=models.Range(gte=2023))],
    must_not=[models.HasIdCondition(has_id=[3])],
)
print([point.id for point in client.query_points("library", query=question, query_filter=recent).points])
# -> [2]
```

**Make an index for each field that you filter on.** The filter also works without one, but it is slow on a large collection. Index types are `keyword`, `integer`, `float`, `bool`, `datetime`, `uuid`, `geo`, and `text`. Do not index the other fields, because an index uses memory.

Qdrant applies the filter **during** the search. So you get `limit` results if enough points match. If you filter in Python after the search, you can lose all of them.

## 8. Search by words: BM25

Vectors are weak with exact names, codes, and rare words. BM25 is strong there. Since version 1.20, Qdrant can calculate BM25 itself from the text in the payload. You need no extra model.

```python
client.create_payload_index(
    "library",
    "text",
    models.TextIndexParams(type=models.TextIndexType.TEXT, tokenizer=models.TokenizerType.WORD, scoring=True),
    wait=True,
)
found = client.query_points("library", query=models.TextQuery(text="TS-999"), using="text")
print([point.id for point in found.points])
# -> [3]
```

- `scoring=True` turns on BM25. Without it, the index can only filter.
- `using` is the name of the **payload field**.
- A point needs **one** of the words, not all of them. More and rarer words give a better score.
- A BM25 score has no fixed maximum. You cannot compare it with a cosine score.

**A tokenizer** splits the text into words. It decides what you can find:

| Tokenizer | `get_user_name` becomes | Use for |
|---|---|---|
| `WORD` (default) | `get`, `user`, `name` | Normal text |
| `WHITESPACE` | `get_user_name` | Codes where every sign counts |
| `CODE` (since 1.20) | `get`, `user`, `name` | Source code and technical books. It also splits `getUserName` |
| `MULTILINGUAL` | Depends on the language | Languages without spaces, such as Japanese |
| `PREFIX` | `g`, `ge`, `get`, ... | Search while the user types. It uses much memory |

Other options:

| Option | Effect | Default |
|---|---|---|
| `lowercase` | `Cat` finds `cat` | On |
| `stemmer` | `running` finds `run`. One language only | Off |
| `stopwords` | Ignore words such as "the" | Off |
| `ascii_folding` | `cafe` finds `café` | Off |
| `phrase_matching` | Allows a filter for an exact phrase | Off |

For normal text in one language, the docs recommend a stemmer and stopwords. For code and names, leave them off.

**The other way: sparse vectors.** Before 1.20, BM25 needed a sparse vector for each text. This still works. You also need sparse vectors for learned models such as SPLADE, which can add related words.

## 9. Hybrid search

Hybrid search runs both searches, and joins the two lists.

```python
def hybrid(vector: list[float], words: str, user_id: int, fusion: models.Rrf) -> list[tuple[int, float]]:
    found = client.query_points(
        "library",
        prefetch=[
            models.Prefetch(query=vector, filter=only(user_id), limit=20),
            models.Prefetch(
                query=models.TextQuery(text=words), using="text", filter=only(user_id), limit=20
            ),
        ],
        query=models.RrfQuery(rrf=fusion),
        limit=3,
    )
    return [(point.id, round(point.score, 2)) for point in found.points]


print(hybrid(question, "kitten food", 1, models.Rrf()))
# -> [(2, 0.83), (1, 0.5), (3, 0.25)]
```

**How RRF calculates this.** Each list gives a point `1 / (k + position)`. The first position is 0, and `k` is 2 in Qdrant.

| Point | In the vector list | In the word list | Sum |
|---|---|---|---|
| 2 | Position 1: 1/3 | Position 0: 1/2 | **0.83** |
| 1 | Position 0: 1/2 | Not found | **0.50** |
| 3 | Position 2: 1/4 | Not found | **0.25** |

Point 2 wins because both searches like it.

- **Put the filter in every `Prefetch`.** Otherwise the points of other users can fill the 20 places.
- **The prefetch `limit` must be larger** than the final `limit`. It decides how many points can compete.
- **An RRF score is not a quality.** 0.83 does not mean "83% correct". A bad result can also have a high RRF score, because only the position counts.
- **Weights:** `models.Rrf(weights=[1.0, 3.0])` trusts the second search more. The order is the order of the prefetches.
- **`k`:** a larger `k` makes the first positions less special. The original paper uses 60. Qdrant uses 2 if you do not set it.

| Fusion | Use when |
|---|---|
| **RRF** | The safe default |
| **RRF with weights** | You have test questions, and you measured that the weights help |
| **DBSF** (`FusionQuery(fusion=Fusion.DBSF)`) | You trust the scores of both searches. It uses scores, not positions |

Do not add the two raw scores, such as `0.7 * cosine + 0.3 * bm25`. They have different scales, so one search always wins.

**More stages.** A prefetch can also find 100 cheap candidates, and the main query can sort them again with a better vector. Reranking with a separate model happens outside Qdrant. See [reranking](embeddings.md#12-reranking).

## 10. Read, change, delete

```python
print(client.count("library", count_filter=only(1)).count)
# -> 3

points, next_id = client.scroll("library", limit=2, with_payload=False)
print([point.id for point in points], next_id)
# -> [1, 2] 3

client.set_payload("library", {"year": 2025}, points=[1], wait=True)
print(client.retrieve("library", [1])[0].payload["year"])
# -> 2025

client.delete("library", points_selector=only(2), wait=True)
print(client.count("library").count)
# -> 3
```

| Method | Use |
|---|---|
| `count` | An exact number. `points_count` in `get_collection` is only an estimate |
| `scroll` | Read all points, page by page. Give `next_id` as `offset` for the next page |
| `retrieve` | Read points by ID |
| `set_payload` | Change some fields and keep the others |
| `overwrite_payload` | Replace the full payload |
| `delete` | Delete by ID or by filter |

A deleted point disappears from the results immediately. Qdrant frees the space later.

## 11. Several users in one collection

| Way | Good for | Cost |
|---|---|---|
| One collection, filter by user | Almost every app | Low |
| One shard for each user | A few very large users | More resources |
| One collection for each user | A few users with a strict separation | Every collection costs memory |

**The filter is a security rule.** One search without it shows the data of other users. So:

- Put the filter in one function that all searches use, and make the user a required argument.
- Take the user from the login. Never take it from the request body or from an AI model.
- Check the owner again when you load the text from your main database.
- **1.21** can enforce it: the strict mode option `require_tenant_filter` rejects a read without the filter.

For many users, an index can mark the user field:

```python
client.create_payload_index(
    "library",
    "tenant",
    models.KeywordIndexParams(type=models.KeywordIndexType.KEYWORD, is_tenant=True),
    wait=True,
)
```

Qdrant then stores the points of one user together, and reads them faster. This works only for `keyword` and `uuid` fields, not for whole numbers.

**BM25 and users:** the score uses word counts from **all** points, also from other users. The filter still hides their text. Only the order can change a little.

## 12. How the fast search works

**Full scan:** compare the question with every vector. This is exact, and fast for a small collection.

**HNSW:** a graph where each point has links to its neighbours. The search jumps from point to point toward the question. It checks only a small part, so it can miss a result.

Qdrant chooses for you:

| Situation | What Qdrant does |
|---|---|
| A segment has less than about 10,000 KB of vectors | Full scan. It does not build a graph |
| The filter leaves only a few points | It reads these points with the payload index, and compares them all |
| Many points match | HNSW with the filter inside the search |

10,000 KB is about 1,700 vectors with 1,536 dimensions. A test with 786 such vectors gave `indexed_vectors_count = 0` and exact results. **This is not an error.**

| Setting | Default | A higher value |
|---|---|---|
| `m` | 16 | More links: better results, more memory |
| `ef_construct` | 100 | Better graph, slower to build |
| `hnsw_ef` (for each search) | Same as `ef_construct` | Better results, slower search |

**Do not change these first.** To check if HNSW is your problem, run the same question with an exact search:

```python
exact = client.query_points(
    "library", query=question, limit=2, search_params=models.SearchParams(exact=True)
)
print([point.id for point in exact.points])
# -> [1, 2]
```

If the exact search is also bad, the problem is in the chunks, the embedding model, or the question. HNSW settings cannot repair that.

## 13. Memory and compression

**Memory for vectors = points × dimensions × 4 bytes.** The HNSW graph and the payload indexes need more on top.

| Points with 1,536 dimensions | Vectors only |
|---|---|
| 786 (three books) | 5 MB |
| 100,000 | 0.6 GB |
| 1,000,000 | 6 GB |

So a personal library needs no compression. When you have millions of points, use these in order:

**1. Memory tiers** (since 1.19). Each part of a collection can be:

| Tier | Meaning |
|---|---|
| `pinned` | Always in memory. Not possible for vectors and payloads |
| `cached` | Loaded at the start. The system can remove it when memory is low. The default for vectors |
| `cold` | On disk, and read when needed. The default for payloads |

**2. Quantization.** A small copy of each vector makes the first search. The exact vectors can sort the best results again. This second step is called *rescoring*.

| Method | Smaller by | Use |
|---|---|---|
| **TurboQuant 4 bits** (since 1.18) | 8× | A good first choice |
| **TurboQuant 8 bits** (since 1.20) | 4× | When 4 bits lose too much |
| **Scalar** | 4× | With the Manhattan distance |
| **Binary** | 16× to 32× | Very fast, but only for large vectors. Always rescore |
| **Product** | Up to 64× | Only when memory matters more than quality and speed |

```python
client.create_collection(
    "large",
    vectors_config=models.VectorParams(
        size=1536, distance=models.Distance.COSINE, memory=models.Memory.COLD
    ),
    quantization_config=models.TurboQuantization(
        turbo=models.TurboQuantQuantizationConfig(
            bits=models.TurboQuantBitSize.BITS4, memory=models.Memory.PINNED
        )
    ),
)
client.delete_collection("large")
```

**3. A smaller datatype.** `turbo16` (since 1.20) stores the vectors in half the space. In the tests by Qdrant, it had the same quality as the full size.

Quantization adds a second copy, so it saves **memory** but not disk space. Always compare the results with an exact search on your own data.

## 14. Change the embedding model

Vectors of two models cannot be compared, also when they have the same length. You must embed every text again.

**Way 1: a new collection.** This is simple, and you can go back.

1. Make a new collection with the new size.
2. Embed all texts again, and save them there.
3. Test the search.
4. Switch, and delete the old collection.

An **alias** is a second name for a collection. The app uses the alias, and the switch happens in one step:

```python
client.update_collection_aliases(
    [
        models.CreateAliasOperation(
            create_alias=models.CreateAlias(collection_name="library", alias_name="current")
        )
    ]
)
print(client.count("current").count)
# -> 3
```

**Way 2: a new named vector** (since 1.18). One point can have several vectors, each with a name. You can add a new one to an existing collection, fill it, and delete the old one.

Both ways need the original text. So **always keep the text**, either in the payload or in your main database.

## 15. Backups and updates

**Is Qdrant your only copy?** If not, you may need no backup of it. If the texts are in another database, you can build the collection again. This costs time and embedding calls. With a snapshot you pay nothing again.

```python
snapshot = client.create_snapshot("library")
print(snapshot.name.endswith(".snapshot"))
# -> True
client.delete_snapshot("library", snapshot.name)
```

- A snapshot has the data and settings of **one** collection. It has no aliases.
- Qdrant writes it on its own disk. Copy it to another place.
- You can restore it only on the same minor version or the next one: from 1.20 to 1.20 or 1.21.

**Update Qdrant:**

- Go one minor version at a time: 1.19, then 1.20, then 1.21. Use the newest patch of each.
- Update the server first, and then the Python client. Keep them within one minor version.
- Write the exact version in Docker. Do not use `latest`.
- Do not copy the storage folder while Qdrant runs.

## 16. Security

**A new Qdrant has no protection.** Everyone who can reach the port can read and delete everything.

| Do this | How |
|---|---|
| Set an API key | `QDRANT__SERVICE__API_KEY` |
| Close the port | In Docker Compose, use no `ports:`. Or bind it to `127.0.0.1` |
| Use HTTPS over a network | Without it, others can read the key |
| Do not run as root | The image with `-unprivileged` |
| Turn off usage statistics | `QDRANT__TELEMETRY_DISABLED=true` |
| Give a read-only key to a program that only searches | `QDRANT__SERVICE__READ_ONLY_API_KEY` |

- Never let a browser talk to Qdrant directly. Your backend must add the user filter.
- **Protect vectors like the text itself.** Research shows that a program can often rebuild the text from its vector. See [privacy](embeddings.md#14-privacy).

## 17. Errors

```python
from qdrant_client.http.exceptions import ApiException, UnexpectedResponse

try:
    client.upsert("library", [models.PointStruct(id=9, vector=[1.0, 2.0])])
except UnexpectedResponse as error:
    print(error.status_code, b"expected dim: 3, got 2" in error.content)
# -> 400 True
```

| Error | Meaning |
|---|---|
| `UnexpectedResponse` | Qdrant answered with an error. Look at `status_code` |
| `ResponseHandlingException` | No answer: Qdrant is down, or the time limit is over |
| `ApiException` | The parent of both |

| Status | Usual reason |
|---|---|
| 400 | Wrong vector length, or a text query without a text index |
| 401, 403 | The key is missing, wrong, or not allowed to do this |
| 404 | The collection does not exist |

## 18. Tests

`QdrantClient(":memory:")` runs inside Python, without a server.

```python
fake = QdrantClient(":memory:")
fake.create_collection("t", vectors_config=models.VectorParams(size=2, distance=models.Distance.COSINE))
fake.upsert("t", [models.PointStruct(id=1, vector=[1.0, 0.0])])
print(fake.query_points("t", query=[1.0, 0.0]).points[0].id)
# -> 1
```

This is good for learning and small tests. It is a separate program in Python, so it can behave differently from the server. Test important searches on the real server version.

**Test the quality too.** Write 20 or more real questions with the correct result. Count how often the correct result is in the first 5. Do this before and after each change. See [how to test chunks](chunking.md#11-test-your-chunks).

## 19. Common mistakes

| Mistake | Result | Do this |
|---|---|---|
| No user filter | Users see the data of others | One function with a required user |
| Filter only on one `Prefetch` | Bad or wrong results | The filter on each one |
| Payload index after the data | Slow search with a filter | Make the indexes first |
| No API key and an open port | Everyone can read and delete | A key, and no public port |
| Text is only in the vector | You cannot get it back | Save the text too |
| Another model for the question | Random results, and no error if the length is equal | The same model for both |
| A fixed score limit from a blog | Good results disappear | Measure your own limit |
| `score` of RRF shown as a percentage | It means nothing | Show the source instead |
| One collection for each user | High memory use | One collection and a filter |
| `indexed_vectors_count` is 0, so "it is broken" | Time lost | Normal for a small collection |

## 20. Old code: do not copy

| Old | Now |
|---|---|
| `client.search(...)` | `client.query_points(...)`. The old method does not exist any more |
| `client.recommend(...)` | `client.query_points(query=models.RecommendQuery(...))` |
| `client.add(...)`, `client.query(...)` | `upsert` and `query_points` |
| `client.recreate_collection(...)` | Check with `collection_exists`, then create. The old method deletes your data without a question |
| `on_disk=True` | `memory=models.Memory.COLD` |
| Sparse vectors only for BM25 | A text index with `scoring=True` |

Many examples on the internet use `client.search`. They are older than client version 1.20.

## 21. How Athena uses Qdrant

| Part | Where |
|---|---|
| Collection, indexes, save, delete, and search | [`adapters/search_index.py`](../../backend/app/adapters/search_index.py) |
| Checks the owner and loads the text | [`services/knowledge/search.py`](../../backend/app/services/knowledge/search.py) |
| Order of the steps after an upload | [`services/knowledge/ingestion.py`](../../backend/app/services/knowledge/ingestion.py) |
| The container | [`docker-compose.yml`](../../docker-compose.yml) |

**Choices, and the reasons:**

| Choice | Reason |
|---|---|
| PostgreSQL holds the real data, and Qdrant is only an index | Athena can build Qdrant again |
| The collection has the name of the embedding model | Vectors of two models can never mix |
| The point ID is the chunk ID from PostgreSQL | One number connects both, and a repeated upload makes no doubles |
| `with_payload=False` | Athena needs only the IDs. PostgreSQL checks the owner again |
| Hybrid search with RRF, 20 candidates each | For 100 names from the books, it finds 95. Vectors alone find 45 |
| The `CODE` tokenizer | The books contain names such as `select_related` |
| No HNSW or quantization settings | The test library has 786 points. A full scan is exact and fast |
| No weights | For 24 normal questions, hybrid finds 21 pages and vectors alone find 22. This is too small a difference to tune |
| No port in Docker, an API key, and no telemetry | Only Athena can reach Qdrant |
| `check_compatibility=False` | Athena can start when Qdrant is down |

**Ideas for later, not decisions:**

- Update to 1.21, for example for `with_prefetch_scores`. It shows which search found a point.
- `user_id` is a whole number, so it cannot use `is_tenant`. This matters only with many users.

## 22. Official links

| Topic | Link |
|---|---|
| What Qdrant is | <https://qdrant.tech/documentation/overview/> |
| Collections | <https://qdrant.tech/documentation/manage-data/collections/> |
| Points | <https://qdrant.tech/documentation/manage-data/points/> |
| Payload | <https://qdrant.tech/documentation/manage-data/payload/> |
| Indexes and tokenizers | <https://qdrant.tech/documentation/manage-data/indexing/> |
| Search | <https://qdrant.tech/documentation/search/search/> |
| Filters | <https://qdrant.tech/documentation/search/filtering/> |
| BM25 | <https://qdrant.tech/documentation/search/text-search/full-text-search/> |
| Hybrid search | <https://qdrant.tech/documentation/search/hybrid-queries/> |
| Several users | <https://qdrant.tech/documentation/manage-data/multitenancy/> |
| Quantization | <https://qdrant.tech/documentation/manage-data/quantization/> |
| Memory tiers | <https://qdrant.tech/documentation/ops-configuration/memory-tiers/> |
| Plan the size | <https://qdrant.tech/documentation/capacity-planning/> |
| Snapshots | <https://qdrant.tech/documentation/snapshots/> |
| Security | <https://qdrant.tech/documentation/security/> |
| Updates | <https://qdrant.tech/documentation/upgrades/> |
| What is new in 1.20 | <https://qdrant.tech/blog/qdrant-1.20.x/> |
| The paper about RRF | <https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf> |
