# Running Study 2 (reader)

Preregistration: `PREREGISTRATION_READER.md` (pushed before any output existed). Everything runs locally; no API keys.
Total: ~350 reader calls + ~140 extraction calls + ~350 judge calls with a 7B model, about 1–2 hours on an Apple M5.

## 0. One-time setup (5 min)

```bash
brew install ollama            # or the app from ollama.com
ollama serve &                 # skip if the Ollama app is already running
ollama pull qwen2.5:7b-instruct

git clone https://github.com/shashwat01mishra/memory-correction-bench && cd memory-correction-bench
python3 -m venv .venv && source .venv/bin/activate && pip install numpy
```

The reader needs only `numpy` and the files already in `results/`; Mem0 is not needed for this study.

## 1. Phase 1: reference values (~10 min), then a manual check

```bash
python -m mcb.reader extract
python -m mcb.reader show-values | less
```

Each question shows the gold answer and the model's extracted `old` / `new` values. For CURRENT questions, `old` must be the outdated value (e.g. 27:12 for the 5K question); for PAST questions, `new` must be the later value. Wrong values are fixed before any answers exist, and each fix is logged:

```bash
python -m mcb.reader fix 6a1eabeb old "27:12"
```

Then freeze them. `read` refuses to run until this commit exists:

```bash
git add results/reader/values.json results/reader/calls.jsonl
git commit -m "Study 2: freeze reference values (before reader runs)" && git push
```

## 2. Phases 2–3: answers and grading (~1–1.5 h, can run unattended)

```bash
python -m mcb.reader read      # resumable: if it stops, run it again
python -m mcb.reader judge
```

## 3. Blind audit (by hand, no AI, ~15 min)

```bash
python -m mcb.reader audit
```

Shows 30 answers, one at a time, **without** the judge's label; the auditor types c / s / t / h / o. Agreement must be ≥ 80 % for the preregistered verdicts to count.

## 4. Report and push

```bash
python -m mcb.reader report        # writes results/reader/REPORT.md
git add results/reader && git commit -m "Study 2: reader results" && git push
```

`PREREGISTRATION_READER.md` lists what each outcome supports.
