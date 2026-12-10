# Which visit belongs to this diagnosis?

This is the recorded **OpenAI Codex** investigation of the synthetic fixture. The agent received the integration question in a folder containing only the case tool and the fixture. It chose which columns to test from the catalog. The trace preserves its tool calls, the SQL SQLite executed and its submitted conclusion.

## The assignment

> An integration engineer needs to link diagnosis records (DX03) to visits (EV02) and visits to people (PT01). Which keys would you use? Distinguish a declared relationship from a hypothesis, test competing diagnosis columns, and identify a question for the source owner before using the proposed mapping.

## What the agent checked

| Tool call | Observation |
| --- | --- |
| Catalog | Found `DX03`, `EV02`, `PT01`. The visit table declares a foreign key to the patient table. |
| Profile `DX03.REF_A → EV02.EV_ID` | 9/10 populated references matched. Nulls: 1. |
| Profile `DX03.REF_B → EV02.EV_ID` | 3/10 populated references matched. Nulls: 1. |
| Profile `EV02.PT_REF → PT01.PT_ID` | 8/8 populated references matched. Nulls: 0. |
| Inspect unmatched `DX03.REF_A` values | `9999` has no matching target in this extract. |

## One measurement you can audit

The tool ran this query when the agent selected the leading candidate. In the result, `checked` counts populated references, `matched` counts rows with a corresponding visit, and `nulls` counts diagnoses with no source value.

```sql
SELECT COUNT(c."REF_A") AS checked, COUNT(p."EV_ID") AS matched,
       COUNT(*) - COUNT(c."REF_A") AS nulls
FROM "DX03" AS c
LEFT JOIN "EV02" AS p ON p."EV_ID" = c."REF_A"
```

```json
{"checked": 10, "matched": 9, "nulls": 1}
```

## The agent’s submitted finding

> DX03 declares no foreign key. DX03.REF_A matched EV02.EV_ID on 9/10 populated diagnosis rows. One diagnosis had a null REF_A and supplied no encounter key. One supplied 9999, which has no matching visit in this extract. DX03.REF_B matched on 3/10 populated rows, with one null and seven unmatched. REF_A is the stronger hypothesis, but overlapping integer identifiers can match by chance. Coverage alone cannot establish which encounter a diagnosis describes. EV02.PT_REF is a declared foreign key to PT01.PT_ID and matched all 8/8 visits, with zero nulls.

## What the agent would ask the source owner

> Does REF_A identify the encounter during which the diagnosis was recorded? Can you confirm that mapping against the source record and explain when REF_A is null and what 9999 represents?

## Reproduce the observations

From the root of a fresh checkout run:

```sh
python3 case_agent.py verify examples/agent-run/trace.json
```

The replay checks all seven events and eleven SQL statements against the original fixture. A new live AI run can phrase its conclusion differently. [Open the recorded trace](trace.json) · [Connect your preferred MCP client](../../agent/README.md)
