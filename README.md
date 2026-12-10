# Agentic SchemaLens MCP

A local **Model Context Protocol (MCP) server** for investigating relationships in a synthetic SQLite database. Connect a tool-capable model through your preferred MCP client. The agent inspects schema metadata, chooses joins to measure and submits a candidate mapping. The server records each tool call, the SQL it executed and the returned rows.

[Connect a client](#connect-a-client) · [Tool reference](#tools) · [Recorded investigation](examples/agent-run/README.md) · [Verify a trace](#verify-a-trace)

![Matched diagnosis references. Nine of ten populated REF_A values match an encounter and three of ten REF_B values match.](docs/readme-cover.png)

## Connect a client

You need **Python 3.10+** and an MCP client that supports a **local stdio server** and tool calls. Choose the model in your client. Model access and authentication belong to that client. The Python server only needs the MCP SDK and the bundled synthetic case.

**1. Install the server.** Clone the repository, then run the setup for your platform from its root.

```sh
git clone https://github.com/phantasmagorie/agentic-schemalens-mcp.git
cd agentic-schemalens-mcp
```

| Platform | Create the environment | Install the dependency |
| --- | --- | --- |
| macOS / Linux | `python3 -m venv .venv` | `.venv/bin/python -m pip install -r requirements-mcp.txt` |
| Windows PowerShell | `py -3 -m venv .venv` | `.\.venv\Scripts\python.exe -m pip install -r requirements-mcp.txt` |

**2. Register the server in your client.** For Claude Desktop, print the configuration below, then merge the `agentic-schemalens-mcp` entry into your desktop MCP configuration. It contains the absolute paths on your computer. Fully quit and reopen the client.

```sh
.venv/bin/python schemalens_mcp.py --print-config
```

On Windows, use `.\.venv\Scripts\python.exe schemalens_mcp.py --print-config`. Other clients can use the same executable and arguments in their own configuration format. [Claude Desktop, Codex CLI and VS Code setup](agent/README.md)

**3. Choose your model and ask it to investigate.** Enable the server's tools in a new chat. You should see five tools, beginning with `start_investigation`. Give the agent this question:

> Use Agentic SchemaLens MCP to investigate how diagnoses link to visits and how visits link to patients. Inspect the database, compare plausible joins, show the SQL evidence and recommend what to confirm with the source-system owner.

## Tools

The client starts the Python server as a subprocess and communicates over standard input and output. On connection, the client discovers the tool names and argument schemas with `tools/list`. When the agent requests a measurement, the client sends `tools/call`. SchemaLens executes a bounded query and returns structured results. The agent uses those results to decide what to ask next. [MCP tool specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

| Tool | Inputs | Output |
| --- | --- | --- |
| `start_investigation` | None | Case question, new `run_id` and trace filename |
| `inspect_catalog` | `run_id` | Tables, column types, primary keys and declared foreign keys |
| `profile_relationship` | `run_id`, `source`, `target` | Executed SQL and counts of populated, matched, null and unmatched rows |
| `sample_orphans` | `run_id`, `source`, `target` | Executed SQL and up to three distinct source keys missing from the target |
| `conclude_investigation` | `run_id`, proposed and declared columns, finding and owner question | Evidence-linked verdict and independent replay result |

Use column names in `TABLE.COLUMN` form. The target must be a single-column primary key. The server measures the fixed synthetic fixture in memory. It writes session state and a JSON trace under `output/mcp-runs/<run_id>/`. Set `--runs-dir` to choose another writable directory.

## Recorded case

The walkthrough follows **OpenAI Codex** using the case tools. The connection chapter then exercises the MCP server through the official Python SDK. The same server accepts requests from other compatible clients. [Read the recorded recommendation](examples/agent-run/README.md) · [Inspect the original trace](examples/agent-run/trace.json) · [Inspect a separate run over MCP](examples/mcp-run/trace.json)

| Relationship checked | Matches | Interpretation |
| --- | ---: | --- |
| `DX03.REF_A → EV02.EV_ID` | 9 / 10 | Stronger candidate. The value `9999` has no matching visit. |
| `DX03.REF_B → EV02.EV_ID` | 3 / 10 | Seven populated diagnosis references do not match. |
| `EV02.PT_REF → PT01.PT_ID` | 8 / 8 | The catalog also declares this visit-to-patient foreign key. |

Each diagnosis field has one null, excluded from its denominator. The data owner still needs to confirm what kind of encounter `REF_A` represents before an integration uses the mapping.

[![Recorded agent verdict and its qualification about overlapping integer identifiers](docs/agent-verdict.png)](examples/agent-run/README.md)

### Walkthrough chapters · 6 min 15 s

| Time | What to watch |
| --- | --- |
| 0:00 | The integration question and the recorded agent. |
| 0:32 | Inspect the catalog and find the declared patient link. |
| 1:04 | Compare candidate joins and inspect the unmatched key. |
| 2:15 | Read the agent's recommendation and its question for the source owner. |
| 2:52 | Watch one reference change, then rerun the join in the workbench. |
| 3:53 | Replay the recorded SQL against a fresh copy of the fixture. |
| 4:09 | Follow one request from the model through the MCP client to SQLite. |
| 4:29 | Install the server in a Python virtual environment. |
| 4:50 | Register the server in Claude Desktop using its executable and arguments. |
| 5:15 | Reload the client and discover the five tools. |
| 5:33 | Select a tool-capable model and give it the case. |
| 5:54 | Inspect the SQL and counts returned by an actual MCP call. |

## Verify a trace

From the repository root, replay either recorded case:

```sh
python3 case_agent.py verify examples/agent-run/trace.json
python3 case_agent.py verify examples/mcp-run/trace.json
```

Look for `"verified": true`. To check your own investigation, point the verifier at the `trace.json` inside your run folder. It checks the fixture fingerprint, reruns the logged measurements, and compares the SQL, returned rows and verdict. This verification runs offline.

To run the full test suite, including client/server transport tests, use the virtual environment where you installed the SDK:

```sh
.venv/bin/python -m unittest discover -v
```

On Windows, use the virtual environment's `python.exe`. [Latest verification runs](https://github.com/phantasmagorie/agentic-schemalens-mcp/actions/workflows/verify.yml)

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

Open `output/report.html` and `output-edited/report.html` to compare the two reports. The MCP server uses the original synthetic fixture. The two HTML reports let you compare the change independently.

## Project notes

The fixture contains five synthetic patients, eight encounters and eleven diagnoses. A separate SQL replay illustrates how the measurements translate to an empty Oracle development schema. Live Oracle execution is unverified. [Case toolkit](case_agent.py) · [MCP server](schemalens_mcp.py) · [Oracle replay](oracle/README.md) · [Typeface license](fonts/OFL.txt)
