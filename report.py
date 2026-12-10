"""Render the measured fixture evidence as a standalone, printable HTML report."""

from fractions import Fraction
from html import escape

from typography import html_font_css


def _text(value):
    return escape(str(value), quote=True)


def _code(value):
    return f"<code>{_text(value)}</code>"


def _link(row):
    return (
        f"{_code(row['source'])} "
        '<span class="arrow" aria-label="references">→</span> '
        f"{_code(row['target'])}"
    )


def _coverage(row):
    return f"{row['matched']:,} / {row['checked']:,}"


def _share(row):
    return Fraction(row["matched"], row["checked"]) if row["checked"] else None


def _candidate_finding(candidates):
    measured = [row for row in candidates if row["checked"]]
    if not measured:
        return (
            "Insufficient observations",
            "No populated diagnosis references were available for testing.",
        )
    best = _share(measured[0])
    if not best:
        return (
            "No matching candidate",
            "The populated diagnosis references have no matching encounter keys.",
        )
    leaders = [row for row in measured if _share(row) == best]
    if len(leaders) != 1:
        return (
            "Several mappings remain possible",
            "Multiple candidates share the highest observed coverage. Ask the source owner which field identifies the encounter.",
        )
    leader = leaders[0]
    return (
        _link(leader),
        f"{_coverage(leader)} populated diagnosis references match. "
        "Confirm what the field means with the source owner.",
    )


def _candidate_row(row):
    share = _share(row)
    rate = f"{float(share):.0%}" if share is not None else "—"
    samples = ", ".join(str(value) for value in row["orphans"])
    examples = _code(samples) if samples else ("None observed" if row["checked"] else "No observations")
    return (
        f'<tr><th scope="row">{_link(row)}</th>'
        f'<td data-label="Matched / checked">{_coverage(row)}</td>'
        f'<td data-label="Coverage">{rate}</td>'
        f'<td data-label="Nulls">{_text(row.get("nulls", "—"))}</td>'
        f'<td data-label="Unmatched keys">{examples}</td></tr>'
    )


def _evidence_row(row, expanded):
    statements = []
    for key, label in (
        ("sql", "Match coverage"),
        ("orphan_sql", "Unmatched key sample"),
        ("metadata_sql", "Declared key metadata"),
    ):
        if row.get(key):
            statements.append(
                f'<div class="query"><h3>{label}</h3>'
                f'<pre><code>{_text(row[key].strip())}</code></pre></div>'
            )
    kind = "Declared" if row["status"] == "declared" else "Candidate"
    return (
        f'<details{" open" if expanded else ""}>'
        f'<summary><span class="pair">{_link(row)}</span><span class="kind">{kind}</span></summary>'
        f'<div class="statements">{"".join(statements)}</div></details>'
    )


