"""bench.report のJSONから単一ファイルのHTMLダッシュボードを生成する。"""

import argparse
import json
import math
from collections import defaultdict
from decimal import Decimal
from html import escape
from pathlib import Path
from statistics import median
from string import Template
from tempfile import NamedTemporaryFile
from textwrap import wrap

PALETTE = ("#087568", "#a54426", "#2856a2", "#754887", "#746013", "#4f667a")
IDENTITY = ("response_model", "model", "agent", "client", "client_version")
METRICS = ("median_minutes", "median_input_tokens", "median_output_tokens")
TRACK_LABELS = {
    "algorithm_debug": "Algorithm debug",
    "integration_debug": "Integration debug",
    "feature_implementation": "Feature implementation",
}


def _invalid_constant(value):
    raise ValueError(f"invalid JSON number: {value}")


def load_results(source):
    # bench.report は空の集計で "no runs" を返す。
    if source.strip() == "no runs":
        return []
    rows = json.loads(source, parse_float=Decimal, parse_constant=_invalid_constant)
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("expected a JSON array of bench.report rows")
    return rows


def _label(row, field, required=False):
    value = row.get(field)
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value):
        expected = "a non-empty string" if required else "a string or null"
        raise ValueError(f"{field} must be {expected}")
    return value


def _catalog_tracks(document):
    if not isinstance(document, dict) or not isinstance(document.get("cases"), list):
        raise ValueError("catalog must contain a cases array")
    tracks = {}
    for case in document["cases"]:
        if not isinstance(case, dict):
            raise ValueError("catalog cases must be objects")
        case_id = _label(case, "id", required=True)
        if case_id in tracks:
            raise ValueError("duplicate case ID in catalog")
        track = _label(case, "track", required=True)
        tracks[case_id] = TRACK_LABELS.get(track, track)
    return tracks


def _normalize(row, tracks):
    if not isinstance(row, dict):
        raise ValueError("expected a report row object")
    case_id = _label(row, "case_id", required=True)
    identity = tuple(_label(row, field, required=field == "agent") for field in IDENTITY)
    category = _label(row, "category") or tracks.get(case_id, case_id)
    counts = {field: row.get(field) for field in ("pass", "scored", "runs")}
    for field, value in counts.items():
        if type(value) is not int or value < 0:
            raise ValueError(f"{field} must be a non-negative integer")
    if not counts["pass"] <= counts["scored"] <= counts["runs"]:
        raise ValueError("expected pass <= scored <= runs")
    # 印の欄がない行と、1 件も検査していない行(flagged は null)は 0 件として足す。
    checked = 0 if row.get("review_checked") is None else row["review_checked"]
    flagged = row.get("review_flagged")
    if flagged is None and checked == 0:
        flagged = 0
    for field, value in (("review_checked", checked), ("review_flagged", flagged)):
        if type(value) is not int or value < 0:
            raise ValueError(f"{field} must be a non-negative integer")
        counts[field] = value
    if not counts["review_flagged"] <= counts["review_checked"] <= counts["runs"]:
        raise ValueError("expected review_flagged <= review_checked <= runs")

    values = []
    for field in METRICS:
        value = row.get(field)
        if value is None:
            values.append(None)
            continue
        # 古い集計には null やキーの欠落がある。明示された 0 は実測値として扱う。
        valid_type = type(value) in (int, float, Decimal) if field == "median_minutes" else type(value) is int
        if not valid_type:
            raise ValueError(f"{field} must be a non-negative number of the expected type")
        number = Decimal(str(value))
        if not number.is_finite() or number < 0 or number.adjusted() > 308:
            raise ValueError(f"{field} is out of range")
        values.append(number)
    return identity, category, case_id, {**counts, **dict(zip(METRICS, values))}


def _counts(rows):
    return sum(row["pass"] for row in rows), sum(row["scored"] for row in rows)


def _rate(passed, scored):
    if not scored:
        return "—"
    return f"{passed / scored:.1%} · {passed}/{scored}"


def _review(rows):
    """人の確認が要る印が付いた run の件数。検査した run がなければ空文字。"""
    checked = sum(row["review_checked"] for row in rows)
    flagged = sum(row["review_flagged"] for row in rows)
    return escape(f"review flags {flagged}/{checked} runs") if checked else ""


def _small(text):
    return f"<small>{text}</small>" if text else ""


def _metric(value, measured, total, unit=""):
    if value is None:
        return f"— <small>{measured}/{total} cases</small>"
    if value >= 10 ** 9:
        return f"{value:.3g}{unit} <small>{measured}/{total} cases</small>"
    return f"{value:,.1f}{unit} <small>{measured}/{total} cases</small>"


def _configuration_metrics(rows):
    scored = [row for row in rows if row["scored"]]
    times = [row["median_minutes"] * 60 for row in scored if row["median_minutes"] is not None]
    token_rows = [row for row in scored if all(row[field] is not None for field in METRICS[1:])]
    passed, _ = _counts(token_rows)
    estimated_tokens = sum(
        (row["median_input_tokens"] + row["median_output_tokens"]) * row["scored"] for row in token_rows
    )
    return (
        _metric(median(times) if times else None, len(times), len(scored), " s"),
        _metric(estimated_tokens / passed if passed else None, len(token_rows), len(scored)),
    )


