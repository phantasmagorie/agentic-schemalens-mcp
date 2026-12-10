"""Build a self-contained HTML and JSON evidence report from the synthetic case."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from engine import analyze
from report import render_report


def save_text(path, content):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(content)
        except BaseException:
            handle.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("output"), help="report directory (default: output)")
    parser.add_argument("--fixture", type=Path, help="trusted local SQLite fixture SQL (defaults to the bundled case)")
    parser.add_argument("--model", help="optional tool-capable model ID served on your own machine")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080/v1", help="local model API base")
    args = parser.parse_args(argv)
    try:
        result = analyze(args.fixture)
        html = render_report(result)
        args.out.mkdir(exist_ok=True, parents=True)
        save_text(args.out / "evidence.json", json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        save_text(args.out / "report.html", html)
        print("Agentic SchemaLens MCP | Synthetic hospital integration case")
        print("How do diagnoses link to encounters?\n")
        for relation in result["relations"]:
            print(
                f'{relation["status"].upper():9} {relation["source"]} -> {relation["target"]}'
                f'   {relation["matched"]}/{relation["checked"]} matched'
                f'   {relation["nulls"]} null'
            )
        print(f'\n{len(result["trace"])} SQL steps recorded.')
        print(f'Open {args.out / "report.html"}')
        print(f'Audit {args.out / "evidence.json"}')
        if args.model is not None:
            from local_model import ask_local_model

            print("\nRequesting optional commentary from the local model...", flush=True)
            commentary = ask_local_model(result, args.base_url, args.model)
            print("\nModel commentary (review against the SQL evidence)\n")
            print(commentary)
    except (OSError, sqlite3.Error, ValueError, RuntimeError) as error:
        print(f"Demo error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
