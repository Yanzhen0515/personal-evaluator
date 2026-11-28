import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROGRAM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROGRAM))
from evaluate import DIMENSION_IDS, SUBJECT, DataError, check_answer, prompt_sheet, read_benchmark, score


def synthetic_benchmark():
    labels = {dim: dim.title() for dim in DIMENSION_IDS}
    cases = [{"id": f"{dim}-{n}", "dimension": dim, "prompt": f"Synthetic prompt {dim}-{n}",
              "expected": "A test key", "check": "exact", "note": "Synthetic note"}
             for dim in labels for n in range(4)]
    return {"dimensions": labels, "cases": cases}


def as_records(benchmark):
    return {record["id"]: record for record in benchmark["cases"]}


def submission(answers=()):
    return {"subject": SUBJECT, "method": "Unit test fixture", "answers": list(answers)}


class AnswerChecks(unittest.TestCase):
    def test_prompt_sheet_contains_only_id_and_prompt(self):
        records = as_records(synthetic_benchmark())
        prompts = prompt_sheet(records)
        self.assertEqual(len(prompts), 16)
        self.assertEqual([row["id"] for row in prompts], list(records))
        self.assertTrue(all(set(row) == {"id", "prompt"} for row in prompts))
        self.assertNotIn("test key", json.dumps(prompts))
        self.assertNotIn("Synthetic note", json.dumps(prompts))

    def test_normalization_is_used_only_for_text_mode(self):
        target, captured = "North Main", " north\tMAIN \n"
        self.assertTrue(check_answer("text", target, captured)[0])
        self.assertFalse(check_answer("exact", target, captured)[0])
        self.assertFalse(check_answer("text", target, "north-main")[0])
        self.assertTrue(check_answer("exact", captured, captured)[0])

    def test_json_uses_types_decimal_precision_array_order_and_unique_keys(self):
        target = '{"v":[1,true],"sum":0.125}'
        self.assertTrue(check_answer("json", target, '  {"sum":1.25e-1, "v": [1.0,true]} ')[0])
        for value in ('{"v":[true,1],"sum":0.125}', '{"v":[1,1],"sum":0.125}',
                      '{"v":["1",true],"sum":0.125}', '{"v":[1,true],"sum":0.12500000000000001}',
                      '{"v":[1,true],"sum":0,"sum":0.125}', '{"v":[1,true],"sum":NaN}',
                      '{"v":[1,true],"sum":Infinity}', '1e999999999999999999999999999999',
                      'Result: ' + target, target + ' ' + target):
            with self.subTest(value=value):
                self.assertFalse(check_answer("json", target, value)[0])

    def test_missing_and_empty_are_distinguishable_and_scored_against_fixed_denominators(self):
        benchmark = synthetic_benchmark()
        rows = as_records(benchmark)
        rows["reading-0"]["check"] = "text"
        captured = " A   TeST keY\n"
        result = score(benchmark["dimensions"], rows, submission([
            {"id": "reading-0", "answer": captured},
            {"id": "numeric-0", "answer": ""},
        ]))
        self.assertEqual(result["summary"]["overall"], 6.25)
        self.assertEqual(result["summary"]["passed"], 1)
        self.assertEqual(result["summary"]["possible"], 16)
        self.assertEqual(result["summary"]["dimensions"]["reading"],
                         {"passed": 1, "possible": 4, "percent": 25.0})
        rows = {row["id"]: row for row in result["cases"]}
        self.assertEqual(rows["reading-0"]["answer"], captured)
        self.assertIsNone(rows["reading-1"]["answer"])
        self.assertEqual(rows["numeric-0"]["answer"], "")
        self.assertFalse(rows["numeric-0"]["passed"])

    def test_rejects_foreign_subject_and_ambiguous_or_mistyped_response_entries(self):
        benchmark = synthetic_benchmark()
        records = as_records(benchmark)
        item = {"id": "reading-1", "answer": "X"}
        for bad in (submission([item, item]), submission([{"id": "unknown", "answer": "X"}]),
                    submission([{"id": "reading-1", "answer": 42}]), dict(submission(), subject="Other")):
            with self.subTest(bad=bad), self.assertRaises(DataError):
                score(benchmark["dimensions"], records, bad)

    def test_benchmark_requires_four_cases_in_all_dimensions_and_valid_json_keys(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "synthetic.json"
            for invalid in ("missing case", "bad JSON key", "wrong check"):
                benchmark = synthetic_benchmark()
                if invalid == "missing case":
                    benchmark["cases"].pop()
                elif invalid == "bad JSON key":
                    benchmark["cases"][0].update(check="json", expected='{"a":1,"a":2}')
                else:
                    benchmark["cases"][0]["check"] = "partial"
                path.write_text(json.dumps(benchmark), encoding="utf-8")
                with self.subTest(invalid=invalid), self.assertRaises(DataError):
                    read_benchmark(path)

    def test_cli_emits_blind_prompts_and_keeps_prior_report_when_submission_is_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            (work / "suite.json").write_text(json.dumps(synthetic_benchmark()), encoding="utf-8")
            cli = [sys.executable, "-B", str(PROGRAM / "evaluate.py")]
            blind = subprocess.run(cli + ["prompts", "--benchmark", "suite.json"], cwd=work, check=True,
                                   capture_output=True, text=True)
            self.assertEqual(json.loads(blind.stdout), prompt_sheet(as_records(synthetic_benchmark())))
            source, destination = work / "answers.json", work / "scores.json"
            source.write_text(json.dumps(submission()), encoding="utf-8")
            args = ["score", "--benchmark", "suite.json", "--responses", "answers.json"]
            subprocess.run(cli + args + ["--output", "scores.json"], cwd=work, check=True)
            previous = destination.read_bytes()
            self.assertEqual(json.loads(previous)["summary"]["overall"], 0)
            rejected = subprocess.run(cli + args + ["--output", "answers.json"], cwd=work,
                                      capture_output=True, text=True)
            self.assertEqual(rejected.returncode, 2)
            self.assertEqual(json.loads(source.read_bytes()), submission())
            source.write_text('{"answers":[],"answers":[]}', encoding="utf-8")
            failed = subprocess.run(cli + args + ["--output", "scores.json"], cwd=work,
                                    capture_output=True, text=True)
            self.assertEqual(failed.returncode, 2)
            self.assertIn("Duplicate JSON object key", failed.stderr)
            self.assertEqual(destination.read_bytes(), previous)


if __name__ == "__main__":
    unittest.main()
