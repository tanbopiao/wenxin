#!/usr/bin/env python
"""Pre-download the HuggingFace models used by the test suite.

The pinned transformers (<4.21) and huggingface_hub can no longer resolve
downloads from huggingface.co: the Hub now answers legacy clients with a
relative redirect that old code cannot follow (requests raises
``MissingSchema``). We populate the local cache with a modern client before
the constrained environment is installed, so the tests can run with
``TRANSFORMERS_OFFLINE=1`` and hit the cache instead of the network.

Run with the *system* Python (a modern huggingface_hub is installed on the
fly); the cache location is the default ``~/.cache/huggingface``, which the
test virtualenv also reads.
"""

import subprocess
import sys

# Keep in sync with the model identifiers referenced by tests/ (core) and
# allennlp-models tests. Only the files the PyTorch stack needs are fetched.
SNAPSHOT_PATTERNS = [
    "*.json",
    "*.txt",
    "*.model",
    "pytorch_model.bin",
    "tokenizer*",
    "vocab*",
    "merges*",
    "spiece*",
    "sentencepiece*",
]

MODELS = [
    "bert-base-cased",
    "bert-base-uncased",
    "roberta-base",
    "distilbert-base-uncased",
    "distilbert-base-german-cased",
    "sshleifer/tiny-gpt2",
    "sshleifer/bart-tiny-random",
    "t5-small",
    "google/reformer-crime-and-punishment",
    "google/electra-base-generator",
    "facebook/bart-large",
    "epwalsh/bert-xsmall-dummy",
]


def main() -> int:
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--quiet", "--upgrade", "huggingface_hub"],
        check=True,
    )
    from huggingface_hub import snapshot_download

    failed = []
    for model in MODELS:
        print(f"[prefetch] {model} ...", flush=True)
        try:
            snapshot_download(model, allow_patterns=SNAPSHOT_PATTERNS)
        except Exception as exc:  # noqa: BLE001 - report every failure, keep going
            print(f"[prefetch] FAILED {model}: {exc}", flush=True)
            failed.append(model)
    if failed:
        print(f"[prefetch] missing models: {', '.join(failed)}", flush=True)
        return 1
    print("[prefetch] all models cached", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
