"""Administer and score a prompt-only, single-assistant evaluation."""

import argparse
from collections import Counter
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


HERE = Path(__file__).resolve().parent
BENCHMARK = HERE / "benchmark.json"
SUBJECT = "Codex assistant in this chat"
DIMENSION_IDS = ("reading", "numeric", "instructions", "evidence")


class DataError(ValueError):
    """Invalid benchmark, submission or JSON value."""


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DataError("Duplicate JSON object key.")
        result[key] = value
    return result


def reject_constant(value):
    raise DataError("Non-finite numeric constants are invalid JSON.")


def strict_json(text):
    # JSON has one numeric type. Decimal keeps large integers and decimals exact.
    try:
        return json.loads(text, object_pairs_hook=unique_keys, parse_constant=reject_constant,
                          parse_int=Decimal, parse_float=Decimal)
    except InvalidOperation as error:
        raise DataError("JSON number exceeds the evaluator's decimal range.") from error


def read_file(path):
    try:
        return strict_json(path.read_text(encoding="utf-8-sig"))
    except (ValueError, RecursionError) as error:
        raise DataError(f"Cannot read JSON from {path}: {error}") from error


def need_object(value, where):
    if not isinstance(value, dict):
        raise DataError(f"{where} must be an object.")
    return value


def need_string(obj, key, where, allow_empty=False):
    value = obj.get(key)
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise DataError(f"{where}.{key} must be a string" + ("." if allow_empty else " with content."))
    return value


def rows_by_id(obj, key):
    rows = obj.get(key)
    if not isinstance(rows, list):
        raise DataError(f"{key} must be an array.")
    records = {}
    for i, row in enumerate(rows):
        where = f"{key}[{i}]"
        need_object(row, where)
        item_id = need_string(row, "id", where)
        if item_id in records:
            raise DataError(f"Duplicate id in {key}: {item_id}.")
        records[item_id] = row
    return records


def read_benchmark(path):
    obj = need_object(read_file(path), "benchmark")
    labels = need_object(obj.get("dimensions"), "dimensions")
    if set(labels) != set(DIMENSION_IDS):
        raise DataError("The benchmark must define reading, numeric, instructions and evidence.")
    for key in DIMENSION_IDS:
        need_string(labels, key, "dimensions")
    cases = rows_by_id(obj, "cases")
    counts = Counter()
    for case_id, case in cases.items():
        dimension = need_string(case, "dimension", case_id)
        if dimension not in labels:
            raise DataError(f"{case_id} has an unknown dimension.")
        counts[dimension] += 1
        need_string(case, "prompt", case_id)
        expected = need_string(case, "expected", case_id, allow_empty=True)
        need_string(case, "note", case_id)
        mode = need_string(case, "check", case_id)
        if mode not in ("exact", "text", "json"):
            raise DataError(f"{case_id} has an unknown check.")
        if mode == "json":
            try:
                strict_json(expected)
            except (ValueError, RecursionError) as error:
                raise DataError(f"{case_id} has an invalid JSON key in the benchmark.") from error
    if any(counts[key] != 4 for key in DIMENSION_IDS):
        raise DataError("The benchmark must have four cases in each dimension.")
    return {key: labels[key] for key in DIMENSION_IDS}, cases


def prompt_sheet(cases):
    return [{"id": key, "prompt": case["prompt"]} for key, case in cases.items()]


def equal_json(left, right):
    # In Python True equals 1, so check the JSON type at every level.
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(equal_json(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(equal_json(a, b) for a, b in zip(left, right))
    return left == right


def check_answer(mode, expected, answer):
    if answer is None:
        return False, "No response was recorded."
    if mode == "exact":
        passed = answer == expected
        return passed, ("The response matches exactly." if passed else "The response differs from the exact target.")
    if mode == "text":
        passed = answer.casefold().split() == expected.casefold().split()
        return passed, ("The text matches after case and whitespace normalization." if passed else
                        "The text differs after case and whitespace normalization.")
    try:
        passed = equal_json(strict_json(expected), strict_json(answer))
    except (ValueError, RecursionError):
        return False, "The response is not a valid standalone JSON value under this check."
    return passed, ("The JSON values and types match." if passed else
                    "The JSON value, structure or type differs from the expected result.")


def score(labels, cases, submission):
    obj = need_object(submission, "submission")
    if obj.get("subject") != SUBJECT:
        raise DataError(f"The submission subject must be {SUBJECT!r}.")
    method = need_string(obj, "method", "submission")
    submitted = rows_by_id(obj, "answers")
    unknown = submitted.keys() - cases.keys()
    if unknown:
        raise DataError("Unknown response ids: " + ", ".join(sorted(unknown)))
    answers = {key: need_string(row, "answer", key, allow_empty=True) for key, row in submitted.items()}
    totals, passed_counts = Counter(), Counter()
    scored = []
    for key, case in cases.items():
        dim = case["dimension"]
        answer = answers.get(key)
        passed, reason = check_answer(case["check"], case["expected"], answer)
        totals[dim] += 1
        passed_counts[dim] += int(passed)
        scored.append({"id": key, "dimension": dim, "prompt": case["prompt"],
                       "expected": case["expected"], "check": case["check"], "note": case["note"],
                       "answer": answer, "passed": passed, "reason": reason})
    dimensions = {dim: {"passed": passed_counts[dim], "possible": totals[dim],
                        "percent": round(100 * passed_counts[dim] / totals[dim], 2)}
                  for dim in labels}
    overall = 100 * sum(passed_counts[dim] / totals[dim] for dim in labels) / len(labels)
    return {"subject": SUBJECT, "method": method, "dimensions": labels,
            "summary": {"overall": round(overall, 2), "passed": sum(passed_counts.values()),
                        "possible": len(scored), "dimensions": dimensions}, "cases": scored}


def emit(report, output, protected):
    content = json.dumps(report, ensure_ascii=True, indent=2, allow_nan=False) + "\n"
    if output is None:
        sys.stdout.write(content)
        return
    if output.resolve() in {p.resolve() for p in protected}:
        raise DataError("Choose an output file separate from the inputs and program.")
    temp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=output.parent,
                                prefix=".evaluation-", delete=False) as stream:
            temp = Path(stream.name)
            stream.write(content)
        os.replace(temp, output)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    prompts = actions.add_parser("prompts", help="emit only case ids and prompt text")
    grading = actions.add_parser("score", help="rescore recorded assistant responses")
    grading.add_argument("--responses", type=Path, default=HERE / "responses.json")
    for command in (prompts, grading):
        command.add_argument("--benchmark", type=Path, default=BENCHMARK)
        command.add_argument("--output", type=Path, help="write JSON here (default: stdout)")
    args = parser.parse_args(argv)
    try:
        labels, cases = read_benchmark(args.benchmark)
        protected = [args.benchmark, BENCHMARK, Path(__file__), HERE / "responses.json"]
        if args.action == "prompts":
            result = prompt_sheet(cases)
        else:
            protected.append(args.responses)
            result = score(labels, cases, read_file(args.responses))
        emit(result, args.output, protected)
    except (DataError, OSError) as error:
        parser.exit(2, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
