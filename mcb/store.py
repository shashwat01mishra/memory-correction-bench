"""Thin, honest wrapper around open-source Mem0 for retrieval-only experiments.

Everything that decides what is retrieved is Mem0's own code. This module only
(1) builds a Memory with a local embedder and Qdrant, (2) writes texts with
infer=False and links entities with Mem0's own linker, and (3) runs Mem0's real
search with explain=True so each candidate's score components can be re-ranked
offline by the arms in arms.py.
"""
import os
import shutil

os.environ.setdefault("MEM0_TELEMETRY", "False")

from mem0 import Memory  # noqa: E402

EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
DIMS = 384


def make_memory(workdir: str, collection: str = "mcb") -> Memory:
    qpath = os.path.join(workdir, "qdrant")
    shutil.rmtree(qpath, ignore_errors=True)
    os.makedirs(workdir, exist_ok=True)
    config = {
        "vector_store": {"provider": "qdrant", "config": {
            "collection_name": collection, "embedding_model_dims": DIMS, "path": qpath, "on_disk": False}},
        "embedder": {"provider": "huggingface", "config": {"model": EMBED_MODEL, "embedding_dims": DIMS}},
        # no LLM is ever called (infer=False everywhere); a provider must still be named
        "llm": {"provider": "ollama", "config": {"model": "unused"}},
        "history_db_path": os.path.join(workdir, "history.db"),
    }
    return Memory.from_config(config)


def add_text(m: Memory, text: str, user_id: str, created_at: str, meta: dict, link_entities: bool = True) -> str:
    """One memory per text, no LLM. Returns the memory id."""
    md = dict(meta)
    md["created_at"] = created_at
    out = m.add([{"role": "user", "content": text}], user_id=user_id, metadata=md, infer=False)
    res = out["results"] if isinstance(out, dict) else out
    if not res:
        return None  # exact-hash duplicate: Mem0 skipped it
    mem_id = res[0]["id"]
    if link_entities:
        # infer=False does not link entities; this is Mem0's own linker (used on update)
        m._link_entities_for_memory(mem_id, text, {"user_id": user_id})
    return mem_id


import mem0.memory.main as _mm

_orig_score_and_rank = _mm.score_and_rank
_CAPTURE = {}


def _capturing_score_and_rank(semantic_results, bm25_scores, entity_boosts, threshold, top_k, explain=False):
    """Pass-through: returns exactly what Mem0 would. Side effect: records every candidate
    with its score components, so arms can re-rank the identical pool offline."""
    full = _orig_score_and_rank(semantic_results, bm25_scores, entity_boosts, threshold,
                                top_k=len(semantic_results) + 1, explain=True)
    _CAPTURE["pool"] = full
    out = _orig_score_and_rank(semantic_results, bm25_scores, entity_boosts, threshold, top_k, explain)
    # NOTE (2026-12-22): these IDs come from inside Mem0's scorer, not from what search() returned,
    # so the original fidelity check that compared A1 with them was circular.
    # For the check against public search() responses, see mcb/study1_fidelity.py.
    _CAPTURE["mem0_ids"] = [r["id"] for r in out]
    return out


_mm.score_and_rank = _capturing_score_and_rank


def pool(m: Memory, query: str, user_id: str, k: int = 10):
    """Run Mem0's real search(top_k=k). Returns (pool, mem0_ids): every candidate Mem0 scored
    (semantic >= threshold, from its own top-max(4k,60) semantic pool) with its components,
    and the ids Mem0 itself returned, in order."""
    _CAPTURE.clear()
    m.search(query, top_k=k, filters={"user_id": user_id})
    rows = []
    for r in _CAPTURE.get("pool", []):
        d = r["score_details"]; pl = r.get("payload") or {}
        rows.append({
            "id": r["id"], "text": pl.get("data", ""), "created_at": pl.get("created_at"), "meta": pl,
            "sem": d["semantic_score"], "bm25": d["bm25_score"], "ent": d["entity_boost"],
            "maxp": d["max_possible_score"], "mem0_score": r["score"],
        })
    return rows, list(_CAPTURE.get("mem0_ids", []))


def mem0_topk(m: Memory, query: str, user_id: str, k: int = 10):
    """Mem0's own output for a normal query, used only for the fidelity check."""
    res = m.search(query, top_k=k, filters={"user_id": user_id})
    items = res["results"] if isinstance(res, dict) else res
    return [it["id"] for it in items]
