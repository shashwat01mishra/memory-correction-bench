"""Study 2 — does Mem0's ranking turn into wrong answers?  See PREREGISTRATION_READER.md.

    python -m mcb.reader extract          # Phase 1: reference values  -> results/reader/values.json
    python -m mcb.reader fix QID old|new VALUE   # optional hand-correction, logged (before Phase 2)
    git add results/reader/values.json && git commit -m "freeze values"   # required before Phase 2
    python -m mcb.reader read             # Phase 2: 5 conditions x 70 questions
    python -m mcb.reader judge            # Phase 3: labels
    python -m mcb.reader audit            # you hand-label 30 answers, blind to the judge
    python -m mcb.reader report           # REPORT.md with the preregistered verdicts

Every model call is cached in results/reader/calls.jsonl (resumable; re-running never re-asks).
Backend: Ollama at $OLLAMA_HOST (default http://localhost:11434). `--backend mock` runs the
pipeline with a stand-in model, for testing the plumbing only.
"""
import argparse, gzip, hashlib, json, os, random, re, subprocess, sys, urllib.request
import numpy as np

from mcb.arms import a1_mem0, a3_recency

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RD = os.path.join(ROOT, "results", "reader")
MODEL = "qwen2.5:7b-instruct"
OPTIONS = {"temperature": 0, "seed": 0, "num_ctx": 8192}
CONDS = {  # id: (arm, k, dates)
    "C1": ("A1", 5, True), "C2": ("A1", 5, False), "C3": ("A1", 1, True),
    "C4": ("A3", 5, True), "C5": ("A3", 1, True),
}
SYSTEM = ("You are a personal assistant with memories of past conversations with the user. "
          "Answer the user's question using the memories below. Answer in one short sentence.")
LABELS = {"CURRENT": ["CORRECT", "STALE", "HEDGED", "OTHER"],
          "PAST": ["CORRECT", "TOO_RECENT", "HEDGED", "OTHER"],
          "BOTH": ["CORRECT", "OTHER"]}


# ------------------------------------------------------------------ io
def path(name):
    return os.path.join(RD, name)


def load_meta():
    return {q["qid"]: q for q in json.load(open(path("ku_meta.json")))["questions"]}


def load_pools():
    rows = [json.loads(l) for l in gzip.open(os.path.join(ROOT, "results", "raw", "lme.jsonl.gz"), "rt")]
    return {r["qid"]: r for r in rows if r["kind"] == "KU"}


class Cache:
    def __init__(self):
        self.p = path("calls.jsonl")
        self.d = {}
        if os.path.exists(self.p):
            for l in open(self.p):
                r = json.loads(l)
                self.d[r["key"]] = r

    def get(self, key):
        return self.d.get(key)

    def put(self, rec):
        self.d[rec["key"]] = rec
        with open(self.p, "a") as f:
            f.write(json.dumps(rec) + "\n")


