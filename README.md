# Hermes SchemaLens

An offline Python and SQLite demo for tracing diagnoses to hospital encounters in a synthetic legacy database. Two fields look like visit IDs. SchemaLens measures both and shows the SQL behind each result.

**To reproduce the demo:** run `python3 demo.py` with Python 3.10+. SQLite produces the evidence and the four tests run offline. You can do the whole exercise without AI or an API key. To follow the mouse clicks in the video, add the [PySide6 desktop interface](#follow-along-in-the-desktop-workbench).

**To ask AI about the results:** install Hermes Agent and configure a tool-capable model from a provider or a local server. The agent reads the evidence you already generated. [Install and configure Hermes for this case](agent/README.md)

![Two candidate encounter references. REF_A matches 9 of 10 populated values and REF_B matches 3 of 10.](docs/readme-cover.png)

**[Walkthrough chapter guide · 6:28](#follow-along-in-the-desktop-workbench)** · [Run it locally](#run-it-locally) · [Repeat the live test](#repeat-the-live-test) · [Verify the results](#verify-the-results)

## Run it locally

**1. Get the project.** Clone it, or choose **Code → Download ZIP**, extract it, and open a terminal in the folder containing `demo.py`.

```sh
git clone https://github.com/phantasmagorie/hermes-schemalens.git
cd hermes-schemalens
```

**2. Run the baseline.** On macOS or Linux, run the command below. In Windows PowerShell, use `py -3` in place of `python3` in the terminal examples.

```sh
python3 demo.py
```

**3. Open the report.** Double-click `output/report.html`. Under **Coverage**, compare the two diagnosis references against the encounter key, `EV02.EV_ID`. Under **SQL evidence**, open a relationship to see the queries behind its count. The 13 executed SQL statements are also recorded in `output/evidence.json`.

| Source field | Matches | What to check |
| --- | ---: | --- |
| `EV02.PT_REF` | 8 / 8 | The database declares a foreign key to the patient ID, `PT01.PT_ID`. |
| `DX03.REF_A` | 9 / 10 | Diagnosis 30 refers to encounter `9999`, which is missing. |
| `DX03.REF_B` | 3 / 10 | Seven populated references fail to match an encounter. |

Each candidate has ten populated rows. One additional diagnosis has a null reference and is counted separately. Repeated references count once per diagnosis row.

## Repeat the live test

Visit `1008` exists. What changes if diagnosis 30 points to that visit?

1. Open [fixture.sql](fixture.sql) in a text editor and save a copy beside it named `fixture-edited.sql`.
2. Append this statement to the copy and save it.

   ```sql
   UPDATE DX03 SET REF_A = 1008 WHERE DX_ID = 30;
   ```

3. Run the edited fixture and write its report to a separate folder.

   ```sh
   python3 demo.py --fixture fixture-edited.sql --out output-edited
   ```

Open `output-edited/report.html`. **REF_A now matches 10/10. REF_B stays at 3/10.** REF_A is still marked **Candidate**. Before using it in an integration, ask the source owner whether the field records the encounter where the diagnosis was made.

## Verify the results

```sh
python3 -m unittest -v test_demo
```

The final lines should say `Ran 4 tests` and `OK`. The tests cover the baseline counts and SQL trace, the one-record change, the generated reports, and the optional model’s evidence request using a simulated response. Each GitHub run also generates the baseline report. [View the verification runs on GitHub](https://github.com/phantasmagorie/hermes-schemalens/actions/workflows/verify.yml)

## Use Hermes Agent with AI

For an interactive explanation of the SQL results, install **Hermes Agent** and configure access to a model that can use tools. You can use a hosted provider or a local model server. The offline demo above runs on its own.

1. Install Hermes Agent for your operating system. [Official installation guide](https://hermesagent.com/docs/getting-started/installation)
2. Run `hermes model` and select your provider and model. For a local server, select a custom endpoint and enter its base URL and model ID. [Provider and model configuration](https://hermesagent.com/docs/integrations/providers)
3. Run `python3 demo.py`, then start `hermes` in the same folder with local file access enabled. Ask it to read `output/evidence.json` and explain why `REF_A` still needs review. Compare its answer with the SQL in the report. [Step-by-step example and expected answer](agent/README.md)

## Follow along in the desktop workbench

Run one of the two command blocks below from the project folder. The first two commands install the optional interface. The third opens the same workbench shown in the video.

<details>
<summary><strong>macOS or Linux</strong></summary>

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-gui.txt
.venv/bin/python workbench.py
```

</details>

<details>
<summary><strong>Windows PowerShell</strong></summary>

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-gui.txt
.\.venv\Scripts\python.exe workbench.py
```

</details>

![Workbench with the pixel arrow pointing at REF_A’s 9/10 match count](preview.png)

| Video time | What to do |
| --- | --- |
| 0:00 | Choose what you want to run. The demo uses Python and SQLite. Hermes Agent and a model are an optional follow-up. |
| 0:28 | Follow the path from a diagnosis to an encounter and its patient. |
| 1:10 | Click **Run baseline**. Find the declared patient link. |
| 1:49 | Select **DX03.REF_A**. Compare both candidates and find the unmatched key. |
| 2:47 | Open **SQL evidence**. Follow the join and the two counts. |
| 3:47 | Change diagnosis 30’s reference to `1008`. Predict the new count. |
| 4:25 | Click **Run edited fixture**. Read the new count and the relationship status. |
| 5:13 | Click **Run tests** and check the four results. |
| 5:56 | Follow the optional AI setup. Choose your model with `hermes model`, launch `hermes` in the checkout, and ask it to read `output/evidence.json`. |

**Open HTML report** opens the current desktop run in your browser. The desktop workbench keeps those files until you close it. The terminal commands above create reports you can keep.

## How the evidence is built

The fixture contains five patients, eight encounters and eleven diagnoses. Their table roles are supplied with the case. The analysis loads the trusted fixture in memory, enables query-only mode, reads the database catalog and checks each eligible integer field in the diagnosis table against the encounter key. [Read the analysis engine](engine.py)

- **Direct local inference.** The optional `--model` flag calls a tool-capable model server on your own machine. This route uses the SchemaLens Python client. [Local server setup](agent/README.md#example-local-server-with-hermes-3)
- **Oracle.** The optional SQL replay loads the synthetic records into an empty, disposable Oracle development schema and queries Oracle’s catalog. The walkthrough and automated checks run on SQLite. The Oracle replay has not been verified on a live instance. [Oracle replay instructions](oracle/README.md)

The workbench and portable HTML report bundle Liberation Mono. [Typeface license](fonts/OFL.txt)
