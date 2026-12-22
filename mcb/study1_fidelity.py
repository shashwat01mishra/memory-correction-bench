"""Study 1 fidelity check (see FIDELITY_PLAN.md and STUDY1_FIDELITY_NOTES.md).

Reference = the response returned by Mem0's public, unpatched Memory.search().
Must not import mcb.store, mcb.run_swaps or mcb.run_lme: they patch Mem0's scorer.

  python -B -m mcb.study1_fidelity d2 --limit 1     # time the first target
  python -B -m mcb.study1_fidelity d2               # all 75; finished targets are skipped
  python -B -m mcb.study1_fidelity compare-d2
  python -B -m mcb.study1_fidelity d1 --limit 3     # time three questions
  python -B -m mcb.study1_fidelity d1               # all 197; finished questions are skipped
  python -B -m mcb.study1_fidelity compare-d1
  python -B -m mcb.study1_fidelity verdict
"""
import argparse, ast, gzip, hashlib, json, logging, os, platform, re, shutil, sys, time
from datetime import datetime, timedelta, timezone
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work/study1_fidelity"
OUT = ROOT / "results/study1_fidelity"
SIB = ROOT.parent / "nlp-hipporag"
TARGETS = SIB / "experiments/extension/data/targets_final.jsonl"
MUSIQUE = SIB / "reproduce/dataset/musique.json"
HF_REPO = Path.home() / ".cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2"
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBED_REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
LME = WORK / "data/longmemeval_s_cleaned.json"
LME_REV = "98d7416c24c778c2fee6e6f3006e7a073259d48f"
LME_SHA = "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442"
N_GRID, K_GRID = (1, 3), (0, 1, 2, 3, 5)
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
USER = "ctx"
K = 10
PACKAGES = ("mem0ai qdrant-client sentence-transformers transformers torch fastembed spacy "
            "en-core-web-sm numpy tokenizers huggingface-hub onnxruntime").split()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------- A1, computed here from score components only ----------

def a1_order(cands, has_bm25, has_entity, threshold=0.1, entity=True):
    """cands: semantic-hit order. Stable sort, so ties keep that order (Mem0's rule)."""
    maxp = 1.0 + (1.0 if has_bm25 else 0.0) + (0.5 if has_entity and entity else 0.0)
    rows = [(min((c["sem"] + c["bm25"] + (c["ent"] if entity else 0.0)) / maxp, 1.0), c["id"])
            for c in cands if c["sem"] >= threshold]
    rows.sort(key=lambda r: r[0], reverse=True)
    return [{"id": i, "score": s} for s, i in rows]


# ---------- Mem0 ----------

def setup_env():
    os.environ.update(MEM0_TELEMETRY="False", MEM0_DIR=str(WORK / "mem0_home"), HF_HUB_OFFLINE="1",
                      TRANSFORMERS_OFFLINE="1", FASTEMBED_CACHE_PATH=str(ROOT / "work/fastembed_cache"))
    (WORK / "mem0_home").mkdir(parents=True, exist_ok=True)
    rev = (HF_REPO / "refs/main").read_text().strip()
    if rev != EMBED_REV:
        raise SystemExit(f"embedder revision is {rev}, expected {EMBED_REV}")


class WarningLog(logging.Handler):
    """Mem0 swallows entity/BM25 failures into log messages; keep them."""
    def __init__(self):
        super().__init__(logging.WARNING); self.rows = []

    def emit(self, record):
        self.rows.append(f"{record.name}: {record.getMessage()}"[:300])


def make_memory(workdir, collection):
    """Same config as mcb/store.py make_memory."""
    from mem0 import Memory
    q = Path(workdir) / "qdrant"
    shutil.rmtree(q, ignore_errors=True)
    Path(workdir).mkdir(parents=True, exist_ok=True)
    return Memory.from_config({
        "vector_store": {"provider": "qdrant", "config": {
            "collection_name": collection, "embedding_model_dims": 384, "path": str(q), "on_disk": False}},
        "embedder": {"provider": "huggingface", "config": {"model": EMBED_MODEL, "embedding_dims": 384}},
        "llm": {"provider": "ollama", "config": {"model": "unused"}},
        "history_db_path": str(Path(workdir) / "history.db")})