_STYLE = """
:root {
    color-scheme: dark;
    --paper: #000; --ink: #f7f7f7; --body: #d3d3d3; --quiet: #b4b4b4;
    --rule: #414141; --rule-strong: #767676; --surface: #141414; --panel: #0b0b0b;
    font: 16px/1.5 "Liberation Mono", monospace;
}
*, *::before, *::after {box-sizing: border-box}
body {margin: 0; background: var(--paper); color: var(--ink)}
body, code, pre, button, svg text {font-family: "Liberation Mono", monospace}
::selection {background: #fff; color: #000}
a {color: inherit; text-decoration-thickness: 1px; text-underline-offset: .25em}
a:focus-visible, summary:focus-visible {outline: 2px solid var(--ink); outline-offset: 3px}
.skip {position: absolute; left: .5rem; top: -6rem; padding: .5rem; z-index: 1; border-radius: 8px}
.skip:focus {top: .5rem; color: #000; background: #fff}
.wrap {width: min(1152px,calc(100% - 96px)); margin-inline: auto}
header {padding-top: 20px}
header .wrap {display: flex; justify-content: space-between; align-items: center; gap: 20px; min-height: 62px;
    padding: 10px 18px; border: 1px solid var(--rule-strong); border-radius: 18px; background: var(--surface)}
.brand {font-size: 16px; font-weight: 700; white-space: nowrap}
.brand .mark {background: var(--ink); color: var(--paper); padding: 4px 6px; margin-right: .55em; border-radius: 6px}
nav {display: flex; flex-wrap: wrap; gap: 3px}
nav a {text-decoration: none; color: var(--body); padding: 5px 10px; font-size: 14px; border-radius: 7px}
nav a:hover, nav a:focus-visible, summary:focus-visible,
body:not(:has(main section:target)) nav a[href="#overview"],
body:has(#overview:target) nav a[href="#overview"],
body:has(#candidates:target) nav a[href="#candidates"],
body:has(#evidence:target) nav a[href="#evidence"],
body:has(#schema:target) nav a[href="#schema"] {color: #000; background: #fff}
main {display: grid; gap: 16px; padding-block: 16px}
section {min-width: 0; padding: clamp(18px,2.4vw,30px); scroll-margin-block-start: 12px;
    border: 1px solid var(--rule); border-radius: 20px; background: var(--panel)}
section:target {border-color: var(--ink)}
h1, h2, h3, p, dl, dd {margin: 0}
h1 {font-size: clamp(30px,3.1vw,46px); line-height: 1.12; letter-spacing: -.06em}
h2 {font-size: clamp(23px,2.1vw,31px); line-height: 1.2; letter-spacing: -.045em}
.intro {color: var(--quiet); font-size: 14px; margin: 10px 0 18px}
.reading {font-size: 15px; color: var(--body); margin-bottom: 12px}
dl {display: grid; gap: 8px}
.mapping {display: grid; grid-template-columns: minmax(150px,21%) minmax(0,1fr); align-items: baseline;
    padding: 12px 16px; border: 1px solid var(--rule); border-radius: 11px; background: var(--surface)}
.mapping:first-child {border-color: var(--rule-strong)}
dt {font-size: 14px; color: var(--quiet)}
dd .join {font-weight: bold; font-size: clamp(16px,1.6vw,22px); letter-spacing: -.04em}
dd p {font-size: 14px; color: var(--body); margin-top: 3px}
.arrow {color: var(--quiet)}
code {font-size: 1em; overflow-wrap: anywhere}
.note {color: var(--quiet); font-size: 14px; max-width: 86ch; margin: 11px 0 0}
table {width: 100%; border-spacing: 0; text-align: left; margin-top: 17px; overflow: hidden;
    border: 1px solid var(--rule); border-radius: 11px}
th, td {vertical-align: top; padding: 10px 12px; border-bottom: 1px solid var(--rule)}
thead th {background: var(--surface); color: var(--body); font-size: 13px; font-weight: normal; border-bottom: 1px solid var(--rule-strong)}
tbody th {font-weight: normal}
td, tbody th {font-size: 15px}
.coverage th:nth-child(n+2):nth-child(-n+4), .coverage td:nth-child(n+2):nth-child(-n+4) {text-align: right; white-space: nowrap}
.coverage th:last-child, .coverage td:last-child {padding-left: 28px}
tbody tr:last-child > * {border-bottom: 0}
.links {display: grid; gap: 8px; margin-top: 17px}
details {min-width: 0; border: 1px solid var(--rule); border-radius: 11px}
details[open] {border-color: var(--rule-strong)}
summary {cursor: pointer; padding: 12px 14px; border-radius: 10px; color: var(--body); font-size: 15px}
summary:hover {color: var(--ink); background: var(--surface)}
details[open] > summary {background: var(--surface); color: var(--ink); border-radius: 10px 10px 0 0;
    border-bottom: 1px solid var(--rule-strong)}
details > summary:focus-visible {color: var(--paper); background: var(--ink)}
summary .pair {font-weight: bold; color: inherit}
summary .kind {float: right; font-size: 13px; line-height: 1.7}
summary:focus-visible .arrow {color: inherit}
.statements {padding: 16px}
.query + .query {margin-top: 20px}
h3 {font-size: 13px; font-weight: normal; color: var(--quiet); margin-bottom: 6px}
pre {color: var(--ink); background: var(--paper); border: 1px solid var(--rule); border-radius: 8px; padding: 12px;
    font-size: 14px; line-height: 1.48; margin: 0; white-space: pre-wrap; overflow-wrap: anywhere}
.schema tbody th {font-weight: bold; width: 21%}
footer {color: var(--quiet); padding: 0 0 24px; font-size: 13px}
@media (max-width: 850px) {
    .wrap {width: calc(100% - 48px)}
    th, td {padding-left: 6px; padding-right: 6px}
    .coverage th:last-child, .coverage td:last-child {padding-left: 12px}
}
@media (max-width: 680px) {
    .wrap {width: calc(100% - 24px)}
    header {padding-top: 12px}
    header .wrap {align-items: flex-start; flex-direction: column; gap: 10px; padding: 14px}
    nav {gap: 4px} nav a {font-size: 13px; padding: 3px 5px}
    section {padding: 16px; border-radius: 16px}
    .mapping {grid-template-columns: 1fr; gap: 4px}
    .coverage, .coverage tbody, .coverage tr {display: block}
    .coverage thead {position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%)}
    .coverage tr {padding: 10px}
    .coverage tr + tr {border-top: 1px solid var(--rule)}
    .coverage th, .coverage td, .coverage td:nth-child(n+2):nth-child(-n+4), .coverage td:last-child {
        padding: 2px 0; border: 0; text-align: left; white-space: normal}
    .coverage tbody th {display: block; font-weight: bold; padding-bottom: 6px}
    .coverage td {display: grid; grid-template-columns: minmax(116px,45%) minmax(0,1fr); gap: 6px}
    .coverage td::before {content: attr(data-label); color: var(--quiet); font-size: 13px}
    summary {font-size: 14px} summary .kind {float: none; display: block; padding-left: 1.5em}
    .statements {padding: 14px 12px}
}
@media print {
    :root {color-scheme: light; --paper: #fff; --ink: #000; --body: #191919; --quiet: #333;
        --rule: #bbb; --rule-strong: #555; --surface: #fff; --panel: #fff; font-size: 10pt}
    .wrap {width: 100%} nav, .skip {display: none} header .wrap {min-height: 32px; padding: 0; border: 0}
    main {display: block} section {padding: 15px 0; border: 0; scroll-margin: 0}
    h1 {font-size: 24pt} h2 {font-size: 16pt}
    summary, tr, h1, h2, h3 {break-inside: avoid} h1, h2, h3, summary {break-after: avoid}
    details::details-content {display: block; content-visibility: visible}
    .query {break-inside: avoid} .statements {padding: 8px 0 12px 14px}
    summary::marker {color: transparent} summary, pre, td, tbody th {font-size: 10pt}
}
"""


