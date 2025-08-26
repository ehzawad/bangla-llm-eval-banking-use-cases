#!/usr/bin/env python3

import glob
import json
import os
from typing import List, Dict, Any

try:
    from langsmith import Client
except Exception:
    Client = None  # type: ignore


def load_examples_from_file(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def dataset_name_for_file(path: str) -> str:
    base = os.path.splitext(os.path.basename(path))[0]
    
    if base.startswith("cc_activation_set_"):
        suffix = base.split("cc_activation_set_")[-1]
        return f"cc_activation.set_{suffix}"
    return f"cc_activation.{base}"


def upload_dataset(client: Client, dataset_name: str, examples: List[Dict[str, Any]]) -> None:
    if os.getenv("DRY_RUN"):
        print(f"[DRY_RUN] Would create/update dataset: {dataset_name}")
        print(f"[DRY_RUN] Would upload {len(examples)} examples")
        return
    if not client.has_dataset(dataset_name=dataset_name):
        client.create_dataset(dataset_name=dataset_name, description="Credit card activation multi-turn dataset")
        print(f"Created dataset: {dataset_name}")
    else:
        print(f"Updating dataset: {dataset_name}")

    inputs = [ex.get("inputs", {}) for ex in examples]
    outputs = [ex.get("expected_output", {}) for ex in examples]
    metadata = [ex.get("metadata", {}) for ex in examples]

    client.create_examples(dataset_name=dataset_name, inputs=inputs, outputs=outputs, metadata=metadata)
    print(f"Uploaded {len(examples)} examples to {dataset_name}")


def main() -> int:
    dataset_dir = os.path.join("datasets", "cc_activation")
    files = sorted(glob.glob(os.path.join(dataset_dir, "*.json")))

    # Optional: restrict to a single file via env LS_ONLY_FILE, or by set suffixes via LS_DATASETS
    only_file = os.getenv("LS_ONLY_FILE")
    if only_file:
        files = [only_file] if os.path.isfile(only_file) else []
    else:
        only_sets = os.getenv("LS_DATASETS")
        if only_sets:
            wanted = {x.strip() for x in only_sets.split(",") if x.strip()}
            filtered = []
            for fp in files:
                base = os.path.splitext(os.path.basename(fp))[0]
                if base.startswith("cc_activation_set_"):
                    suffix = base.split("cc_activation_set_")[-1]
                    if suffix in wanted:
                        filtered.append(fp)
            files = filtered

    if not files:
        print("No dataset files found. Run: python create_cc_activation_datasets.py")
        return 1

    if os.getenv("DRY_RUN"):
        client = None
    else:
        if Client is None:
            print("LangSmith package not available. Install with: python3 -m pip install langsmith")
            return 1
        client = Client()
    for fp in files:
        name = dataset_name_for_file(fp)
        examples = load_examples_from_file(fp)
        upload_dataset(client, name, examples)

    print("All datasets uploaded")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