def add_text(m, text, created_at, meta, user=USER):
    out = m.add([{"role": "user", "content": text}], user_id=user,
                metadata={**meta, "created_at": created_at}, infer=False)
    res = out["results"] if isinstance(out, dict) else out
    if not res:
        return None
    m._link_entities_for_memory(res[0]["id"], text, {"user_id": user})
    return res[0]["id"]


def assert_unpatched(m):
    import mem0.memory.main as mm
    from mem0.utils import scoring
    f = mm.score_and_rank
    if f is not scoring.score_and_rank or f.__module__ != "mem0.utils.scoring":
        raise RuntimeError("Mem0 scorer is patched")
    if {"search", "_search_vector_store"} & set(vars(m)) or {"search", "keyword_search"} & set(vars(m.vector_store)):
        raise RuntimeError("Mem0 search is patched")


def three_calls(m, query, user=USER):
    import mem0.memory.main as mm
    sec = {}
    # Call 1: the reference. Plain public search, nothing patched.
    assert_unpatched(m)
    t = time.perf_counter()
    public = m.search(query, top_k=K, filters={"user_id": user})
    sec["call1"] = time.perf_counter() - t

    # Call 2: same search; record the scorer's inputs, then pass through.
    seen, original = {}, mm.score_and_rank

    def recorder(semantic_results, bm25_scores, entity_boosts, threshold, top_k, explain=False):
        seen.update(threshold=threshold, has_bm25=bool(bm25_scores), has_entity=bool(entity_boosts), cands=[
            {"id": str(c["id"]), "text": c["payload"].get("data", ""), "created_at": c["payload"].get("created_at"),
             "sem": float(c["score"] or 0.0), "bm25": float(bm25_scores.get(str(c["id"]), 0.0)),
             "ent": float(entity_boosts.get(str(c["id"]), 0.0))} for c in semantic_results])
        return original(semantic_results, bm25_scores, entity_boosts, threshold, top_k, explain)

    t = time.perf_counter()
    mm.score_and_rank = recorder
    try:
        m.search(query, top_k=K, filters={"user_id": user})
    finally:
        mm.score_and_rank = original
    sec["call2"] = time.perf_counter() - t

    # Call 3: literal preregistered version. Public, unpatched.
    assert_unpatched(m)
    t = time.perf_counter()
    big = m.search(query, top_k=240, filters={"user_id": user}, explain=True)["results"]
    sec["call3"] = time.perf_counter() - t
    lit = [{"id": r["id"], "text": r["memory"], "sem": r["score_details"]["semantic_score"],
            "bm25": r["score_details"]["bm25_score"], "ent": r["score_details"]["entity_boost"],
            "maxp": r["score_details"]["max_possible_score"]} for r in big]
    maxp = {r["maxp"] for r in lit}
    if len(maxp) > 1:
        raise RuntimeError("limit-240 response has several divisors")
    d = maxp.pop() if maxp else 1.0
    top60 = sorted(lit, key=lambda r: r["sem"], reverse=True)[:60]
    ids = lambda order: [r["id"] for r in order[:K]]
    return {
        "public": public,
        "asrun": seen,
        "literal": {"returned": len(lit), "maxp": d, "cands": top60},
        "a1_asrun": a1_order(seen["cands"], seen["has_bm25"], seen["has_entity"], seen["threshold"])[:K],
        "a1_literal": a1_order(top60, d >= 2.0, d in (1.5, 2.5))[:K],
        "a2_control": ids(a1_order(seen["cands"], seen["has_bm25"], seen["has_entity"], seen["threshold"], entity=False)),
        "seconds": sec,
    }


def provenance(m):
    return {"python": sys.version.split()[0], "platform": platform.platform(),
            "packages": {p: version(p) for p in PACKAGES}, "embedder": EMBED_MODEL, "embedder_revision": EMBED_REV,
            "bm25_revisions": sorted(p.name for p in (ROOT / "work/fastembed_cache/models--Qdrant--bm25/snapshots").iterdir()),
            "device": str(m.embedding_model.model.device), "runner_sha256": sha(__file__),
            "plan_sha256": sha(ROOT / "FIDELITY_PLAN.md"),
            "inputs": {"targets_final.jsonl": sha(TARGETS), "musique.json": sha(MUSIQUE)}}


