#!/usr/bin/env python3

import glob
import os
import time
from datetime import datetime

try:
    from langsmith import Client, evaluate
except Exception:
    Client = None
    evaluate = None

from credit_card_activation_agent import (
    credit_card_activation_agent,
    credit_card_activation_agent_gpt5,
    credit_card_activation_agent_gpt5_nano,
)
from evals import (
    conversation_fluency_evaluator,
    tool_calling_performance_evaluator,
    guardrails_compliance_evaluator,
    edge_case_handling_evaluator,
    instruction_adherence_evaluator,
    language_proficiency_evaluator,
    task_execution_accuracy_evaluator,
)
from evals.seven_dimension_evaluators import goal_completion_evaluator


def dataset_name_for_file(path: str) -> str:
    base = os.path.splitext(os.path.basename(path))[0]
    if base.startswith("cc_activation_set_"):
        suffix = base.split("cc_activation_set_")[-1]
        return f"cc_activation.set_{suffix}"
    return f"cc_activation.{base}"


def main() -> int:
    if not os.getenv("LANGSMITH_API_KEY") or Client is None or evaluate is None:
        print("LangSmith not configured. Set LANGSMITH_API_KEY and install langsmith.")
        return 1

    dataset_dir = os.path.join("datasets", "cc_activation")
    files = sorted(glob.glob(os.path.join(dataset_dir, "*.json")))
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
        print("No dataset files found.")
        return 1

    client = Client()
    evaluators = [
        conversation_fluency_evaluator,
        tool_calling_performance_evaluator,
        guardrails_compliance_evaluator,
        edge_case_handling_evaluator,
        instruction_adherence_evaluator,
        language_proficiency_evaluator,
        task_execution_accuracy_evaluator,
        goal_completion_evaluator,
    ]

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    exp_prefix = os.getenv("LS_EXPERIMENT_PREFIX", "cc-activation")

    for fp in files:
        dataset_name = dataset_name_for_file(fp)
        if not client.has_dataset(dataset_name=dataset_name):
            print(f"Dataset not found: {dataset_name}. Run upload_cc_activation_datasets.py first.")
            continue

        for fn, tag in [
            (credit_card_activation_agent_gpt5, "gpt5"),
            (credit_card_activation_agent, "gpt5-mini"),
            (credit_card_activation_agent_gpt5_nano, "gpt5-nano"),
        ]:
            name = f"{exp_prefix}-{dataset_name}-{ts}-{tag}"
            result = evaluate(
                fn,
                data=dataset_name,
                evaluators=evaluators,
                experiment_prefix=name,
                description=f"ক্রেডিট কার্ড অ্যাক্টিভেশন — {dataset_name} — {tag}",
                max_concurrency=int(os.getenv("LS_MAX_CONCURRENCY", "6")),
                metadata={
                    "domain": "credit_card_activation",
                    "language": "bengali",
                    "dimensions": 7,
                    "conversation": "multi_turn",
                    "model_variant": tag,
                },
            )
            print(f"Created: {result.experiment_name}")
            time.sleep(1)

    print("Submitted all LangSmith evaluations.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