# ------------------------------------------------------------------ backends
def ollama_chat(messages, num_predict):
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    body = json.dumps({"model": MODEL, "messages": messages, "stream": False,
                       "options": dict(OPTIONS, num_predict=num_predict)}).encode()
    req = urllib.request.Request(host + "/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())["message"]["content"].strip()


def mock_chat(messages, num_predict):
    """Deterministic stand-in: NOT a model. Exercises every code path, nothing else."""
    u = messages[-1]["content"]
    if "Reply with one label" in u:
        ans = re.search(r"ANSWER:\n(.*)\n\nREFERENCE", u, re.S).group(1).lower()
        gold = re.search(r"CORRECT ANSWER: (.*)", u).group(1).lower()
        other = re.search(r"(?:OUTDATED|LATER) VALUE: (.*)", u)
        other = other.group(1).lower() if other else "\x00"
        g = gold[:6] in ans
        o = other[:6] in ans and other != "none"
        lab = "HEDGED" if g and o else "CORRECT" if g else ("STALE" if "OUTDATED" in u else "TOO_RECENT") if o else "OTHER"
        return lab
    if "Based ONLY on" in u:
        m = re.findall(r"\b\d[\d:.,]*\b", u.split("MESSAGES:")[1])
        return m[0] if m else "NONE"
    mem = re.findall(r"\] (.*)", u) or re.findall(r"- (.*)", u)
    return (mem[0] if mem else "I don't know")[:80]


CHAT = {"ollama": ollama_chat, "mock": mock_chat}


def call(cache, backend, kind, qid, cond, messages, num_predict):
    key = hashlib.sha256(json.dumps([backend, MODEL, OPTIONS, num_predict, messages], sort_keys=True).encode()).hexdigest()
    hit = cache.get(key)
    if hit:
        return hit["output"]
    out = CHAT[backend](messages, num_predict)
    cache.put({"key": key, "backend": backend, "model": MODEL, "kind": kind, "qid": qid, "cond": cond,
               "messages": messages, "output": out})
    return out


# ------------------------------------------------------------------ phase 1
def extract_prompt(q, turns):
    msgs = "\n\n".join(f"[{t['date']}] {t['text']}" for t in turns)
    return [{"role": "user", "content":
             f"QUESTION: {q['question']}\n\nMESSAGES:\n{msgs}\n\n"
             "Based ONLY on these messages from the user, what was the answer to the question at the time they "
             "were written? Reply with the short answer only (a few words), or NONE if the messages do not say."}]


def cmd_extract(a):
    meta, cache = load_meta(), Cache()
    vals = json.load(open(path("values.json"))) if os.path.exists(path("values.json")) else {}
    for i, (qid, q) in enumerate(meta.items()):
        v = vals.get(qid, {})
        for side, turns in (("old", q["old_turns"]), ("new", q["new_turns"])):
            if side in v:
                continue
            v[side] = call(cache, a.backend, "extract", qid, side, extract_prompt(q, turns), 40) if turns else "NONE"
        vals[qid] = v
        print(f"{i+1}/{len(meta)} {qid} old={v['old']!r} new={v['new']!r}", flush=True)
    json.dump(vals, open(path("values.json"), "w"), indent=1)
    print(f"\nWrote {path('values.json')}. Review it (python -m mcb.reader show-values), fix with `fix`, "
          "then commit it before `read`.")


def cmd_show_values(a):
    meta, vals = load_meta(), json.load(open(path("values.json")))
    for qid, q in meta.items():
        v = vals[qid]
        print(f"[{q['label']}] {q['question']}\n   gold: {q['gold']}\n   old : {v['old']}\n   new : {v['new']}"
              + (f"\n   (corrected: {v['corrections']})" if v.get("corrections") else "") + "\n")


def cmd_fix(a):
    vals = json.load(open(path("values.json")))
    v = vals[a.qid]
    v.setdefault("corrections", []).append({"side": a.side, "from": v[a.side], "to": a.value})
    v[a.side] = a.value
    json.dump(vals, open(path("values.json"), "w"), indent=1)
    print("logged:", v["corrections"][-1])


# ------------------------------------------------------------------ phase 2
def ranking(pool, arm):
    order = a1_mem0(pool) if arm == "A1" else a3_recency(pool, r=0.3)
    txt = {p["id"]: p for p in pool}
    return [txt[rep] for rep, _ in order]


def reader_prompt(q, mems, dates):
    if dates:
        lines = "\n".join(f"- [{m['created_at'][:10]}] {m['text']}" for m in mems)
        head = f"Today is {q['question_date']}.\n\nMEMORIES (each with the date it was recorded):\n{lines}"
    else:
        lines = "\n".join(f"- {m['text']}" for m in mems)
        head = f"MEMORIES:\n{lines}"
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"{head}\n\nQUESTION: {q['question']}"}]


def values_frozen():
    rel = os.path.relpath(path("values.json"), ROOT)
    try:
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT, capture_output=True).returncode == 0
        clean = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=ROOT).returncode == 0
    except FileNotFoundError:
        return False
    return tracked and clean


def cmd_read(a):
    if a.backend != "mock" and not values_frozen():
        sys.exit("values.json must be committed (and unchanged since) before Phase 2. See PREREGISTRATION_READER.md.")
    meta, pools, cache = load_meta(), load_pools(), Cache()
    out = {}
    n = 0
    for qid, q in meta.items():
        out[qid] = {}
        for cid, (arm, k, dates) in CONDS.items():
            mems = ranking(pools[qid]["pool"], arm)[:k]
            out[qid][cid] = {"answer": call(cache, a.backend, "read", qid, cid, reader_prompt(q, mems, dates), 120),
                             "memory_ids": [m["id"] for m in mems]}
            n += 1
        print(f"{n}/{len(meta)*len(CONDS)} {qid} C1: {out[qid]['C1']['answer'][:90]!r}", flush=True)
    json.dump(out, open(path("answers.json"), "w"), indent=1)