def render_report(result: dict) -> str:
    """Return an offline report. Measured relationships and all SQL are escaped."""
    declared = [row for row in result["relations"] if row["status"] == "declared"]
    candidates = sorted(
        (row for row in result["relations"] if row["status"] == "candidate"),
        key=lambda row: (not row["checked"], -(_share(row) or 0), row["source"]),
    )
    join, rationale = _candidate_finding(candidates)
    mappings = [
        '<div class="mapping"><dt>Requires review</dt>'
        f'<dd><div class="join">{join}</div><p>{rationale}</p></dd></div>'
    ]
    for row in declared:
        mappings.append(
            '<div class="mapping"><dt>Declared foreign key</dt>'
            f'<dd><div class="join">{_link(row)}</div><p>{_coverage(row)} populated references '
            'match the declared target.</p></dd></div>'
        )
    rows = "".join(_candidate_row(row) for row in candidates)
    if not rows:
        rows = '<tr><th scope="row" colspan="5">No candidate joins were tested.</th></tr>'
    sample = next((row for row in candidates if row["orphans"]), None)
    unmatched_example = (
        f' For example, {_code(sample["source"])} contains {_code(sample["orphans"][0])}, '
        'an unmatched key.'
        if sample is not None else ""
    )
    evidence = "".join(
        _evidence_row(row, expanded=(i == 0)) for i, row in enumerate(candidates + declared)
    )
    table_rows = "".join(
        f'<tr><th scope="row">{_code(table["name"])}</th>'
        f'<td>{", ".join(_code(column) for column in table["columns"])}</td></tr>'
        for table in result["tables"]
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Diagnosis to encounter | Agentic SchemaLens MCP</title><style>{html_font_css()}{_STYLE}</style></head>
<body><a class="skip" href="#overview">Skip to findings</a>
<header><div class="wrap"><div class="brand"><span class="mark" aria-hidden="true">&gt;_</span>Agentic SchemaLens MCP</div>
<nav aria-label="Report sections"><a href="#overview">Findings</a><a href="#candidates">Coverage</a>
<a href="#evidence">SQL evidence</a><a href="#schema">Schema</a></nav></div></header>
<main class="wrap">
<section id="overview" aria-labelledby="question"><h1 id="question">How do diagnoses link to encounters?</h1>
<p class="intro">Synthetic hospital fixture · SQLite · Read-only investigation</p>
<p class="reading"><strong>Read each arrow from left to right.</strong> Look up the value from the column on the left in the key on the right.</p>
<dl>{''.join(mappings)}</dl></section>
<section id="candidates" aria-labelledby="coverage"><h2 id="coverage">Candidate coverage</h2>
<table class="coverage" aria-labelledby="coverage"><thead><tr><th scope="col">Proposed join</th>
<th scope="col">Matched / checked</th><th scope="col">Coverage</th><th scope="col">Nulls</th>
<th scope="col">Unmatched keys (sample)</th></tr></thead><tbody>{rows}</tbody></table>
<p class="note">A null is an empty reference and is excluded from coverage. An unmatched reference has a value with no corresponding encounter and counts as checked.{unmatched_example}</p></section>
<section id="evidence" aria-labelledby="sql"><h2 id="sql">Executed SQL</h2>
<p class="note">Open a relationship to inspect the statements used to measure it.</p>
<div class="links">{evidence or '<p>No relationships were profiled.</p>'}</div></section>
<section id="schema" aria-labelledby="inventory"><h2 id="inventory">Inspected schema</h2>
<table class="schema" aria-labelledby="inventory"><thead><tr><th scope="col">Table</th><th scope="col">Columns</th></tr></thead>
<tbody>{table_rows}</tbody></table></section></main>
<footer class="wrap">Agentic SchemaLens MCP · Local evidence report</footer></body></html>"""
