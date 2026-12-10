"""D1: LongMemEval-S (cleaned) knowledge-update + temporal-reasoning questions through open-source Mem0.
One memory per user turn; created_at = session date (+ turn index seconds); one store per question."""
import argparse, json, os, re, shutil, time
from datetime import datetime, timedelta, timezone

from mcb.store import make_memory, add_text, pool


def parse_date(s):
    # e.g. "2023/05/20 (Sat) 02:21"
    m = re.match(r"(\d{4})/(\d{2})/(\d{2})\s*\(\w+\)\s*(\d{2}):(\d{2})", s)
    y, mo, d, h, mi = map(int, m.groups())
    return datetime(y, mo, d, h, mi, tzinfo=timezone.utc)


def select(data):
    ku, tr = [], []
    for q in data:
        qt = q["question_type"]
        if q["question_id"].endswith("_abs"):
            continue
        ev = []
        for sid, date, sess in zip(q["haystack_session_ids"], q["haystack_dates"], q["haystack_sessions"]):
            for ti, turn in enumerate(sess):
                if turn["role"] == "user" and turn.get("has_answer"):
                    ev.append((sid, date))
        if qt == "knowledge-update":
            if len({d for _, d in ev}) >= 2:
                ku.append(q)
        elif qt == "temporal-reasoning" and ev:
            tr.append(q)
    return ku, tr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", default="/tmp/mcb_lme")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshards", type=int, default=1)
    a = ap.parse_args()
    data = json.load(open(a.data))
    ku, tr = select(data)
    qs = [("KU", q) for q in ku] + [("TR", q) for q in tr]
    if a.limit:
        qs = qs[:a.limit]
    qs = qs[a.shard::a.nshards]
    print(f"KU={len(ku)} TR={len(tr)} running={len(qs)}", flush=True)
    t0 = time.time()
    with open(a.out, "w") as f:
        for qi, (kind, q) in enumerate(qs):
            U = q["question_id"]
            m = make_memory(os.path.join(a.work, U), "lme")      # one isolated store per question (fresh collection)
            ev = []
            for sid, date, sess in zip(q["haystack_session_ids"], q["haystack_dates"], q["haystack_sessions"]):
                base = parse_date(date)
                for ti, turn in enumerate(sess):
                    if turn["role"] != "user" or not turn["content"].strip():
                        continue
                    mid = add_text(m, turn["content"], U, (base + timedelta(seconds=ti)).isoformat(),
                                   {"sid": sid, "turn": ti, "has_answer": bool(turn.get("has_answer"))})
                    if mid and turn.get("has_answer"):
                        ev.append({"id": mid, "date": (base + timedelta(seconds=ti)).isoformat(), "sid": sid})
            pl, mem0_ids = pool(m, q["question"], U, k=10)
            f.write(json.dumps({
                "qid": U, "kind": kind, "question": q["question"], "answer": q["answer"], "evidence": ev,
                "pool": [{kk: r[kk] for kk in ("id", "created_at", "sem", "bm25", "ent", "maxp", "mem0_score")} | {"text": r["text"]} for r in pl],
                "mem0_ids": mem0_ids,
            }) + "\n")
            f.flush()
            del m
            shutil.rmtree(os.path.join(a.work, U), ignore_errors=True)
            print(f"{qi+1}/{len(qs)} {kind} {U} ev={len(ev)} pool={len(pl)} {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