def _model(identity):
    observed, requested, *_ = identity
    return escape(observed.strip() or requested.strip() or "Unknown model")


def _configuration(identity):
    observed, requested, agent, client, version = identity
    client_label = escape(" ".join(part for part in (client.strip(), version.strip()) if part) or "—")
    model_detail = f" · Requested {escape(requested)}" if requested.strip() and observed != requested else ""
    if not requested.strip():
        model_detail += " · Requested model unrecorded"
    if not observed.strip():
        model_detail += " · Response model unrecorded"
    return f"{escape(agent.strip() or 'Unnamed agent')}{model_detail}", client_label


def _overview(groups):
    lines = []
    for identity, rows in groups.items():
        passed, scored = _counts(rows)
        unscored = sum(row["runs"] - row["scored"] for row in rows)
        latency, tokens = _configuration_metrics(rows)
        details, client = _configuration(identity)
        lines.append(
            f'<tr><th scope="row">{_model(identity)}<small>{details}</small></th><td>{client}</td>'
            f'<td>{_rate(passed, scored)}{_small(_review(rows))}</td>'
            f'<td>{unscored}</td><td>{latency}</td><td>{tokens}</td></tr>'
        )
    return "\n".join(lines)


def _series_label(identity):
    details, client = _configuration(identity)
    return f"{_model(identity)} · {details} · {client}"


def _category_bars(categories, series, reviews):
    blocks = []
    for position, category in enumerate(categories):
        bars = []
        for identity, (color, values) in series.items():
            passed, scored = values[position]
            review = _small(reviews[identity][position])
            label = _series_label(identity)
            meter = f'<meter aria-hidden="true" max="1" value="{passed / scored:.6f}"></meter>' if scored else ""
            bars.append(
                f'<li style="--series:{color}"><span>{label}</span>'
                f'<span class="value">{_rate(passed, scored) if scored else "Unscored"}{review}</span>{meter}</li>'
            )
        blocks.append(f'<div class="category"><h3>{escape(category)}</h3><ul>{"".join(bars)}</ul></div>')
    return "\n".join(blocks)


def _radar(categories, series, reviews):
    if len(categories) < 3:
        return '<p class="chart-note">The radar needs at least three categories.</p>'
    angles = [math.tau * index / len(categories) for index in range(len(categories))]

    def point(index, factor):
        angle = angles[index]
        return f"{270 + 113 * factor * math.sin(angle):.2f},{182 - 113 * factor * math.cos(angle):.2f}"

    elements = [
        '<svg viewBox="0 0 540 364" role="img" aria-labelledby="radar-title">',
        '<title id="radar-title">Category pass@1 from 0% at the center to 100% at the outer ring</title>',
    ]
    for scale in (0.25, 0.5, 0.75, 1.0):
        points = " ".join(point(index, scale) for index in range(len(categories)))
        elements.append(f'<polygon class="radar-grid" points="{points}"/>')
    for index, category in enumerate(categories):
        x, y = point(index, 1).split(",")
        elements.append(f'<line class="radar-grid" x1="270" y1="182" x2="{x}" y2="{y}"><title>{escape(category)}</title></line>')
        if len(categories) <= 8:
            x, y = point(index, 1.19).split(",")
            position = math.sin(angles[index])
            anchor = "start" if position > 0.2 else "end" if position < -0.2 else "middle"
            lines = wrap(category, width=17, max_lines=2, placeholder="…")
            spans = "".join(
                f'<tspan x="{x}" dy="{14 if offset else 0}">{escape(line)}</tspan>'
                for offset, line in enumerate(lines)
            )
            elements.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}"><title>{escape(category)}</title>{spans}</text>')

    for index, (identity, (color, values)) in enumerate(series.items()):
        label = _series_label(identity)
        cycle = index // len(PALETTE)
        dash = f"stroke-dasharray:{3 + cycle * 3} 3" if cycle else ""
        style = f"--series:{color};{dash}"
        points = [point(index, passed / scored) if scored else "" for index, (passed, scored) in enumerate(values)]
        if all(points):
            elements.append(f'<polygon class="radar-series" style="{style}" points="{" ".join(points)}"><title>{label}</title></polygon>')
        else:
            for first, second in zip(points, points[1:] + points[:1]):
                if first and second:
                    elements.append(f'<polyline class="radar-series" style="{style}" points="{first} {second}"><title>{label}</title></polyline>')
        for position, coordinates in enumerate(points):
            if coordinates:
                x, y = coordinates.split(",")
                info = f"{label} · {escape(categories[position])} · {_rate(*values[position])}"
                if reviews[identity][position]:
                    info += f" · {reviews[identity][position]}"
                elements.append(f'<circle fill="{color}" cx="{x}" cy="{y}" r="3.5"><title>{info}</title></circle>')
    caption = ('<p class="chart-note">Axes follow the bar categories clockwise from the top. Each ring adds '
               '25 percentage points. Gaps indicate missing scores.</p>')
    return "\n".join([*elements, "</svg>", caption])


