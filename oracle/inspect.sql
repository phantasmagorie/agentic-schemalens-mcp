-- Rerun on the seeded schema. The three SQL statements only read data.
WHENEVER OSERROR EXIT FAILURE ROLLBACK
WHENEVER SQLERROR EXIT FAILURE ROLLBACK
SET DEFINE OFF
SET SQLBLANKLINES ON
SET PAGESIZE 100
SET LINESIZE 150
COLUMN source_column FORMAT A18
COLUMN target_column FORMAT A18
COLUMN candidate FORMAT A14

PROMPT 1. Declared foreign keys in the synthetic tables
SELECT child.table_name || '.' || child_col.column_name AS source_column,
       parent.table_name || '.' || parent_col.column_name AS target_column,
       child.status, child.validated
FROM user_constraints child
JOIN user_cons_columns child_col
  ON child_col.constraint_name = child.constraint_name
JOIN user_constraints parent
  ON parent.constraint_name = child.r_constraint_name
JOIN user_cons_columns parent_col
  ON parent_col.constraint_name = parent.constraint_name
 AND parent_col.position = child_col.position
WHERE child.constraint_type = 'R'
  AND child.r_owner = SYS_CONTEXT('USERENV', 'SESSION_USER')
  AND child.table_name IN ('PT01', 'EV02', 'DX03')
ORDER BY source_column, child_col.position;

PROMPT 2. Compare coverage of populated source rows
SELECT 'EV02.PT_REF' AS source_column, 'PT01.PT_ID' AS target_column,
       COUNT(pt.pt_id) AS matched_rows, COUNT(ev.pt_ref) AS checked_rows,
       COUNT(*) - COUNT(ev.pt_ref) AS null_rows
FROM ev02 ev LEFT JOIN pt01 pt ON pt.pt_id = ev.pt_ref
UNION ALL
SELECT 'DX03.REF_A', 'EV02.EV_ID',
       COUNT(ev.ev_id), COUNT(dx.ref_a), COUNT(*) - COUNT(dx.ref_a)
FROM dx03 dx LEFT JOIN ev02 ev ON ev.ev_id = dx.ref_a
UNION ALL
SELECT 'DX03.REF_B', 'EV02.EV_ID',
       COUNT(ev.ev_id), COUNT(dx.ref_b), COUNT(*) - COUNT(dx.ref_b)
FROM dx03 dx LEFT JOIN ev02 ev ON ev.ev_id = dx.ref_b
ORDER BY source_column;

PROMPT 3. Distinct unmatched keys (up to three examples per candidate)
WITH observations AS (
    SELECT 'DX03.REF_A' AS candidate, ref_a AS ref_value FROM dx03
    UNION ALL
    SELECT 'DX03.REF_B', ref_b FROM dx03
),
unmatched AS (
    SELECT DISTINCT obs.candidate, obs.ref_value
    FROM observations obs
    WHERE obs.ref_value IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM ev02 ev WHERE ev.ev_id = obs.ref_value)
),
numbered AS (
    SELECT candidate, ref_value,
           ROW_NUMBER() OVER (PARTITION BY candidate ORDER BY ref_value) AS example_number
    FROM unmatched
)
SELECT candidate, ref_value AS unmatched_key
FROM numbered
WHERE example_number <= 3
ORDER BY candidate, ref_value;
