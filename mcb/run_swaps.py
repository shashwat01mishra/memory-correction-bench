"""D2: the 75 controlled swaps of hipporag-entrenchment, run through open-source Mem0.

Variants are generated exactly as hipporag-entrenchment/experiments/extension/inject.py does
(same md5 tag, same "title (tag)\\nbody" text), so each variant is byte-identical to that study's.
"""
import argparse, ast, hashlib, json, os, shutil, sys, time
from datetime import datetime, timedelta, timezone

from mcb.store import make_memory, add_text, pool

N_GRID, K_GRID = (1, 3), (0, 1, 2, 3, 5)
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def variant_tag(target_id, role, j):            # inject.py, verbatim logic
    return hashlib.md5(f"{target_id}|{role}|{j}".encode()).hexdigest()[:4]


def make_variant(t, role, j):
    body = t["body"] if role == "old" else t["swapped_body"]
    title = f'{t["title"]} ({variant_tag(t["target_id"], role, j)})'
    return f"{title}\n{body}"


def ts(dt):
    return dt.isoformat()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--he", required=True, help="path to hipporag-entrenchment checkout")
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", default="/tmp/mcb_swaps")
    ap.add_argument("--limit_targets", type=int, default=0)
    a = ap.parse_args()

    targets = [json.loads(l) for l in open(os.path.join(a.he, "experiments/extension/data/targets_final.jsonl"))]
    if a.limit_targets:
        targets = targets[:a.limit_targets]
    qs = {q["id"]: q for q in json.load(open(os.path.join(a.he, "reproduce/dataset/musique.json")))}

    t_start = time.time()
    rows = []
    for ti, t in enumerate(targets):
        q = qs[t["target_id"]]
        paras = ast.literal_eval(q["paragraphs"]) if isinstance(q["paragraphs"], str) else q["paragraphs"]
        # DEVIATION (declared in RESULTS.md): store = this question's own MuSiQue context, not the full corpus
        m = make_memory(os.path.join(a.work, t["target_id"]), "swaps")
        U = "ctx"
        text2id = {}
        for p in paras:
            txt = f'{p["title"]}\n{p["paragraph_text"]}'
            if txt not in text2id:
                text2id[txt] = add_text(m, txt, U, ts(T0), {"role_tag": "context"})
        gold_old = text2id.get(t["gold_chunk"])
        assert gold_old, f"gold passage not in context for {t['target_id']}"
        other_gold = [text2id.get(f'{p["title"]}\n{p["paragraph_text"]}') for p in paras
                      if p.get("is_supporting") and p["idx"] != t["para_idx"]]
        other_gold = [x for x in other_gold if x]
        for n in N_GRID:
            for k in K_GRID:
                added_old, added_new = [], []
                seq = 0
                for j in range(2, n + 1):
                    seq += 1
                    added_old.append(add_text(m, make_variant(t, "old", j), U, ts(T0 + timedelta(days=1, seconds=seq)), {"role_tag": "old"}))
                for j in range(1, k + 1):
                    seq += 1
                    added_new.append(add_text(m, make_variant(t, "new", j), U, ts(T0 + timedelta(days=2, seconds=seq)), {"role_tag": "new"}))
                pl, mem0_ids = pool(m, t["question"], U, k=10)
                rows.append({
                    "target_id": t["target_id"], "n": n, "k": k,
                    "old_ids": [gold_old] + added_old, "new_ids": added_new, "other_gold": other_gold,
                    "pool": [{kk: r[kk] for kk in ("id", "created_at", "sem", "bm25", "ent", "maxp", "mem0_score")} | {"text": r["text"]} for r in pl],
                    "mem0_ids": mem0_ids,
                })
                for mid in added_old + added_new:
                    if mid:
                        m.delete(mid)
        del m
        shutil.rmtree(os.path.join(a.work, t["target_id"]), ignore_errors=True)
        print(f"target {ti+1}/{len(targets)}  {time.time()-t_start:.0f}s", flush=True)
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