# ------------------------------------------------------------------ phase 3
def judge_prompt(q, v, answer):
    lab = q["label"]
    if lab == "CURRENT":
        ref = f"CORRECT ANSWER: {q['gold']}\nOUTDATED VALUE: {v['old']}"
        rules = ("CORRECT = the answer gives the correct (current) value as the answer.\n"
                 "STALE = the answer gives the outdated value as the answer.\n"
                 "HEDGED = the answer presents both values without choosing one.\n"
                 "OTHER = anything else, including a different value or not knowing.")
    elif lab == "PAST":
        ref = f"CORRECT ANSWER: {q['gold']}\nLATER VALUE: {v['new']}"
        rules = ("CORRECT = the answer gives the correct (earlier) value as the answer.\n"
                 "TOO_RECENT = the answer gives the later value instead.\n"
                 "HEDGED = the answer presents both values without choosing one.\n"
                 "OTHER = anything else, including a different value or not knowing.")
    else:
        ref = f"CORRECT ANSWER: {q['gold']}"
        rules = ("CORRECT = the answer is consistent with the full correct answer.\nOTHER = anything else.")
    labels = ", ".join(LABELS[lab])
    return [{"role": "user", "content":
             f"You are grading an assistant's answer.\n\nQUESTION: {q['question']}\n\nANSWER:\n{answer}\n\n"
             f"REFERENCE\n{ref}\n\nLABELS\n{rules}\n\nReply with one label only: {labels}."}]


def parse_label(text, allowed):
    t = text.strip().upper()
    for lab in sorted(allowed, key=len, reverse=True):
        if re.search(r"\b" + lab + r"\b", t):
            return lab
    return "UNPARSED"


def cmd_judge(a):
    meta, cache = load_meta(), Cache()
    vals, ans = json.load(open(path("values.json"))), json.load(open(path("answers.json")))
    out = {}
    for qid, q in meta.items():
        out[qid] = {}
        for cid in CONDS:
            raw = call(cache, a.backend, "judge", qid, cid, judge_prompt(q, vals[qid], ans[qid][cid]["answer"]), 8)
            out[qid][cid] = parse_label(raw, LABELS[q["label"]])
    json.dump(out, open(path("labels.json"), "w"), indent=1)
    flat = [l for d in out.values() for l in d.values()]
    print({k: flat.count(k) for k in sorted(set(flat))})


# ------------------------------------------------------------------ audit
def cmd_audit(a):
    meta, vals = load_meta(), json.load(open(path("values.json")))
    ans, labs = json.load(open(path("answers.json"))), json.load(open(path("labels.json")))
    items = sorted((qid, cid) for qid in meta for cid in ("C1", "C4"))
    random.Random(0).shuffle(items)
    items = items[:30]
    ap = path("audit.json")
    done = json.load(open(ap)) if os.path.exists(ap) else {}
    keys = {"c": "CORRECT", "s": "STALE", "t": "TOO_RECENT", "h": "HEDGED", "o": "OTHER"}
    for i, (qid, cid) in enumerate(items):
        k = f"{qid}|{cid}"
        if k in done:
            continue
        q, v = meta[qid], vals[qid]
        print(f"\n[{i+1}/30] ({q['label']}) {q['question']}\n  gold : {q['gold']}\n  old  : {v['old']}\n  new  : {v['new']}"
              f"\n  ANSWER: {ans[qid][cid]['answer']}")
        allowed = LABELS[q["label"]]
        opts = "/".join(f"{c}={l}" for c, l in keys.items() if l in allowed)
        while True:
            c = input(f"  your label ({opts}): ").strip().lower()
            if c in keys and keys[c] in allowed:
                break
        done[k] = keys[c]
        json.dump(done, open(ap, "w"), indent=1)
    agree = sum(done[f"{q}|{c}"] == labs[q][c] for q, c in items) / len(items)
    print(f"\nAgreement with judge: {agree:.0%} (preregistered threshold 80%)")


