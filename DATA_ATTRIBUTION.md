# Data attribution

This repository redistributes text from two datasets. Licences were checked at their sources on 2026-12-22.

## LongMemEval (cleaned)

- **Source:** [`xiaowu0162/longmemeval-cleaned`](https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned), revision `98d7416c24c778c2fee6e6f3006e7a073259d48f`; code at [xiaowu0162/LongMemEval](https://github.com/xiaowu0162/LongMemEval).
- **Cite:** Di Wu, Hongwei Wang, Wenhao Yu, Yuwei Zhang, Kai-Wei Chang, Dong Yu. *LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory.* [arXiv:2410.10813](https://arxiv.org/abs/2410.10813).
- **Licence:** MIT (full notice below).
- **Used in:** `results/raw/lme.jsonl.gz`, `results/study1_fidelity/d1/`, `results/ku_labels.json`, `results/reader/ku_meta.json`. These hold questions, answers and selected user messages, with our scores and labels added.
- The authors state that filler chat sessions come from ShareGPT and UltraChat. The licence above is the one the LongMemEval authors apply to their release; we did not check those upstream sources separately.

## MuSiQue

- **Source:** [StonyBrookNLP/musique](https://github.com/StonyBrookNLP/musique).
- **Cite:** Harsh Trivedi, Niranjan Balasubramanian, Tushar Khot, Ashish Sabharwal. *MuSiQue: Multihop Questions via Single-hop Question Composition.* TACL, 2022.
- **Licence:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Used in:** `results/raw/swaps.jsonl.gz`, `results/study1_fidelity/d2/`.
- **Changes made:** for 75 questions, passages were copied with a short tag added to the title, and in the "correction" copies a fact was deliberately replaced with a false one. **Do not treat those passages as factual.** The MuSiQue authors do not endorse this work.

## MIT notice for LongMemEval

    MIT License

    Copyright (c) 2024 Di Wu

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.
