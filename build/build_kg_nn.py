# -*- coding: utf-8 -*-
"""
build_kg_nn.py — Task 3 v0 spoke: KG + NN "Ask-my-CV" semantic search.

Reads knowledge-graph/cv-graph.json, featurizes every node into a dense vector
using a hashing-trick bag-of-features (word uni-grams + char 3-grams), weights
features by IDF learned over the ~88-node corpus, L2-normalizes, and writes a
small PUBLISHED artifact assets/kg/cv-embeddings.json that the client widget
(assets/kg/kg-search.js) loads to cosine-rank nodes against a free-text query.

HONESTY (verbatim spirit of the design doc §5):
  This graph has ~88 nodes / ~89 edges — a personal CV, not a corpus. On data
  this small the ranking signal is almost entirely lexical overlap that a
  classical IR featurizer already captures. v0 therefore ships a REAL, honest,
  reproducible IR baseline (hashing-trick features + IDF + cosine, per
  Weinberger et al. ICML 2009 / Salton & Buckley 1988 / Manning et al. 2008),
  NOT a large language model, and it does not claim semantic understanding.
  A node2vec/word2vec learned re-ranker (Grover & Leskovec 2016; Mikolov 2013)
  is a strictly-better v1 upgrade once the pipeline + UI are proven end-to-end.

Method:
  * Featurization: hashing trick (Weinberger et al., ICML 2009) — word uni-grams
    + char 3-grams hashed (FNV-1a 32-bit) into DIM buckets. No vocabulary to
    persist; the SAME 32-bit FNV-1a hash is reimplemented in kg-search.js so the
    Python trainer and JS inference produce bit-identical vectors (parity test:
    build/test_kg_nn_parity.py).
  * Weighting: TF-IDF (Sparck Jones 1972; Salton & Buckley 1988). IDF learned
    over the node documents and shipped in the artifact so the client applies
    the identical weights.
  * Ranking: cosine similarity over L2-normalized vectors (Manning, Raghavan &
    Schutze, Introduction to Information Retrieval, 2008).

Deterministic: no randomness — the artifact is reproducible byte-for-byte from
a given cv-graph.json.

Run: python build/build_kg_nn.py   (or via build/build.py after the `kg` spoke).
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GRAPH = os.path.join(ROOT, "knowledge-graph", "cv-graph.json")
OUT = os.path.join(ROOT, "assets", "kg", "cv-embeddings.json")
REPORT = os.path.join(ROOT, "knowledge-graph", "kg-nn-report.json")

# ---- Featurizer parameters (MUST be mirrored exactly in assets/kg/kg-search.js) ----
DIM = 512          # hashed feature buckets
CHAR_N = 3         # char n-gram size
# ------------------------------------------------------------------------------------


def fnv1a_32(s):
    """FNV-1a 32-bit hash of a UTF-8 string. Deterministic, trivially portable
    to JS (see kg-search.js `fnv1a`). Returns an unsigned 32-bit int."""
    h = 0x811C9DC5
    for byte in s.encode("utf-8"):
        h ^= byte
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def tokenize(text):
    """Lowercase, split on any non-alphanumeric run into word tokens.
    Mirrored exactly in kg-search.js `tokenize`."""
    text = (text or "").lower()
    tokens = []
    cur = []
    for ch in text:
        if ("a" <= ch <= "z") or ("0" <= ch <= "9"):
            cur.append(ch)
        else:
            if cur:
                tokens.append("".join(cur))
                cur = []
    if cur:
        tokens.append("".join(cur))
    return tokens


def features(text):
    """Return the list of hashed feature indices (with repetition = term freq)
    for a piece of text: word uni-grams + char CHAR_N-grams.
    Mirrored exactly in kg-search.js `features`."""
    idxs = []
    tokens = tokenize(text)
    for tok in tokens:
        # word uni-gram
        idxs.append(fnv1a_32("w:" + tok) % DIM)
        # char n-grams over the token, padded so short tokens still contribute
        padded = "^" + tok + "$"
        if len(padded) >= CHAR_N:
            for i in range(len(padded) - CHAR_N + 1):
                gram = padded[i:i + CHAR_N]
                idxs.append(fnv1a_32("c:" + gram) % DIM)
    return idxs


def raw_tf_vector(text):
    """Sparse term-frequency vector as dict {index: count}."""
    tf = {}
    for idx in features(text):
        tf[idx] = tf.get(idx, 0) + 1
    return tf


def node_document(node, adjacency, nodes_by_id):
    """Concatenate the text that describes a node: its label + type + any
    summary/detail/citation/headline + the labels of graph-connected nodes
    (graph context). This is what makes it a KG-aware featurizer rather than
    plain text search."""
    parts = [node.get("label", ""), node.get("type", "")]
    for field in ("summary", "detail", "citation", "headline", "issuer", "awarder"):
        if node.get(field):
            parts.append(str(node[field]))
    if node.get("courses"):
        parts.append(" ".join(node["courses"]))
    if node.get("items"):
        parts.append(" ".join(node["items"]))
    # graph context: labels of directly-connected nodes
    for nbr_id in adjacency.get(node["id"], ()):
        nbr = nodes_by_id.get(nbr_id)
        if nbr and nbr.get("label"):
            parts.append(nbr["label"])
    return " ".join(p for p in parts if p)


def build_adjacency(graph):
    """Undirected adjacency, kept as ORDERED, DEDUPED lists so node documents
    (and therefore the whole artifact) are byte-reproducible regardless of
    PYTHONHASHSEED. Neighbors are appended in edge order, first-seen wins."""
    adj = {}
    for e in graph["edges"]:
        for a, b in ((e["from"], e["to"]), (e["to"], e["from"])):
            lst = adj.setdefault(a, [])
            if b not in lst:
                lst.append(b)
    return adj


def l2_normalize(vec):
    norm = math.sqrt(sum(v * v for v in vec.values()))
    if norm == 0:
        return vec
    return {k: v / norm for k, v in vec.items()}


def build(graph):
    nodes = graph["nodes"]
    nodes_by_id = {n["id"]: n for n in nodes}
    adjacency = build_adjacency(graph)

    # 1. build a document + raw TF vector per node
    docs = []
    for n in nodes:
        text = node_document(n, adjacency, nodes_by_id)
        docs.append((n, text, raw_tf_vector(text)))

    N = len(docs)

    # 2. document frequency per hashed feature -> IDF (smoothed, Sparck Jones 1972)
    df = {}
    for _, _, tf in docs:
        for idx in tf:
            df[idx] = df.get(idx, 0) + 1
    idf = {idx: math.log((1 + N) / (1 + dfi)) + 1.0 for idx, dfi in df.items()}

    # 3. TF-IDF weight, L2-normalize -> SPARSE vector per node.
    # Vectors are ~99% zeros over DIM buckets, so we ship them sparse as
    # {bucketIndex: value} (client reconstructs). Keeps the artifact small.
    out_nodes = []
    for n, text, tf in docs:
        weighted = {idx: cnt * idf[idx] for idx, cnt in tf.items()}
        unit = l2_normalize(weighted)
        vec = {str(idx): round(v, 6) for idx, v in sorted(unit.items()) if v != 0}
        out_nodes.append({
            "id": n["id"],
            "type": n.get("type"),
            "label": n.get("label"),
            "summary": (n.get("summary") or n.get("detail") or n.get("citation") or "")[:220] or None,
            "url": n.get("url"),
            "vec": vec,
        })

    # IDF table for the client: only non-empty buckets, keyed by index.
    # Sorted by bucket index so the artifact is byte-reproducible.
    idf_table = {str(idx): round(idf[idx], 6) for idx in sorted(idf)}

    artifact = {
        "$schema": "kg-embeddings/v0",
        "generatedFrom": {
            "source": "knowledge-graph/cv-graph.json",
            "generator": "build/build_kg_nn.py",
            "method": {
                "featurization": "Hashing trick (Weinberger et al., ICML 2009): word uni-grams + char 3-grams -> FNV-1a 32-bit -> 512 buckets",
                "weighting": "TF-IDF (Sparck Jones 1972; Salton & Buckley 1988), IDF learned over node documents",
                "graphContext": "each node document includes labels of directly-connected graph nodes (KG-aware featurization)",
                "ranking": "cosine similarity over L2-normalized vectors (Manning, Raghavan & Schutze, IIR 2008)",
            },
            "notes": "Deterministic, reproducible from cv-graph.json. Client (kg-search.js) reimplements the identical FNV-1a hash + tokenizer + IDF table so query vectors match the trainer bit-for-bit (parity test: build/test_kg_nn_parity.py).",
        },
        "params": {"dim": DIM, "charN": CHAR_N, "hash": "fnv1a-32"},
        "ml": False,
        "dataReality": (
            "This graph has ~88 nodes and ~89 edges - a personal CV, not a corpus. "
            "v0 is a REAL, honest IR baseline: hashing-trick features + IDF + cosine "
            "ranking. On data this small most of the ranking signal is lexical overlap "
            "that classical IR already captures, so this is deliberately labelled ml:false. "
            "It is NOT a large language model and does not claim semantic understanding. A "
            "node2vec/word2vec learned re-ranker (Grover & Leskovec 2016; Mikolov 2013) is "
            "a strictly-better v1 upgrade once the pipeline + UI are proven end-to-end."
        ),
        "nodeCount": N,
        "idf": idf_table,
        "nodes": out_nodes,
    }
    return artifact


def cosine_sparse(qv, node_vec):
    """qv: {int index: value} (unit); node_vec: {str index: value} (unit).
    Both are L2-normalized, so cosine == dot product over shared buckets."""
    if len(qv) > len(node_vec):
        qv, node_vec = {int(k): v for k, v in node_vec.items()}, {str(k): v for k, v in qv.items()}
    s = 0.0
    for idx, v in qv.items():
        other = node_vec.get(str(idx))
        if other is not None:
            s += v * other
    return s


def query_vector(text, idf_table, n_docs):
    """Featurize a query string the same way the client will (used for the
    example-query sanity check below). Returns a sparse {int index: value} dict."""
    default_idf = math.log((1 + n_docs) / 1) + 1.0
    tf = raw_tf_vector(text)
    weighted = {idx: cnt * idf_table.get(idx, default_idf) for idx, cnt in tf.items()}
    return l2_normalize(weighted)


def rank(query, artifact, k=5):
    idf_table = {int(kk): vv for kk, vv in artifact["idf"].items()}
    qv = query_vector(query, idf_table, artifact["nodeCount"])
    scored = [(cosine_sparse(qv, n["vec"]), n) for n in artifact["nodes"]]
    scored.sort(key=lambda t: t[0], reverse=True)
    return scored[:k]


def main():
    with open(GRAPH, encoding="utf-8") as f:
        graph = json.load(f)
    artifact = build(graph)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(artifact, f, ensure_ascii=False, separators=(",", ":"))

    # private build report (metrics/provenance) — stays under knowledge-graph/
    report = {
        "generator": "build/build_kg_nn.py",
        "artifact": "assets/kg/cv-embeddings.json",
        "nodeCount": artifact["nodeCount"],
        "dim": artifact["params"]["dim"],
        "nonEmptyIdfBuckets": len(artifact["idf"]),
        "method": artifact["generatedFrom"]["method"],
        "dataReality": artifact["dataReality"],
    }
    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    size_kb = os.path.getsize(OUT) / 1024.0
    print(f"[build_kg_nn] wrote {OUT} — {artifact['nodeCount']} node vectors, "
          f"dim={artifact['params']['dim']}, {size_kb:.1f} KB "
          f"(method: hashing-trick + IDF + cosine; ml=false, honest v0 baseline)")
    return [OUT]


if __name__ == "__main__":
    main()
