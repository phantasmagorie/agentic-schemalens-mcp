"""Reproducible, read-only relationship investigation of a trusted synthetic fixture."""

import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path


FIXTURE = Path(__file__).with_name("fixture.sql")


def identifier(name):
    """Quote an identifier read from schema metadata."""
    return '"' + name.replace('"', '""') + '"'


def analyze(fixture_path=None):
    """Seed an isolated in-memory database, then investigate using read-only SQL."""
    fixture = FIXTURE if fixture_path is None else Path(fixture_path)
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(fixture.read_text(encoding="utf-8"))
        db.execute("PRAGMA query_only = ON")
        return investigate(db)


def investigate(db):
    trace = []

    def query(purpose, sql):
        rows = db.execute(sql).fetchall()
        trace.append({"purpose": purpose, "sql": sql, "rows_returned": len(rows)})
        return rows

    table_rows = query(
        "List user tables",
        "SELECT name FROM sqlite_schema WHERE type = 'table' "
        "AND name NOT GLOB 'sqlite_*' ORDER BY name",
    )
    schemas = {}
    tables = []
    for row in table_rows:
        name = row["name"]
        columns = query(f"Inspect columns in {name}", f"PRAGMA table_info({identifier(name)})")
        schemas[name] = columns
        tables.append({"name": name, "columns": [column["name"] for column in columns]})

    def profile(child_table, child_key, parent_table, parent_key, status, metadata_sql):
        child, parent = identifier(child_table), identifier(parent_table)
        source, target = f"c.{identifier(child_key)}", f"p.{identifier(parent_key)}"
        join = f"FROM {child} AS c\nLEFT JOIN {parent} AS p ON {target} = {source}"
        # All profiled targets are single-column primary keys, so a join cannot
        # inflate counts. Coverage counts populated source rows, including repeats.
        sql = (
            f"SELECT COUNT({source}) AS checked,\n"
            f"       COUNT({target}) AS matched,\n"
            f"       COUNT(*) - COUNT({source}) AS nulls\n{join}"
        )
        link = f"{child_table}.{child_key} to {parent_table}.{parent_key}"
        counts = dict(query(f"Measure {link}", sql)[0])
        orphan_sql = (
            f"SELECT DISTINCT {source} AS missing_key\n{join}\n"
            f"WHERE {source} IS NOT NULL AND {target} IS NULL\n"
            f"ORDER BY {source} LIMIT 3"
        )
        examples = query(f"Sample unmatched keys for {link}", orphan_sql)
        return {
            "source": f"{child_table}.{child_key}",
            "target": f"{parent_table}.{parent_key}",
            "status": status,
            **counts,
            "unmatched": counts["checked"] - counts["matched"],
            "orphans": [row["missing_key"] for row in examples],
            "sql": sql,
            "orphan_sql": orphan_sql,
            "metadata_sql": metadata_sql,
        }

    primary_keys = {
        table: [col["name"] for col in columns if col["pk"]]
        for table, columns in schemas.items()
    }
    relations = []
    declared_sources = set()
    for table in schemas:
        metadata_sql = f"PRAGMA foreign_key_list({identifier(table)})"
        by_constraint = defaultdict(list)
        for row in query(f"Inspect declared foreign keys in {table}", metadata_sql):
            by_constraint[row["id"]].append(row)
            declared_sources.add((table, row["from"]))
        for constraint in by_constraint.values():
            if len(constraint) != 1:
                continue
            item = constraint[0]
            keys = primary_keys.get(item["table"], [])
            if len(keys) == 1 and item["to"] in (None, keys[0]):
                relations.append(
                    profile(table, item["from"], item["table"], keys[0], "declared", metadata_sql)
                )

    # Scope supplied by this investigation: search diagnosis references to the
    # encounter primary key. Table roles are fixture assumptions, not inferences.
    diagnosis, encounter = "DX03", "EV02"
    if diagnosis not in schemas or len(primary_keys.get(encounter, [])) != 1:
        raise ValueError("This scenario requires DX03 and an EV02 table with a single primary key.")
    encounter_key = primary_keys[encounter][0]
    for column in schemas[diagnosis]:
        name = column["name"]
        if column["pk"] or (diagnosis, name) in declared_sources:
            continue
        if "INT" in column["type"].upper():
            relations.append(profile(diagnosis, name, encounter, encounter_key, "candidate", None))

    return {"tables": tables, "relations": relations, "trace": trace}
