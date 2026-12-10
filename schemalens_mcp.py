"""Serve the Agentic SchemaLens MCP investigation tools over MCP standard I/O."""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any
from uuid import uuid4

from case_agent import FIXTURE, perform, start, verify

DEFAULT_RUNS_DIR = Path(__file__).resolve().parent / "output" / "mcp-runs"


def create_server(runs_dir: Path):
    from mcp.server import MCPServer

    root = runs_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    server = MCPServer(
        "agentic-schemalens-mcp",
        title="Agentic SchemaLens MCP",
        instructions=(
            "Start an investigation, then use its run_id to inspect the synthetic database. "
            "Choose columns using the catalog. Compare plausible joins, sample missing keys "
            "and check the declared visit-to-person relationship before submitting a conclusion."
        ),
    )

    def run_folder(run_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}", run_id):
            raise ValueError("Use the run_id returned by start_investigation.")
        folder = root / run_id
        state = folder / "session.sqlite3"
        if folder.is_symlink() or state.is_symlink() or not state.is_file():
            raise ValueError("Unknown investigation. Start a new run or use an existing run_id.")
        return folder

    @server.tool()
    def start_investigation() -> dict[str, Any]:
        """Start a fresh case. Return its question, opaque run_id and relative trace filename."""
        run_id = uuid4().hex
        folder = root / run_id
        folder.mkdir(mode=0o700)
        event = start(folder, FIXTURE, driver="MCP client")
        return {"run_id": run_id, "trace_file": f"{run_id}/trace.json", "event": event}

    @server.tool()
    def inspect_catalog(run_id: str) -> dict[str, Any]:
        """List tables, column types, primary keys and declared foreign keys for this run."""
        return perform(run_folder(run_id), "catalog", {})

    @server.tool()
    def profile_relationship(run_id: str, source: str, target: str) -> dict[str, Any]:
        """Measure a candidate join. Use TABLE.COLUMN for each field and a primary-key target.

        Return the SQL and counts of populated references, matches, nulls and unmatched rows.
        """
        return perform(run_folder(run_id), "profile", {"source": source, "target": target})

    @server.tool()
    def sample_orphans(run_id: str, source: str, target: str) -> dict[str, Any]:
        """Show up to three distinct populated source keys missing from a target primary key.

        Select both TABLE.COLUMN names from the catalog. The event includes the executed SQL.
        """
        return perform(run_folder(run_id), "orphans", {"source": source, "target": target})

    @server.tool()
    def conclude_investigation(
        run_id: str,
        candidate: str,
        target: str,
        declared_source: str,
        declared_target: str,
        reasoning: str,
        owner_question: str,
    ) -> dict[str, Any]:
        """Submit an evidence-backed mapping and a question for the source owner.

        Identify the proposed diagnosis-to-visit join and the declared visit-to-person join
        with four TABLE.COLUMN names. Explain the evidence and uncertainty in your own words.
        An accepted conclusion closes the run and replays its saved trace for verification.
        """
        folder = run_folder(run_id)
        proposal = {
            "candidate": candidate,
            "target": target,
            "declared_source": declared_source,
            "declared_target": declared_target,
            "reasoning": reasoning,
            "owner_question": owner_question,
        }
        event = perform(folder, "conclude", proposal)
        return {"event": event, "verification": verify(folder / "trace.json", FIXTURE)}

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runs-dir", type=Path, default=DEFAULT_RUNS_DIR,
        help="directory for case sessions and traces (default: output/mcp-runs inside the checkout)",
    )
    parser.add_argument(
        "--print-config", action="store_true",
        help="print a ready-to-paste stdio client configuration and exit",
    )
    args = parser.parse_args()
    if args.print_config:
        launch_args = [str(Path(__file__).resolve())]
        if args.runs_dir.resolve() != DEFAULT_RUNS_DIR:
            launch_args.extend(["--runs-dir", str(args.runs_dir.resolve())])
        config = {"command": sys.executable, "args": launch_args}
        print(json.dumps({"mcpServers": {"agentic-schemalens-mcp": config}}, indent=2))
        return
    try:
        server = create_server(args.runs_dir)
    except ModuleNotFoundError as error:
        if error.name != "mcp":
            raise
        parser.exit(1, "Install the MCP dependency: python -m pip install -r requirements-mcp.txt\n")
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