# ---------- D2 ----------

def variant(t, role, j):
    """Same text as mcb/run_swaps.py make_variant."""
    tag = hashlib.md5(f"{t['target_id']}|{role}|{j}".encode()).hexdigest()[:4]
    return f'{t["title"]} ({tag})\n{t["body"] if role == "old" else t["swapped_body"]}'


def run_target(t, q, log):
    start = time.perf_counter()
    first_warning = len(log.rows)
    wd = WORK / "d2" / t["target_id"]
    m = make_memory(wd, "swaps")
    sec = {"init": time.perf_counter() - start}
    paras = ast.literal_eval(q["paragraphs"]) if isinstance(q["paragraphs"], str) else q["paragraphs"]
    b = time.perf_counter()
    text2id = {}
    for p in paras:
        txt = f'{p["title"]}\n{p["paragraph_text"]}'
        if txt not in text2id:
            text2id[txt] = add_text(m, txt, T0.isoformat(), {"role_tag": "context"})
    sec["build"] = time.perf_counter() - b
    gold = text2id.get(t["gold_chunk"])
    assert gold, f"gold passage not in context for {t['target_id']}"
    cells = []
    for n in N_GRID:
        for k in K_GRID:
            old, new, seq = [], [], 0
            for role, js, day, ids in (("old", range(2, n + 1), 1, old), ("new", range(1, k + 1), 2, new)):
                for j in js:
                    seq += 1
                    ids.append(add_text(m, variant(t, role, j), (T0 + timedelta(days=day, seconds=seq)).isoformat(), {"role_tag": role}))
            row = {"target_id": t["target_id"], "n": n, "k": k, "store_size": len(text2id) + len(old) + len(new),
                   "old_ids": [gold] + old, "new_ids": new}
            try:
                row.update(three_calls(m, t["question"]))
            except Exception as e:  # counts as a mismatch, never dropped
                row["error"] = f"{type(e).__name__}: {e}"
            cells.append(row)
            for mid in old + new:
                if mid:
                    m.delete(mid)
    prov = provenance(m)
    m.vector_store.client.close()
    del m
    shutil.rmtree(wd, ignore_errors=True)
    sec["total"] = time.perf_counter() - start
    return {"target_id": t["target_id"], "finished": datetime.now(timezone.utc).isoformat(), "seconds": sec,
            "warnings": log.rows[first_warning:], "provenance": prov, "cells": cells}


def run_d2(limit):
    setup_env()
    log = WarningLog()
    logging.getLogger().addHandler(log)
    targets = [json.loads(l) for l in open(TARGETS)]
    qs = {q["id"]: q for q in json.load(open(MUSIQUE))}
    out = OUT / "d2"
    out.mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(targets[:limit or None], 1):
        path = out / f"{t['target_id']}.json"
        if path.exists():
            print(f"{i}/{len(targets)} already saved", flush=True)
            continue
        res = run_target(t, qs[t["target_id"]], log)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(res))
        tmp.replace(path)
        print(f"{i}/{len(targets)} {t['target_id']} {res['seconds']['total']:.1f}s errors="
              f"{sum('error' in c for c in res['cells'])} warnings={len(res['warnings'])}", flush=True)


# ---------- comparison ----------

def cause(got, ref, scores):
    if len(got) != len(ref):
        return f"length {len(got)} vs {len(ref)}"
    i = next(i for i, (a, b) in enumerate(zip(got, ref)) if a != b)
    gap = abs(scores.get(got[i], float("nan")) - scores.get(ref[i], float("nan")))
    kind = "same items, different order" if sorted(got) == sorted(ref) else "different items"
    return f"{kind}, first at rank {i + 1}, score gap {gap:.2e}"


