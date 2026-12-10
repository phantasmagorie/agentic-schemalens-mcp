"""Agentic SchemaLens MCP: investigate a synthetic schema with your choice of AI agent."""

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixture.sql"
DEFAULT_RUN = Path("output/agent-run")
DEFAULT_WORKSPACE = Path("output/agent-workspace")
CASE = (
    "An integration engineer needs to link diagnosis records (DX03) to visits (EV02) "
    "and visits to people (PT01). Which keys would you use? Distinguish a declared "
    "relationship from a hypothesis, test competing diagnosis columns, and identify "
    "a question for the source owner before using the proposed mapping."
)


def identifier(name):
    return '"' + name.replace('"', '""') + '"'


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


@contextmanager
def database(fixture):
    """The trusted local fixture seeds only this in-memory connection."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(fixture)
        db.execute("PRAGMA query_only = ON")
        yield db


def sql_rows(db, statements, sql):
    rows = [dict(row) for row in db.execute(sql)]
    statements.append({"sql": sql, "rows": rows})
    return rows


def catalog(db, statements):
    tables = {}
    sql = (
        "SELECT name FROM sqlite_schema WHERE type = 'table' "
        "AND name NOT GLOB 'sqlite_*' ORDER BY name"
    )
    found = sql_rows(db, statements, sql)
    for row in found:
        name = row["name"]
        columns = sql_rows(db, statements, f"PRAGMA table_info({identifier(name)})")
        foreign_keys = sql_rows(db, statements, f"PRAGMA foreign_key_list({identifier(name)})")
        tables[name] = {"columns": columns, "foreign_keys": foreign_keys}
    return {"tables": tables}


def column(catalog_result, name):
    if not isinstance(name, str) or name.count(".") != 1:
        raise ValueError("Use a fully qualified column from the catalog, e.g. TABLE.COLUMN.")
    table, field = name.split(".")
    schema = catalog_result["tables"].get(table, {})
    if not any(c["name"] == field for c in schema.get("columns", [])):
        raise ValueError(f"Unknown catalog column {name!r}.")
    return table, field, schema


def measure(action, db, statements, schema, source, target):
    child, foreign, _ = column(schema, source)
    parent, key, parent_schema = column(schema, target)
    primary_key = [c["name"] for c in parent_schema["columns"] if c["pk"]]
    if primary_key != [key]:
        raise ValueError(
            "Choose a single-column primary key as the target, "
            "so duplicate parents cannot inflate counts."
        )
    left, right = f"c.{identifier(foreign)}", f"p.{identifier(key)}"
    join = (
        f"FROM {identifier(child)} AS c\n"
        f"LEFT JOIN {identifier(parent)} AS p ON {right} = {left}"
    )
    if action == "profile":
        sql = (
            f"SELECT COUNT({left}) AS checked, COUNT({right}) AS matched,\n"
            f"       COUNT(*) - COUNT({left}) AS nulls\n{join}"
        )
        counts = sql_rows(db, statements, sql)[0]
        return {
            "source": source,
            "target": target,
            **counts,
            "unmatched": counts["checked"] - counts["matched"],
        }
    sql = (
        f"SELECT DISTINCT {left} AS missing_key\n{join}\nWHERE {left} IS NOT NULL "
        f"AND {right} IS NULL\nORDER BY {left} LIMIT 3"
    )
    examples = sql_rows(db, statements, sql)
    return {
        "source": source,
        "target": target,
        "orphans": [row["missing_key"] for row in examples],
    }


def verdict(schema, events, args):
    """Bind the agent's chosen mapping to measurements in the observed catalog."""
    candidate, target = args["candidate"], args["target"]
    child, _, child_schema = column(schema, candidate)
    parent, _, _ = column(schema, target)
    declared_source, declared_target = args["declared_source"], args["declared_target"]
    visit, visit_field, visit_schema = column(schema, declared_source)
    person, person_key, _ = column(schema, declared_target)
    if (child, parent, visit, person) != ("DX03", "EV02", "EV02", "PT01"):
        raise ValueError("Address both relationships: diagnosis to visit and visit to person.")
    declared = any(
        (fk["from"], fk["table"], fk["to"]) == (visit_field, person, person_key)
        for fk in visit_schema["foreign_keys"]
    )
    if not declared:
        raise ValueError("The proposed visit-to-person link is not declared in the observed catalog.")

    declared_fields = {fk["from"] for fk in child_schema["foreign_keys"]}
    alternatives = [
        f"{child}.{col['name']}"
        for col in child_schema["columns"]
        if "INT" in col["type"].upper() and not col["pk"] and col["name"] not in declared_fields
    ]
    if candidate not in alternatives:
        raise ValueError("Choose an undeclared non-primary-key integer diagnosis field.")

    def observation(action, source, dest):
        arguments = {"source": source, "target": dest}
        for event in reversed(events):
            if event["action"] == action and event["arguments"] == arguments:
                return {"event_id": event["id"], **event["result"]}
        raise ValueError(f"Measure this evidence before concluding: {action} {source} {dest}")

    compared = [observation("profile", name, target) for name in alternatives]
    proposed = next(item for item in compared if item["source"] == candidate)
    if not proposed["checked"]:
        raise ValueError("The proposed field has no populated values to support a mapping.")
    examples = observation("orphans", candidate, target)
    known = observation("profile", declared_source, declared_target)
    if not args["reasoning"].strip() or not args["owner_question"].strip():
        raise ValueError("Supply the agent’s interpretation and a question for the source owner.")
    return {
        **args,
        "status": "candidate",
        "evidence": {
            "catalog_event": next(e["id"] for e in events if e["action"] == "catalog"),
            "candidate_profiles": compared,
            "orphan_check": examples,
            "declared_profile": known,
        },
    }