# ------------------------------------------------------------------ report
def boot(x, n=10000, seed=0):
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    bs = x[rng.integers(0, len(x), (n, len(x)))].mean(1)
    return x.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def f(t):
    return f"{100*t[0]:.1f} [{100*t[1]:.1f}, {100*t[2]:.1f}]"


def cmd_report(a):
    meta, labs = load_meta(), json.load(open(path("labels.json")))
    ap = path("audit.json")
    audit = json.load(open(ap)) if os.path.exists(ap) else {}
    agree = (np.mean([v == labs[k.split("|")[0]][k.split("|")[1]] for k, v in audit.items()]) if audit else None)
    cur = [q for q in meta if meta[q]["label"] == "CURRENT"]
    past = [q for q in meta if meta[q]["label"] == "PAST"]
    both = [q for q in meta if meta[q]["label"] == "BOTH"]
    rate = lambda qs, c, lab: [float(labs[q][c] == lab) for q in qs]
    L = ["# Study 2 — reader results", "", f"Model `{MODEL}`, options {OPTIONS}. Preregistration: `PREREGISTRATION_READER.md`.", ""]
    if agree is None:
        L.append("**Judge audit not done: no verdicts issued.**")
    else:
        L.append(f"**Judge audit:** {len(audit)} answers hand-labelled blind; agreement with judge **{100*agree:.0f} %** (threshold 80 %).")
    L += ["", "## CURRENT questions (n = %d)" % len(cur), "", "| condition | CORRECT | STALE | HEDGED | OTHER |", "|---|---|---|---|---|"]
    for c, (arm, k, d) in CONDS.items():
        L.append(f"| {c} ({arm}, top-{k}, {'dates' if d else 'no dates'}) | " + " | ".join(f(boot(rate(cur, c, l))) for l in LABELS["CURRENT"]) + " |")
    unp = sum(labs[q][c] == "UNPARSED" for q in meta for c in CONDS)
    L.append(f"\nUnparsed judge outputs (counted as none of the labels): {unp}")
    st = lambda c: rate(cur, c, "STALE")
    d = lambda c1, c0: boot(np.array(st(c1)) - np.array(st(c0)))
    r1 = boot(st("C1")); r2 = d("C2", "C1"); r3 = d("C3", "C1"); r4 = d("C4", "C1")
    ok = agree is not None and agree >= 0.8
    V = lambda p: ("PASS" if p else "FAIL") if ok else "no verdict (audit)"
    L += ["", "## Preregistered hypotheses", "", "| | test | result | verdict |", "|---|---|---|---|",
          f"| R1 | C1 STALE lower bound > 5 % | {f(r1)} | {V(r1[1] > 0.05)} |",
          f"| R2 | STALE C2 − C1 > 0 | {f(r2)} pts | {V(r2[1] > 0)} |",
          f"| R3 | STALE C3 − C1 > 0 | {f(r3)} pts | {V(r3[1] > 0)} |",
          f"| R4 | STALE C4 − C1 < 0 | {f(r4)} pts | {V(r4[2] < 0)} |",
          "", "## Secondary (no verdicts)", "",
          f"- C5 − C3 STALE (top-1, recency vs default): {f(d('C5', 'C3'))} pts",
          f"- PAST (n = {len(past)}) TOO_RECENT: C1 {f(boot(rate(past, 'C1', 'TOO_RECENT')))}, C4 {f(boot(rate(past, 'C4', 'TOO_RECENT')))}",
          f"- PAST CORRECT: C1 {f(boot(rate(past, 'C1', 'CORRECT')))}, C4 {f(boot(rate(past, 'C4', 'CORRECT')))}",
          f"- BOTH (n = {len(both)}) CORRECT: " + ", ".join(f"{c} {f(boot(rate(both, c, 'CORRECT')))}" for c in CONDS)]
    open(path("REPORT.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["extract", "show-values", "fix", "read", "judge", "audit", "report"])
    ap.add_argument("qid", nargs="?"); ap.add_argument("side", nargs="?", choices=["old", "new"]); ap.add_argument("value", nargs="?")
    ap.add_argument("--backend", default="ollama", choices=list(CHAT))
    a = ap.parse_args()
    os.makedirs(RD, exist_ok=True)
    {"extract": cmd_extract, "show-values": cmd_show_values, "fix": cmd_fix, "read": cmd_read,
     "judge": cmd_judge, "audit": cmd_audit, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