def compare(cells, archive, key):
    res = {"queries": len(cells), "errors": 0, "A_asrun": 0, "A_literal": 0, "A2_control": 0,
           "B_search_vs_archive": 0, "B_newA1_vs_archive": 0, "mismatches": []}
    for c in cells:
        if "error" in c:
            res["errors"] += 1
            res["mismatches"].append({"q": key(c), "check": "all", "cause": c["error"]})
            continue
        items = c["public"]["results"]
        ref = [r["id"] for r in items]
        text = {r["id"]: r["text"] for r in c["asrun"]["cands"]} | {r["id"]: r["memory"] for r in items}
        arch = sorted(archive[key(c)]["pool"], key=lambda r: r["mem0_score"], reverse=True)
        arch_text = [r["text"] for r in arch[:K]]
        arch_score = {r["text"]: r["mem0_score"] for r in arch}
        a1, lit = [r["id"] for r in c["a1_asrun"]], [r["id"] for r in c["a1_literal"]]
        for name, got, want, sc in (
                ("A_asrun", a1, ref, {r["id"]: r["score"] for r in c["a1_asrun"]} | {r["id"]: r["score"] for r in items}),
                ("A_literal", lit, ref, {r["id"]: r["score"] for r in c["a1_literal"]} | {r["id"]: r["score"] for r in items}),
                ("A2_control", c["a2_control"], ref, {}),
                ("B_search_vs_archive", [text[i] for i in ref], arch_text, arch_score),
                ("B_newA1_vs_archive", [text[i] for i in a1], arch_text, arch_score)):
            if got == want:
                res[name] += 1
            elif name != "A2_control":
                res["mismatches"].append({"q": key(c), "check": name, "cause": cause(got, want, sc)})
    return res


def compare_d2():
    archive = {(r["target_id"], r["n"], r["k"]): r for r in map(json.loads, gzip.open(ROOT / "results/raw/swaps.jsonl.gz", "rt"))}
    cells = [c for p in sorted((OUT / "d2").glob("*.json")) for c in json.loads(p.read_text())["cells"]]
    print(json.dumps(compare(cells, archive, lambda c: (c["target_id"], c["n"], c["k"])), indent=1))


# ---------- D1 ----------

def raw(name):
    with gzip.open(ROOT / f"results/raw/{name}.jsonl.gz", "rt") as f:
        return [json.loads(line) for line in f]


def parse_date(s):
    """Same as mcb/run_lme.py parse_date."""
    return datetime(*map(int, re.match(r"(\d{4})/(\d{2})/(\d{2})\s*\(\w+\)\s*(\d{2}):(\d{2})", s).groups()), tzinfo=timezone.utc)


def run_question(kind, q, log):
    """Same writes as mcb/run_lme.py: one memory per non-empty user turn, one store per question."""
    start = time.perf_counter()
    first_warning = len(log.rows)
    user = q["question_id"]
    wd = WORK / "d1" / user
    m = make_memory(wd, "lme")
    sec = {"init": time.perf_counter() - start}
    b = time.perf_counter()
    ev, adds = [], 0
    for sid, date, sess in zip(q["haystack_session_ids"], q["haystack_dates"], q["haystack_sessions"]):
        for ti, turn in enumerate(sess):
            if turn["role"] != "user" or not turn["content"].strip():
                continue
            when = (parse_date(date) + timedelta(seconds=ti)).isoformat()
            mid = add_text(m, turn["content"], when,
                           {"sid": sid, "turn": ti, "has_answer": bool(turn.get("has_answer"))}, user)
            adds += bool(mid)
            if mid and turn.get("has_answer"):
                ev.append({"id": mid, "date": when, "sid": sid})
    sec["build"] = time.perf_counter() - b
    row = {"qid": user, "kind": kind, "store_size": adds, "evidence": ev}
    try:
        row.update(three_calls(m, q["question"], user))
    except Exception as e:  # counts as a mismatch, never dropped
        row["error"] = f"{type(e).__name__}: {e}"
    prov = {**provenance(m), "longmemeval": {"revision": LME_REV, "sha256": LME_SHA}}
    m.vector_store.client.close()
    del m
    shutil.rmtree(wd, ignore_errors=True)
    sec["total"] = time.perf_counter() - start
    return {"qid": user, "finished": datetime.now(timezone.utc).isoformat(), "seconds": sec,
            "warnings": log.rows[first_warning:], "provenance": prov, "cells": [row]}


