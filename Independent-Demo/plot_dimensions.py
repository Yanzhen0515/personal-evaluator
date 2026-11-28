"""Draw the four-axis profile of a recorded Codex evaluation."""

import argparse
from html import escape
import json
from pathlib import Path

from evaluate import DIMENSION_IDS


HERE = Path(__file__).resolve().parent
CENTER = (275, 130)
RADIUS = 79
# The axes run clockwise from the top, in benchmark order.
AXES = ((0, -1), (1, 0), (0, 1), (-1, 0))
LABELS = ((275, 17, "middle"), (367, 127, "start"),
          (275, 238, "middle"), (183, 127, "end"))


def points_for(counts):
    return [(CENTER[0] + dx * RADIUS * count / 4, CENTER[1] + dy * RADIUS * count / 4)
            for (dx, dy), count in zip(AXES, counts)]


def polygon(points):
    return " ".join(f"{x:g},{y:g}" for x, y in points)


def render_chart(scores):
    labels = scores["dimensions"]
    results = scores["summary"]["dimensions"]
    counts = []
    for key in DIMENSION_IDS:
        row = results[key]
        if row["possible"] != 4 or type(row["passed"]) is not int or not 0 <= row["passed"] <= 4:
            raise ValueError(f"Expected a pass count out of four for {key}.")
        counts.append(row["passed"])

    details = ". ".join(f"{labels[key]} {count} of 4" for key, count in zip(DIMENSION_IDS, counts))
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="550" height="276" viewBox="0 0 550 276" '
        'role="img" aria-labelledby="title description" font-family="Arial, Helvetica, sans-serif">',
        '<title id="title">First-pass results by dimension</title>',
        f'<desc id="description">Each ring represents one passed item. {escape(details)}.</desc>',
        '<rect width="550" height="276" fill="#f5f9f8"/>',
    ]
    for level in range(1, 5):
        ring = polygon(points_for([level] * 4))
        svg.append(f'<polygon points="{ring}" fill="none" stroke="#b8c9c8" stroke-width="1"/>')
    svg.append('<path d="M275 51V209 M196 130H354" stroke="#bdcecb" fill="none"/>')
    profile = points_for(counts)
    svg.append(f'<polygon id="first-pass" points="{polygon(profile)}" fill="#006b65" '
               'fill-opacity=".10" stroke="#006b65" stroke-width="2.5" stroke-linejoin="round"/>')
    for x, y in profile:
        svg.append(f'<rect x="{x - 3.5:g}" y="{y - 3.5:g}" width="7" height="7" fill="#006b65"/>')
    for key, count, (x, y, anchor) in zip(DIMENSION_IDS, counts, LABELS):
        svg.extend([
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="16" font-weight="bold" '
            f'fill="#172f34">{escape(labels[key])}</text>',
            f'<text x="{x}" y="{y + 20}" text-anchor="{anchor}" font-size="16" '
            f'fill="#006b65">{count} / 4</text>',
        ])
    svg.append("</svg>")
    return "\n".join(svg) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores", type=Path, default=HERE / "scores.json")
    parser.add_argument("--output", type=Path, default=HERE / "dimension-radar.svg")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".svg" or args.scores.resolve() == args.output.resolve():
        parser.error("Choose a separate .svg file for the chart.")
    try:
        scores = json.loads(args.scores.read_text(encoding="utf-8-sig"))
        svg = render_chart(scores)
        args.output.write_bytes(svg.encode("utf-8"))
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
