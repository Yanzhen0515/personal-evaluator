# Personal Evaluator

This independent, AI-assisted project preserves the assistant's first response to each of 16 prompts. [Open the item-by-item report](report.html).

The radar chart shows how many of the four prompts passed in each dimension. The item chart identifies the individual prompts. Both open locally after you extract the portfolio. [Four-axis radar chart](dimension-radar.svg) · [Item chart](dimension-scores.png)

## Run the scorer

Open a terminal in this folder. The following command was checked with Python 3.12 and uses only the standard library.

```sh
python evaluate.py score --benchmark benchmark.json --responses responses.json --output rescored.json
```

The program reads the saved responses and writes a new JSON report. Running the command again grades the same submission without making a model call. The expected result is 16 passes from 16 items, four passes in each dimension and an overall score of 100%. For a complete comparison, `rescored.json` should match the included [scored results](scores.json).

To draw the radar chart from the recomputed scores, run the command below. Each axis runs from zero at the center to four at the outer ring. The four vertices use the pass counts in `summary.dimensions`. [Chart code](plot_dimensions.py)

```sh
python -B plot_dimensions.py --scores rescored.json --output rescored-radar.svg
```

## Inspect the scoring inputs

| File | What it contains |
| --- | --- |
| [Prompt sheet](prompts-only.json) | The 16 IDs and prompts in the order presented to the assistant. |
| [Original responses](responses.json) | The subject, administration method and all 16 answers as submitted before scoring. |
| [Benchmark](benchmark.json) | Each prompt's dimension, expected answer, matching rule and rationale. |
| [Scorer](evaluate.py) | The offline implementation of the text, exact-string and JSON comparisons. |

The SHA-256 digest recorded when the first responses were saved is `53d2ae15fe5ef0ffae49a1994a8dd4f03378e96982034d5132d6383df42b4904`. On Windows, run `Get-FileHash .\responses.json -Algorithm SHA256` in PowerShell to check your copy.

To inspect the scorer's own tests, run `python -B -m unittest discover -s tests -v`. They use synthetic fixtures to check the comparison rules and file handling. [Scorer tests](tests/test_evaluate.py) · [Project context and limits of the recorded run](../README.md)
