"""Offline MiniLM replay using the cached SentenceTransformer model files."""
import os
from pathlib import Path


MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
DEFAULT_SNAPSHOT = Path.home() / ".cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots" / MODEL_REVISION


def encode(texts):
    import torch
    from transformers import AutoModel, AutoTokenizer

    snapshot = Path(os.environ.get("MCB_MINILM_SNAPSHOT", DEFAULT_SNAPSHOT))
    if not snapshot.is_dir():
        raise FileNotFoundError(f"Existing MiniLM snapshot required: {snapshot}")
    torch.set_num_threads(6)
    tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True)
    model = AutoModel.from_pretrained(snapshot, local_files_only=True).eval()
    # SentenceTransformer modules: Transformer (256 tokens), mean pooling, L2 normalize.
    # Length sorting limits padding without changing the text-to-vector mapping.
    texts = sorted(set(texts), key=lambda t: (len(t), t))
    vectors = {}
    with torch.inference_mode():
        for start in range(0, len(texts), 64):
            batch = texts[start:start + 64]
            tokens = tokenizer([t.strip() for t in batch], padding=True, truncation=True,
                               max_length=256, return_tensors="pt")
            states = model(**tokens).last_hidden_state
            mask = tokens.attention_mask.unsqueeze(-1)
            means = (states * mask).sum(1) / mask.sum(1).clamp(min=1)
            normalized = torch.nn.functional.normalize(means, p=2, dim=1).numpy()
            vectors.update(zip(batch, normalized))
            if start % 1024 == 0:
                print(f"MiniLM replay: {start + len(batch)}/{len(texts)}", flush=True)
    return vectors
