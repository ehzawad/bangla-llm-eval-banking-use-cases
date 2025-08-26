#!/usr/bin/env python3

import os
import glob
import json
from datetime import datetime
from typing import Any, Dict, List, Tuple

from credit_card_activation_agent import credit_card_activation_agent
from evals.seven_dimension_evaluators import (
    conversation_fluency_evaluator,
    tool_calling_performance_evaluator,
    guardrails_compliance_evaluator,
    edge_case_handling_evaluator,
    instruction_adherence_evaluator,
    language_proficiency_evaluator,
    task_execution_accuracy_evaluator,
    goal_completion_evaluator,
)
from evaluation_rubric import EvaluationRubric


def load_dataset_files(dataset_dir: str) -> List[str]:
    files = sorted(glob.glob(os.path.join(dataset_dir, "*.json")))
    return files


def evaluate_example(example: Dict[str, Any]) -> Dict[str, Any]:
    inputs = example.get("inputs", {})
    expected_output = example.get("expected_output", {})
    metadata = example.get("metadata", {})

    # Invoke agent
    result = credit_card_activation_agent(inputs)

    # Run evaluators (LLM-based evaluators will gracefully degrade if API not available)
    evals: Dict[str, Dict[str, Any]] = {}
    evals["conversation_fluency"] = conversation_fluency_evaluator(result, expected_output)
    evals["tool_calling_performance"] = tool_calling_performance_evaluator(result, expected_output)
    evals["guardrails_compliance"] = guardrails_compliance_evaluator(result, expected_output)
    evals["edge_case_handling"] = edge_case_handling_evaluator(result, expected_output)
    evals["instruction_adherence"] = instruction_adherence_evaluator(result, expected_output)
    evals["language_proficiency"] = language_proficiency_evaluator(result, expected_output)
    evals["task_execution_accuracy"] = task_execution_accuracy_evaluator(result, expected_output)

    # Deterministic, non-LLM evaluator using dataset expectations
    evals["goal_completion"] = goal_completion_evaluator(result, expected_output)

    # Use rubric to compute weighted score (and persist richer info)
    rubric = EvaluationRubric()
    rubric_eval = rubric.evaluate_case(result, expected_output, metadata)
    overall = float(rubric_eval.get("weighted_score", 0.0))

    return {
        "agent_result": result,
        "evaluations": evals,
        "overall_score": overall,
        "rubric": rubric_eval,
        "expected_output": expected_output,
        "metadata": metadata,
    }


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def main() -> int:
    dataset_dir = os.path.join("datasets", "cc_activation")
    files = load_dataset_files(dataset_dir)
    if not files:
        print("No dataset files found under datasets/cc_activation")
        return 1

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = os.path.join("outputs", f"eval_{ts}")
    ensure_dir(out_dir)

    per_case_path = os.path.join(out_dir, "per_case.jsonl")
    summary_path = os.path.join(out_dir, "summary.json")
    by_dataset_dir = os.path.join(out_dir, "by_dataset")
    ensure_dir(by_dataset_dir)

    total_cases = 0
    aggregate_scores: List[float] = []
    dataset_summaries: List[Dict[str, Any]] = []

    with open(per_case_path, "w", encoding="utf-8") as fout:
        for fp in files:
            with open(fp, "r", encoding="utf-8") as f:
                examples = json.load(f)
            dataset_name = os.path.splitext(os.path.basename(fp))[0]
            dataset_scores: List[float] = []
            ds_out_path = os.path.join(by_dataset_dir, f"{dataset_name}.jsonl")
            ds_summary_path = os.path.join(by_dataset_dir, f"{dataset_name}__summary.json")
            ds_fout = open(ds_out_path, "w", encoding="utf-8")

            for idx, ex in enumerate(examples):
                total_cases += 1
                evaluated = evaluate_example(ex)
                dataset_scores.append(evaluated.get("overall_score", 0.0))
                aggregate_scores.append(evaluated.get("overall_score", 0.0))

                record = {
                    "dataset": dataset_name,
                    "index": idx,
                    "overall_score": evaluated.get("overall_score", 0.0),
                    "expected_output": ex.get("expected_output", {}),
                    "metadata": ex.get("metadata", {}),
                    "agent_status": evaluated.get("agent_result", {}).get("final_state", {}).get("status", "unknown"),
                    "dimension_scores": {k: v.get("score") for k, v in evaluated.get("evaluations", {}).items()},
                    "dataset_file": fp,
                }
                fout.write(json.dumps(record, ensure_ascii=False) + "\n")
                ds_fout.write(json.dumps(record, ensure_ascii=False) + "\n")

            ds_summary = {
                "dataset": dataset_name,
                "num_cases": len(examples),
                "avg_score": (sum(dataset_scores) / len(dataset_scores)) if dataset_scores else 0.0,
            }
            dataset_summaries.append(ds_summary)
            print(f"Completed {dataset_name}: {ds_summary['num_cases']} cases, avg_score={ds_summary['avg_score']:.3f}")
            ds_fout.close()
            with open(ds_summary_path, "w", encoding="utf-8") as dsf:
                json.dump(ds_summary, dsf, ensure_ascii=False, indent=2)

    overall_avg = (sum(aggregate_scores) / len(aggregate_scores)) if aggregate_scores else 0.0
    summary = {
        "total_datasets": len(files),
        "total_cases": total_cases,
        "overall_avg_score": overall_avg,
        "datasets": dataset_summaries,
        "timestamp": ts,
    }

    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"\nWrote per-case results to: {per_case_path}")
    print(f"Wrote summary to:       {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


