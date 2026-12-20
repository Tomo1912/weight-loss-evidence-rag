"""Phase 3: turn every chunk into an embedding vector and store it in Chroma.

Run:  python src/embed_and_store.py            # all chunks
      python src/embed_and_store.py --limit 50 # small test on the first 50 chunks
Result: data/chroma/ (a persistent vector database)
Safe to re-run: chunks that are already stored are skipped.
"""
import argparse
import json

import chromadb
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

import config


def load_chunks(limit=None):
    chunks = []
    with config.CHUNKS_FILE.open(encoding="utf-8") as f:
        for line in f:
            chunks.append(json.loads(line))
            if limit and len(chunks) >= limit:
                break
    return chunks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="only use the first N chunks (test)")
    args = parser.parse_args()

    chunks = load_chunks(args.limit)
    client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
    # cosine distance is the right measure for bge embeddings
    collection = client.get_or_create_collection(
        config.CHROMA_COLLECTION, metadata={"hnsw:space": "cosine"}
    )

    done = set(collection.get(include=[])["ids"])
    todo = [c for c in chunks if c["chunk_id"] not in done]
    print(f"{len(chunks)} chunks, {len(done)} already stored, {len(todo)} to do.")
    if not todo:
        print(f"Nothing to do. Collection has {collection.count()} chunks.")
        return

    print(f"Loading model {config.EMBEDDING_MODEL} (first run downloads it)...")
    model = SentenceTransformer(config.EMBEDDING_MODEL)

    for i in tqdm(range(0, len(todo), config.EMBED_BATCH_SIZE), desc="Embedding"):
        batch = todo[i:i + config.EMBED_BATCH_SIZE]
        vectors = model.encode(
            [c["text"] for c in batch], normalize_embeddings=True, show_progress_bar=False
        )
        collection.add(
            ids=[c["chunk_id"] for c in batch],
            embeddings=vectors.tolist(),
            documents=[c["text"] for c in batch],
            metadatas=[{
                "pmcid": c["pmcid"], "title": c["title"], "section": c["section"],
                "year": int(c["year"]) if c["year"] else 0,
                "journal": c["journal"] or "", "doi": c["doi"] or "", "url": c["url"],
            } for c in batch],
        )
    print(f"\nDone. Collection '{config.CHROMA_COLLECTION}' has {collection.count()} chunks -> {config.CHROMA_DIR}")


if __name__ == "__main__":
    main()