def run_d1(limit):
    """Archived question order. Prints timing and errors only."""
    setup_env()
    if sha(LME) != LME_SHA:
        raise SystemExit("LongMemEval file hash differs")
    log = WarningLog()
    logging.getLogger().addHandler(log)
    qs = {q["question_id"]: q for q in json.load(open(LME))}
    todo = [(r["kind"], r["qid"]) for r in raw("lme")]
    out = OUT / "d1"
    out.mkdir(parents=True, exist_ok=True)
    for i, (kind, qid) in enumerate(todo[:limit or None], 1):
        path = out / f"{qid}.json"
        if path.exists():
            print(f"{i}/{len(todo)} already saved", flush=True)
            continue
        res = run_question(kind, qs[qid], log)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(res))
        tmp.replace(path)
        print(f"{i}/{len(todo)} {qid} {res['seconds']['total']:.1f}s memories={res['cells'][0]['store_size']} "
              f"errors={int('error' in res['cells'][0])} warnings={len(res['warnings'])}", flush=True)


def saved(part, keys, key):
    """Saved cells in archived order."""
    cells = {key(c): c for p in (OUT / part).glob("*.json") for c in json.loads(p.read_text())["cells"]}
    return [cells[k] for k in keys if k in cells]


d1_key = lambda c: c["qid"]
d2_key = lambda c: (c["target_id"], c["n"], c["k"])


def store_check(cells, archive, tol=1e-5):
    """BM25 depends on store-wide document counts, so it also tests unsaved memories (indirectly)."""
    res = {"questions": 0, "same_pool": 0, "bm25_all_within_tol": 0, "tol": tol,
           "max_abs_diff": {"sem": 0.0, "bm25": 0.0, "ent": 0.0}, "differs": []}
    for c in cells:
        if "error" in c:
            continue
        group = lambda rows: sorted((r["text"], r["created_at"], r["sem"], r["bm25"], r["ent"]) for r in rows)
        new = group(r for r in c["asrun"]["cands"] if r["sem"] >= c["asrun"]["threshold"])
        old = group(archive[c["qid"]]["pool"])
        res["questions"] += 1
        a, b = {}, {}
        for rows, d in ((new, a), (old, b)):
            for t, when, *v in rows:
                d.setdefault((t, when), []).append(v)
        same = {k: len(v) for k, v in a.items()} == {k: len(v) for k, v in b.items()}
        res["same_pool"] += same
        worst = {"sem": 0.0, "bm25": 0.0, "ent": 0.0}
        for k in a.keys() & b.keys():
            for x, y in zip(a[k], b[k]):
                for j, name in enumerate(worst):
                    worst[name] = max(worst[name], abs(x[j] - y[j]))
        for name in worst:
            res["max_abs_diff"][name] = max(res["max_abs_diff"][name], worst[name])
        ok = worst["bm25"] <= tol
        res["bm25_all_within_tol"] += ok
        if not (same and ok):
            res["differs"].append({"qid": c["qid"], "same_pool": same, "worst": worst})
    return res


def compare_d1():
    archive = {r["qid"]: r for r in raw("lme")}
    cells = saved("d1", list(archive), d1_key)
    print(json.dumps({"compare": compare(cells, archive, d1_key), "store_check": store_check(cells, archive)}, indent=1))


# ---------- verdict ----------

def h1a(rows, mode):
    """rows: [{qid, evidence, top}] in archived order; top = ranked ids, at most 10."""
    from mcb.analyze import boot_mean, split_evidence
    labels = {r["qid"]: r["label"] for r in json.load(open(ROOT / "results/ku_labels.json"))["questions"]}
    stale, undecided = {}, []
    for r in rows:
        old, new = split_evidence(r["evidence"], mode)
        rank = lambda items: next((i for i, x in enumerate(r["top"]) if x in {e["id"] for e in items}), float("inf"))
        a, b = rank(old), rank(new)
        if a == b:  # neither is in the top 10
            undecided.append(r["qid"])
        else:
            stale[r["qid"]] = float(a < b)
    cur = [v for q, v in stale.items() if labels[q] == "CURRENT"]
    return {"all": {"stale": sum(stale.values()), "n": len(stale), "mean_ci": boot_mean(list(stale.values()))},
            "current_only_exploratory": {"stale": sum(cur), "n": len(cur), "mean_ci": boot_mean(cur)},
            "undecided": undecided}


