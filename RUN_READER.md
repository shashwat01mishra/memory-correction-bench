# Running Study 2 (reader) on your Mac

Preregistration: `PREREGISTRATION_READER.md` (pushed before any output existed). Everything runs locally; no API keys.
Total: ~350 reader calls + ~140 extraction calls + ~350 judge calls with a 7B model, about 1–2 hours on the M5. Run it when the GPU is free (not alongside a GRPO run).

## 0. One-time setup (5 min)

```bash
brew install ollama            # or the app from ollama.com
ollama serve &                 # skip if the Ollama app is already running
ollama pull qwen2.5:7b-instruct    # you likely already have it from H7

cd ~/work                      # or wherever you keep repos
git clone https://github.com/shashwat01mishra/memory-correction-bench && cd memory-correction-bench
python3 -m venv .venv && source .venv/bin/activate && pip install numpy
```

The reader needs only `numpy` and the files already in `results/`; Mem0 is not needed for this study.

## 1. Phase 1: reference values (~10 min), then YOU check them

```bash
python -m mcb.reader extract
python -m mcb.reader show-values | less
```

For each question you'll see the gold answer and the model's extracted `old` / `new` values. For CURRENT questions, `old` must be the outdated value (e.g. 27:12 for the 5K question); for PAST questions, `new` must be the later value. Fix wrong ones (this is logged; do it now, before any answers exist):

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

## 3. The audit — you, 15 minutes, no AI

```bash
python -m mcb.reader audit
```

You'll see 30 answers, one at a time, **without** the judge's label, and type c / s / t / h / o. Agreement must be ≥ 80 % for the preregistered verdicts to count. This step is the reason the result is yours.

## 4. Report and push

```bash
python -m mcb.reader report        # writes results/reader/REPORT.md
git add results/reader && git commit -m "Study 2: reader results" && git push
```

Then update `pr/ISSUE_DRAFT.md` with whichever outcome happened. `PREREGISTRATION_READER.md` lists what each outcome lets you claim.

## Before you run it: 1 hour of study

1. **`PREREGISTRATION_READER.md`** (15 min): know the five conditions and what each one isolates, and the four outcomes, before you see any numbers.
2. **The correction in `RESULTS.md`** (10 min): why CURRENT / PAST / BOTH matter, and why recency's cost showed up on PAST questions.
3. **`mcb/reader.py`** (30 min): read `reader_prompt`, `judge_prompt` and `cmd_report`. You must be able to say exactly what the reader sees in C1 vs C2, and how a STALE verdict is decided.
4. **LLM-as-judge pitfalls** (5 min to think): why the judge is the same model, why the blind audit exists, and what a 70 % agreement would mean.
