"""
Turn entity_summary.json into two files the TensorFlow Embedding Projector can load.

    pip install sentence-transformers
    python embed_entities.py entity_summary.json

Then open https://projector.tensorflow.org/ , click "Load" on the left,
choose vectors.tsv in step 1 and metadata.tsv in step 2.
Set "Label by" to entity and "Color by" to category.
"""
import csv
import json
import sys

from sentence_transformers import SentenceTransformer

src = sys.argv[1] if len(sys.argv) > 1 else "entity_summary.json"
entities = json.load(open(src, encoding="utf-8"))

# Small, fast, free model (384 numbers per entity). Downloads ~90 MB the first time.
model = SentenceTransformer("all-MiniLM-L6-v2")
vectors = model.encode([e["entity"] for e in entities], show_progress_bar=True)

# vectors.tsv: one row per entity, tab-separated numbers, no header
with open("vectors.tsv", "w", encoding="utf-8") as f:
    for v in vectors:
        f.write("\t".join(f"{x:.5f}" for x in v) + "\n")

# metadata.tsv: same order as vectors.tsv, with a header row
cols = ["entity", "category", "story_count", "first_mention", "last_mention"]
with open("metadata.tsv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\")
    w.writerow(cols)
    for e in entities:
        w.writerow([str(e[c]).replace("\t", " ") for c in cols])

print(f"Wrote {len(entities)} rows to vectors.tsv and metadata.tsv")
