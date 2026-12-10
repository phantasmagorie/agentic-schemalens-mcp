# Replay the evidence on Oracle

The video and Python application run entirely on SQLite. This optional replay uses the same synthetic rows and checks the relationships with Oracle's data dictionary and SQL. It prints evidence in your SQL client. It requires an Oracle development database and SQLcl or SQL*Plus. An existing Oracle instance is sufficient.

## Run once

1. Open a terminal in the top-level repository directory. Connect with SQLcl or SQL*Plus as the owner of an **empty, disposable development schema**, using your usual connection method. The account needs permission to create tables and enough quota for them.
2. At the SQL client prompt, run the following command.

   ```sql
   @oracle/replay.sql
   ```

The script checks that the current schema matches the session user and owns zero objects before creating anything. It creates three tables, inserts 24 synthetic rows, commits and runs the evidence queries. Oracle commits DDL. If setup is interrupted, use a fresh schema for another installation.

## Recheck the evidence

In the seeded schema, run the read-only inspection as often as you like.

```sql
@oracle/inspect.sql
```

| Source | Target | Declared constraint | Matches / populated rows | Null rows | Example unmatched key |
|---|---|---|---:|---:|---|
| EV02.PT_REF | PT01.PT_ID | Enabled, validated | 8 / 8 | 0 | — |
| DX03.REF_A | EV02.EV_ID | None | 9 / 10 | 1 | 9999 |
| DX03.REF_B | EV02.EV_ID | None | 3 / 10 | 1 | 7002 |

Each diagnosis can contribute one row to each candidate's coverage, even when several diagnoses share the same reference. The stronger coverage for `REF_A` supports asking the source-system owner to confirm its meaning and explain the unmatched record.

The catalog query looks up the referenced constraint by name within this schema and pairs its columns by position. Oracle documents these fields in [ALL_CONSTRAINTS](https://docs.oracle.com/en/database/oracle/oracle-database/19/refrn/ALL_CONSTRAINTS.html) and [ALL_CONS_COLUMNS](https://docs.oracle.com/en/database/oracle/oracle-database/19/refrn/ALL_CONS_COLUMNS.html).