def read_events(store):
    return [json.loads(row[0]) for row in store.execute("SELECT event FROM history ORDER BY id")]


def export_trace(folder, store):
    events = read_events(store)
    info = dict(store.execute("SELECT key,value FROM metadata WHERE key != 'fixture'"))
    data = {
        "case": CASE,
        **info,
        "events": events,
        "verdict": next((e["result"] for e in events if e["action"] == "conclude"), None),
    }
    save_text(folder / "trace.json", json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return data


def start(folder, fixture_path=FIXTURE, driver="external tool-using agent"):
    fixture = Path(fixture_path).read_text(encoding="utf-8")
    with database(fixture):
        pass
    folder.mkdir(parents=True, exist_ok=True)
    # Exclusive creation prevents two launchers from silently taking over the same run.
    state = folder / "session.sqlite3"
    try:
        fd = os.open(state, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as e:
        raise ValueError(
            f"A run already exists in {folder}. Choose another --run-dir or inspect its trace.json."
        ) from e
    os.close(fd)
    try:
        with closing(sqlite3.connect(state)) as store, store:
            store.execute("CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
            store.execute("CREATE TABLE history(id INTEGER PRIMARY KEY,event TEXT NOT NULL)")
            info = {
                "fixture": fixture,
                "fixture_sha256": hashlib.sha256(fixture.encode()).hexdigest(),
                "driver": driver,
            }
            store.executemany("INSERT INTO metadata VALUES (?,?)", info.items())
            event = {"id": 1, "action": "start", "arguments": {}, "sql": [], "result": {"case": CASE}}
            store.execute("INSERT INTO history VALUES (?,?)", (1, json.dumps(event)))
            export_trace(folder, store)
    except BaseException:
        state.unlink(missing_ok=True)
        raise
    return event


def perform(folder, action, arguments):
    state = folder / "session.sqlite3"
    if not state.is_file():
        raise ValueError(f"No agent run in {folder}. Run start first.")
    with closing(sqlite3.connect(state, timeout=15)) as store, store:
        store.execute("BEGIN IMMEDIATE")
        events = read_events(store)
        if events[-1]["action"] == "conclude":
            raise ValueError("This run has a final verdict. Start a fresh run to investigate again.")
        observation = next((e for e in reversed(events) if e["action"] == "catalog"), None)
        statements = []
        if action != "catalog" and observation is None:
            raise ValueError("Inspect the catalog before requesting a measurement.")
        if action == "conclude":
            result = verdict(observation["result"], events, arguments)
        else:
            fixture = store.execute("SELECT value FROM metadata WHERE key='fixture'").fetchone()[0]
            with database(fixture) as db:
                if action == "catalog":
                    result = catalog(db, statements)
                else:
                    result = measure(action, db, statements, observation["result"], **arguments)
        idx = events[-1]["id"] + 1
        event = {
            "id": idx,
            "action": action,
            "arguments": arguments,
            "sql": statements,
            "result": result,
        }
        store.execute("INSERT INTO history VALUES (?,?)", (idx, json.dumps(event, ensure_ascii=False)))
        store.commit()
        # A new write lock keeps concurrent snapshot publishers ordered after the durable action.
        store.execute("BEGIN IMMEDIATE")
        export_trace(folder, store)
    return event


def task_prompt(run_dir):
    command = f'python3 case_agent.py --run-dir "{run_dir}"'
    return f"""{CASE}

You own the investigation. Start with no relationship measurements. Use your terminal
tool for every action below, taking the next action from the observations you receive.
Use only this case tool. Do not read the repository's README, fixture, previous reports,
examples, tests, or other runs. The session already exists. From the folder containing case_agent.py,
start each command with the line below. On Windows, substitute py -3 for python3.
{command}

First append catalog to that command. It lists column types, primary keys and declared
foreign keys. Then choose fully qualified columns yourself. Append profile SOURCE TARGET
to execute a live join and measure matched, populated and null rows. Compare the plausible
integer diagnosis references to the visit primary key and measure the declared visit-to-person
link. Append orphans SOURCE TARGET to investigate unmatched keys for your leading candidate.
Read the SQL and actual results. A populated-row match rate measures coverage.
Consider whether competing explanations remain possible.

Finally append conclude --candidate COLUMN --target COLUMN --declared-source COLUMN
--declared-target COLUMN --reasoning "YOUR FINDING" --owner-question "YOUR QUESTION".
Write your own concise English interpretation: quote the measured counts for both candidates
and the declared link, explain the null and any unmatched value, and distinguish candidate
coverage from confirmed clinical meaning. If a command reports missing evidence, investigate
it and try again. You are finished when conclude returns the accepted verdict. Respond with
your assessment and the location of the resulting trace.json."""


def fresh_default(path):
    if path.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        return path.with_name(f"{path.name}-{stamp}")
    return path


def prepare_workspace(workspace, fixture, driver):
    """Make a self-contained case folder for any agent capable of running a terminal."""
    try:
        workspace.mkdir(parents=True, exist_ok=False)
    except FileExistsError as e:
        raise ValueError(f"Workspace already exists: {workspace}. Choose a fresh directory.") from e
    try:
        shutil.copyfile(Path(__file__).resolve(), workspace / "case_agent.py")
        shutil.copyfile(fixture, workspace / "fixture.sql")
        start(workspace / "run", workspace / "fixture.sql", driver)
        prompt = task_prompt("run")
        save_text(workspace / "TASK.md", prompt + "\n")
    except BaseException:
        shutil.rmtree(workspace)
        raise
    return prompt


def replay(original, fixture, run, require_verdict=True):
    """Re-execute supplied action arguments using the original runtime and fixture."""
    events = original.get("events") if isinstance(original, dict) else None
    if not isinstance(events, list) or not events:
        raise ValueError("Expected a case trace with recorded events.")
    if not isinstance(original.get("driver"), str) or original.get("case") != CASE:
        raise ValueError("Unrecognized case identity or driver label.")
    action_arguments = {
        "catalog": set(),
        "profile": {"source", "target"},
        "orphans": {"source", "target"},
        "conclude": {
            "candidate", "target", "declared_source", "declared_target", "reasoning", "owner_question"
        },
    }

    start_event = start(run, fixture, original["driver"])
    trace = run / "trace.json"
    replayed = json.loads(trace.read_text(encoding="utf-8"))
    if replayed["fixture_sha256"] != original.get("fixture_sha256"):
        raise ValueError("Fixture fingerprint differs from the recorded run.")
    if events[0] != start_event:
        raise ValueError("Invalid session start event.")
    for event in events[1:]:
        if not isinstance(event, dict):
            raise ValueError("Expected an object for each recorded event.")
        name, args = event.get("action"), event.get("arguments")
        if not isinstance(name, str) or name not in action_arguments:
            raise ValueError(f"Invalid event action {name!r}.")
        if not isinstance(args, dict) or set(args) != action_arguments[name]:
            raise ValueError(f"Invalid event arguments for {name!r}.")
        if not all(isinstance(value, str) for value in args.values()):
            raise ValueError(f"Expected text arguments for {name!r}.")
        actual = perform(run, name, args)
        if json.dumps(actual, sort_keys=True) != json.dumps(event, sort_keys=True):
            raise ValueError(f"Event {actual['id']} ({name}) differs from live SQLite evidence.")
    replayed = json.loads(trace.read_text(encoding="utf-8"))
    same_trace = json.dumps(replayed, sort_keys=True) == json.dumps(original, sort_keys=True)
    if not same_trace or (require_verdict and not replayed["verdict"]):
        raise ValueError("The final verdict or trace does not match the replayed investigation.")

    return {
        "verified": bool(replayed["verdict"]),
        "events": len(replayed["events"]),
        "sql_statements": sum(len(e["sql"]) for e in replayed["events"]),
        "fixture_sha256": replayed["fixture_sha256"],
        "candidate": replayed["verdict"]["candidate"] if replayed["verdict"] else None,
    }


def verify(path, fixture):
    """Replay a complete trace offline, leaving the supplied evidence file untouched."""
    original = json.loads(path.read_text(encoding="utf-8"))
    with TemporaryDirectory() as scratch:
        return replay(original, fixture, Path(scratch))


def solve_case(opts, folder):
    if not hasattr(opts, "run_dir"):
        folder = fresh_default(folder)
    if folder.exists():
        raise ValueError(f"Run directory already exists: {folder}. Choose a fresh --run-dir.")
    driver = "OpenAI Codex CLI"
    command = [
        opts.codex_bin, "--ask-for-approval", "never", "exec",
        "--sandbox", "workspace-write", "--skip-git-repo-check", "--ephemeral",
        "--ignore-user-config",
    ]
    if opts.model:
        command.extend(["--model", opts.model])
    command.append("-")
    with TemporaryDirectory(prefix="agentic-schemalens-") as scratch:
        workspace = Path(scratch) / "case"
        prompt = prepare_workspace(workspace, opts.fixture, driver)
        print(f"Launching Codex CLI. The investigation will be saved to {folder}.", flush=True)
        # The child works in a disposable case directory. The parent alone writes the output.
        try:
            process = subprocess.run(command, cwd=workspace, input=prompt.encode("utf-8"))
        except FileNotFoundError as e:
            raise ValueError(
                "Codex CLI is unavailable. Install and sign in with 'codex login', "
                "or use 'prepare' with another agent."
            ) from e
        observed = workspace / "run" / "trace.json"
        original = json.loads(observed.read_text(encoding="utf-8"))
        if not isinstance(original, dict) or original.get("driver") != driver:
            raise ValueError("The CLI workspace changed the initial driver metadata.")
        folder.mkdir(parents=True, exist_ok=False)
        result = replay(original, opts.fixture, folder, require_verdict=process.returncode == 0)
    if process.returncode:
        raise ValueError(f"Codex exited with status {process.returncode}. See {folder / 'trace.json'}.")
    print(f"Verified agent verdict: {folder / 'trace.json'}")
    return result


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--run-dir", type=Path, default=argparse.SUPPRESS,
        help="investigation directory (default: output/agent-run)",
    )
    parser = argparse.ArgumentParser(description=__doc__, parents=[common])
    commands = parser.add_subparsers(dest="command", required=True)

    prepare = commands.add_parser(
        "prepare", help="create a portable workspace for any terminal-capable AI"
    )
    prepare.add_argument(
        "--workspace", type=Path, help="fresh directory (default: output/agent-workspace)"
    )
    prepare.add_argument("--fixture", type=Path, default=FIXTURE, help="trusted SQLite fixture")
    prepare.add_argument(
        "--driver", default="external tool-using agent", help="self-reported AI identity"
    )

    begin = commands.add_parser("start", parents=[common], help="create an empty investigation")
    begin.add_argument("--fixture", type=Path, default=FIXTURE, help="trusted SQLite fixture")
    begin.add_argument(
        "--driver", default="external tool-using agent",
        help="self-reported identity of the operator or model",
    )
    commands.add_parser("prompt", parents=[common], help="print instructions for an external agent")
    commands.add_parser("catalog", parents=[common], help="inspect columns and key declarations")
    for name, help_text in (("profile", "measure coverage"), ("orphans", "sample unmatched keys")):
        command = commands.add_parser(name, parents=[common], help=help_text)
        command.add_argument("source")
        command.add_argument("target")

    submit = commands.add_parser("conclude", parents=[common], help="submit the agent's verdict")
    for key in (
        "candidate", "target", "declared-source", "declared-target", "reasoning", "owner-question"
    ):
        submit.add_argument("--" + key, required=True)
    check = commands.add_parser("verify", help="replay a complete trace against a trusted fixture")
    check.add_argument("trace", type=Path)
    check.add_argument("--fixture", type=Path, default=FIXTURE)

    solve = commands.add_parser("solve", parents=[common], help="run the optional OpenAI Codex CLI")
    solve.add_argument("--codex-bin", default="codex", help="Codex executable (default: codex)")
    solve.add_argument("--model", help="optional Codex model override")
    solve.add_argument("--fixture", type=Path, default=FIXTURE, help="trusted SQLite fixture")
    opts = parser.parse_args(argv)
    folder = getattr(opts, "run_dir", DEFAULT_RUN).resolve()
    try:
        if opts.command == "prepare":
            if hasattr(opts, "run_dir"):
                raise ValueError("Use --workspace PATH to name the new portable workspace.")
            workspace = (opts.workspace or fresh_default(DEFAULT_WORKSPACE)).resolve()
            prepare_workspace(workspace, opts.fixture, opts.driver)
            print(f"Open this folder in your preferred terminal-capable AI: {workspace}")
            print('Give it this task: "Read TASK.md and solve the case."')
            print("From that folder, verify with: python3 case_agent.py verify run/trace.json")
            return 0
        if opts.command == "prompt":
            print(task_prompt(getattr(opts, "run_dir", DEFAULT_RUN)))
            return 0
        if opts.command == "verify":
            result = verify(opts.trace, opts.fixture)
        elif opts.command == "start":
            result = start(folder, opts.fixture, opts.driver)
        elif opts.command == "solve":
            result = solve_case(opts, folder)
        else:
            args = vars(opts).copy()
            args.pop("command")
            args.pop("run_dir", None)
            event = perform(folder, opts.command, args)
            # Keep terminal output concise; the full SQL and rows are always recorded.
            result = {"id": event["id"], "action": event["action"], "result": event["result"]}
            if opts.command in ("profile", "orphans"):
                result["sql"] = event["sql"]
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError) as error:
        print(f"Case agent: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