def build_html(rows, tracks=None, note=""):
    """JSON行を表示用フィールドに絞り、HTMLへ変換する。"""
    if not isinstance(rows, list):
        raise ValueError("expected a list of report rows")
    groups = defaultdict(list)
    by_category = defaultdict(list)
    seen = set()
    case_categories = {}
    for index, raw in enumerate(rows, start=1):
        try:
            identity, category, case_id, row = _normalize(raw, tracks or {})
            if (identity, case_id) in seen:
                raise ValueError("duplicate report row for case and configuration")
            if case_categories.setdefault(case_id, category) != category:
                raise ValueError("inconsistent category for case")
        except ValueError as exc:
            raise ValueError(f"row {index}: {exc}") from exc
        seen.add((identity, case_id))
        groups[identity].append(row)
        by_category[identity, category].append(row)

    groups = dict(sorted(groups.items(), key=lambda entry: (entry[0][0] or entry[0][1], entry[0])))
    categories = sorted(set(case_categories.values()))
    series = {
        identity: (PALETTE[index % len(PALETTE)], [_counts(by_category[identity, cat]) for cat in categories])
        for index, identity in enumerate(groups)
    }
    reviews = {
        identity: [_review(by_category[identity, category]) for category in categories]
        for identity in groups
    }
    template = Template(Path(__file__).with_name("dashboard_template.html").read_text(encoding="utf-8"))
    source_note = f'<p class="source-note">{escape(note)}</p>' if note else ""
    if not groups:
        return template.substitute(note=source_note, content='<p class="empty">No results to display.</p>')
    return template.substitute(
        note=source_note,
        content=_dashboard_content(_overview(groups), _radar(categories, series, reviews),
                                   _category_bars(categories, series, reviews)),
    )


def _dashboard_content(overview, radar, bars):
    return f"""
<section aria-labelledby="overview">
  <h2 id="overview">Model overview</h2>
  <div class="table-wrap" role="region" aria-labelledby="overview" tabindex="0">
    <table>
      <thead><tr><th scope="col">Model / configuration</th><th scope="col">Client</th>
        <th scope="col">Pass@1 · scored</th><th scope="col">Unscored</th>
        <th scope="col">Median case latency</th><th scope="col">Estimated tokens / pass</th></tr></thead>
      <tbody>{overview}</tbody>
    </table>
  </div>
  <p class="table-hint">Scroll the table to see all metrics.</p>
</section>
<section aria-labelledby="categories">
  <h2 id="categories">Category pass@1</h2>
  <div class="charts">
    <div class="radar">
      {radar}
    </div>
    <div class="bars">{bars}</div>
  </div>
</section>
<details>
  <summary>Metric definitions</summary>
  <p><strong>Pass@1</strong> is passes divided by scored attempts. Task failures and invalid submissions count as scored.
    Infrastructure errors and incomplete runs are shown as unscored.</p>
  <p><strong>Latency</strong> is the median of available case-level median durations in seconds. The source rounds case medians to 0.1 minutes.</p>
  <p><strong>Token efficiency</strong> (estimated tokens per pass) sums (median input + median output) × scored attempts over cases with both medians,
    then divides by passes in the same cases. This uses case medians for all scored attempts in those cases.
    A dash marks an undefined value. Cache reads are recorded separately by some clients.
    Token accounting can vary by client. Coverage counts cases with the required metrics out of cases with scored attempts.</p>
  <p>Each row represents a model and client configuration. Comparisons depend on the input suite, grader, execution conditions and case coverage.</p>
</details>
"""


def _write_report(destination, document):
    temporary = NamedTemporaryFile(dir=destination.parent, delete=False)
    scratch = Path(temporary.name)
    try:
        with temporary:
            temporary.write(document)
        scratch.replace(destination)
    finally:
        scratch.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Build an offline HTML dashboard from bench.report JSON.")
    parser.add_argument("--input", required=True, type=Path, help="bench.report --format json output")
    parser.add_argument("--out", required=True, type=Path, help="destination HTML file")
    parser.add_argument("--catalog", type=Path, help="optional case catalog for track/category labels")
    parser.add_argument("--note", default="", help="optional data provenance sentence")
    args = parser.parse_args()
    try:
        if args.out.exists() and any(
            source is not None and args.out.samefile(source) for source in (args.input, args.catalog)
        ):
            raise ValueError("output cannot be the input or catalog file")
        rows = load_results(args.input.read_text(encoding="utf-8"))
        tracks = _catalog_tracks(json.loads(args.catalog.read_text(encoding="utf-8"))) if args.catalog else {}
        html = build_html(rows, tracks, args.note).encode("utf-8")
        _write_report(args.out, html)
    except (OSError, ValueError, ArithmeticError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
