# Personal Evaluator

**Yanzhen Luo · Independent software engineering project**

I developed Personal Evaluator with AI assistance so readers can trace each point in an AI test back to the prompt, the submitted answer and the scoring rule. The project includes the prompt sheet, the answer key, an offline Python scorer and a report from one recorded run. [Open the offline scoring report](Independent-Demo/report.html).

## One recorded run

On November 27, 2026, the Codex assistant in a fresh chat answered 16 short questions. The prompt sheet, answer key and Python scorer were prepared separately from the answering chat. The assistant read only the prompt sheet, worked from the information in each question and recorded one answer per item in order. It saved the complete response file before opening the key or running the scorer. The report preserves every submitted answer. [Prompt sheet](Independent-Demo/prompts-only.json) · [Original responses](Independent-Demo/responses.json)

| Dimension | Passed |
| --- | ---: |
| Contextual reading | 4 / 4 |
| Numeric reasoning | 4 / 4 |
| Instruction following | 4 / 4 |
| Evidence limits | 4 / 4 |
| **Total** | **16 / 16 (100%)** |

![Radar chart of the recorded first pass. All four dimensions reach the fourth ring, with four items passed out of four.](Independent-Demo/dimension-radar.svg)

The evidence questions test two different decisions. In E01, the label gives a kiln's maximum power and session length. Actual consumption is undetermined, and the assistant answered `UNKNOWN`. In E03, the constraints exclude two of three carts, so the assistant could identify the cart holding the tag and answered `east`. Both responses passed. [See the result for each prompt](Independent-Demo/dimension-scores.png).

Each item earns one point for a pass or zero for a miss. The overall percentage is the average of the four dimension percentages. With four items in each dimension, it also equals the fraction of all items passed. The scorer checks R01–R04 and E01–E04 after case and whitespace normalization. It compares numeric answers and three instruction answers exactly as strings. For I02 it parses JSON and compares the value, types and array order. [Answer key and rules](Independent-Demo/benchmark.json) · [Machine-readable item scores](Independent-Demo/scores.json)

One assistant answered one set of 16 fixed questions once. A single missed item would change a dimension score by 25 percentage points. Broader accuracy, variation across runs and comparisons with other assistants would require additional testing.

[Reproduce the score and verify the original responses](Independent-Demo/README.md).