def h1c(rows):
    """rows: [{key, old_ids, new_ids, top}]. n=3 minus n=1, k>=1 pooled, whole targets resampled."""
    from mcb.analyze import target_bootstrap
    m = {}
    for r in rows:
        top5 = r["top"][:5]
        m[r["key"]] = (float(any(i in top5 for i in r["new_ids"])), float(sum(i in top5 for i in r["old_ids"])))
    targets = sorted({t for t, _, _ in m})
    out = {"targets": len(targets)}
    for j, name in enumerate(("correction@5", "contamination@5")):
        pairs = {(t, k): (m[t, 1, k][j], m[t, 3, k][j]) for t in targets for k in K_GRID if k}
        out[name] = {"n1": sum(a for a, _ in pairs.values()) / len(pairs), "n3": sum(b for _, b in pairs.values()) / len(pairs),
                     "diff_ci": target_bootstrap({key: b - a for key, (a, b) in pairs.items()}, targets)}
    return out


def archived_top(r):
    return [p["id"] for p in sorted(r["pool"], key=lambda p: p["mem0_score"], reverse=True)[:K]]


def old_numbers():
    ku = [{"qid": r["qid"], "evidence": r["evidence"], "top": archived_top(r)} for r in raw("lme") if r["kind"] == "KU"]
    sw = [{"key": d2_key(r), "old_ids": r["old_ids"], "new_ids": r["new_ids"], "top": archived_top(r)} for r in raw("swaps")]
    return {"H1a_calendar": h1a(ku, "calendar"), "H1a_timestamp": h1a(ku, "timestamp"), "H1c": h1c(sw)}


def verdict():
    lme, swaps = raw("lme"), raw("swaps")
    d1 = saved("d1", [r["qid"] for r in lme], d1_key)
    d2 = saved("d2", [d2_key(r) for r in swaps], d2_key)
    if len(d1) != 197 or len(d2) != 750:
        raise SystemExit(f"incomplete: D1 {len(d1)}/197, D2 {len(d2)}/750")
    a = compare(d1, {r["qid"]: r for r in lme}, d1_key)
    b = compare(d2, {d2_key(r): r for r in swaps}, d2_key)
    total = {k: a[k] + b[k] for k in ("A_asrun", "A_literal", "A2_control", "B_search_vs_archive", "B_newA1_vs_archive", "errors")}
    top = lambda c: [r["id"] for r in c["public"]["results"]] if "public" in c else []
    ku = [{"qid": c["qid"], "evidence": c["evidence"], "top": top(c)} for c in d1 if c["kind"] == "KU"]
    sw = [{"key": d2_key(c), "old_ids": c["old_ids"], "new_ids": c["new_ids"], "top": top(c)} for c in d2]
    res = {"queries": 947, "pass_bar": 938, "matches": total,
           "as_run": "PASS" if total["A_asrun"] >= 938 else "FAIL",
           "limit_240": "PASS" if total["A_literal"] >= 938 else "FAIL",
           "from_public_search": {"H1a_calendar": h1a(ku, "calendar"), "H1a_timestamp": h1a(ku, "timestamp"), "H1c": h1c(sw)},
           "from_archive": old_numbers()}
    (OUT / "verdict.json").write_text(json.dumps({**res, "D1": a, "D2": b, "D1_store_check": store_check(
        d1, {r["qid"]: r for r in lme})}, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["d2", "compare-d2", "d1", "compare-d1", "verdict"])
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    {"d2": lambda: run_d2(a.limit), "compare-d2": compare_d2, "d1": lambda: run_d1(a.limit),
     "compare-d1": compare_d1, "verdict": verdict}[a.step]()
