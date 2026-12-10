# Hermes SchemaLens

**Which hospital visit does a diagnosis belong to?** Two fields in a synthetic legacy database look like encounter IDs. Give an AI agent the question and the database catalog. It chooses the joins to test, asks SQLite for counts and unmatched records, and recommends a mapping with the SQL that supports it.

[**Run the agent**](#run-the-agent-investigation) · [**Read its actual investigation**](examples/agent-run/README.md) · [**Verify the evidence**](#verify-the-agents-evidence)

![Two candidate diagnosis fields tested against the encounter key. Nine of ten populated REF_A values match, compared with three of ten for REF_B.](docs/readme-cover.png)

## Run the agent investigation

You need **Python 3.10+**, **Hermes Agent**, and **a model that can call tools**. Choose a hosted provider or a local model server. The terminal tool must be able to run Python in the checkout. [Install Hermes Agent](https://hermesagent.com/docs/getting-started/installation) · [Connect a model](https://hermesagent.com/docs/integrations/providers) · [Step-by-step project setup](agent/README.md)

1. Clone the project and enter the checkout. You can also use **Code → Download ZIP** and open a terminal in the extracted folder.

   ```sh
   git clone https://github.com/phantasmagorie/hermes-schemalens.git
   cd hermes-schemalens
   ```

2. Choose your provider and model in the Hermes setup menu.

   ```sh
   hermes model
   ```

3. Launch the investigation. On Windows, use `py -3` in place of `python3` if that is how Python is installed.

   ```sh
   python3 case_agent.py solve
   ```

The model inspects the available tables and columns, selects fields to compare, checks missing matches and submits its recommendation. The tool records the SQL and the returned rows for each measurement. Two runs can take different routes through the same evidence.

## Inspect the recorded investigation

The walkthrough follows **OpenAI Codex** investigating a fresh copy of the fixture. For a new run on your machine, the launcher uses **Nous Research Hermes Agent** and your chosen model. Both runners use the same case tools. [Read the agent's findings](examples/agent-run/README.md) · [Inspect its complete JSON trace](examples/agent-run/trace.json)

| Link the agent tested | SQLite result | What the integration team learns |
| --- | ---: | --- |
| `DX03.REF_A → EV02.EV_ID` | 9 / 10 | Stronger candidate. One populated key, `9999`, has no matching encounter. |
| `DX03.REF_B → EV02.EV_ID` | 3 / 10 | A few matching values alone give weak support for a join. |
| `EV02.PT_REF → PT01.PT_ID` | 8 / 8 | SQLite also declares this visit-to-patient link as a foreign key. |

The denominator is the number of populated references. Each diagnosis field also has one null. The source owner still needs to confirm which encounter the field represents before the team builds on it.

[![The recorded Codex investigation. At event seven the agent proposes REF_A and explains why the match count alone cannot establish its meaning.](docs/agent-verdict.png)](examples/agent-run/README.md)

### Walkthrough chapters · 4 min 33 s

| Time | What to watch |
| --- | --- |
| 0:00 | The question the agent receives and the evidence it must produce. |
| 0:32 | The agent opens the catalog and identifies the declared visit-to-patient relationship. |
| 1:04 | It tests both diagnosis references and inspects the missing encounter key. |
| 2:15 | It submits a candidate mapping and a question for the source-system owner. |
| 2:52 | In the live workbench, one diagnosis reference changes. The join is rerun. |
| 3:53 | Set up Hermes for a fresh investigation or replay the recorded SQL. |

## Verify the agent's evidence

From the repository root run:

```sh
python3 case_agent.py verify examples/agent-run/trace.json
python3 -m unittest discover -v
```

Look for `"verified": true` in the replay and `OK` at the end of the tests. The replay runs the captured measurements against a fresh in-memory SQLite database. To verify a **new** agent investigation, replace the example path with the one printed by the launcher. Verification runs offline. [GitHub verification runs](https://github.com/phantasmagorie/hermes-schemalens/actions/workflows/verify.yml)

## Repeat the live test

**What would change if diagnosis 30 referred to an existing encounter?** To follow the mouse clicks in the video, install the workbench in a virtual environment.

<details>
<summary>Open the workbench on macOS or Linux</summary>

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-gui.txt
.venv/bin/python workbench.py
```

</details>

<details>
<summary>Open the workbench on Windows PowerShell</summary>

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-gui.txt
.\.venv\Scripts\python.exe workbench.py
```

</details>

Click **Run baseline** and select **DX03.REF_A**. Change diagnosis 30's reference from `9999` to `1008`. Click **Run edited fixture**. REF_A now matches **10/10**, REF_B stays at **3/10**, and the catalog still has no foreign-key declaration for REF_A.

![Desktop workbench with the pixel arrow pointing to REF_A's measured coverage](preview.png)

For the same check in a terminal, copy `fixture.sql` to `fixture-edited.sql` and append the following to the copy:

```sql
UPDATE DX03 SET REF_A = 1008 WHERE DX_ID = 30;
```

```sh
python3 demo.py
python3 demo.py --fixture fixture-edited.sql --out output-edited
```

Open `output/report.html` and `output-edited/report.html` to compare the two reports. To have the **agent** investigate this variation, run `python3 case_agent.py solve --fixture fixture-edited.sql`.

## Project notes

The fixture contains five synthetic patients, eight encounters and eleven diagnoses. The SQLite case tools, HTML report and workbench use this data. A separate script illustrates how to repeat the SQL in an empty Oracle development schema. Live Oracle execution is unverified. [Case toolkit](case_agent.py) · [Oracle replay instructions](oracle/README.md) · [Bundled typeface license](fonts/OFL.txt)
