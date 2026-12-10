# Connect Agentic SchemaLens MCP to your AI client

The server exposes five tools on your computer. Your MCP client starts the server, discovers its tools and makes them available to the model selected in that client. A tool call returns SQLite evidence to the model. You can use a hosted model or a local one if your chosen client supports its tool calls.

## Install the local server

Clone the repository or extract its ZIP. Open a terminal in the directory containing `schemalens_mcp.py` and `requirements-mcp.txt`. Use Python 3.10 or later. Install the SDK in a virtual environment, then print your connection settings.

**macOS or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python schemalens_mcp.py --print-config
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-mcp.txt
.\.venv\Scripts\python.exe schemalens_mcp.py --print-config
```

The output contains this server's name, the full path to the Python interpreter and the full path to the server script. Use the generated values for your own machine. Running these commands from the virtual environment ensures that the server process can import the MCP SDK.

## Register in your preferred client

### Claude Desktop

1. Open **Settings → Developer → Edit Config** to open `claude_desktop_config.json`.
2. Copy the server entry from `--print-config` into the existing `mcpServers` object. If the file is empty, paste the entire generated object.
3. Fully quit Claude Desktop, reopen it, then start a new chat. Open the available tools and enable **agentic-schemalens-mcp**.
4. Choose a model with tool support and submit the case prompt below. The executable runs locally. The selected model receives the observations that your client includes in its context. [Official local-server setup](https://modelcontextprotocol.io/docs/develop/connect-local-servers)

### Codex CLI

From the root of the checkout, register the virtual environment's interpreter as a stdio command. On macOS or Linux:

```sh
codex mcp add agentic-schemalens-mcp -- "$PWD/.venv/bin/python" "$PWD/schemalens_mcp.py"
codex mcp list
```

On Windows PowerShell:

```powershell
codex mcp add agentic-schemalens-mcp -- "$PWD\.venv\Scripts\python.exe" "$PWD\schemalens_mcp.py"
codex mcp list
```

Open a new Codex session, select a model available to your account and submit the case prompt. [Codex MCP configuration](https://developers.openai.com/codex/mcp/) · [Codex CLI installation](https://developers.openai.com/codex/cli/) · [Codex sign-in](https://developers.openai.com/codex/auth/)

### VS Code or another local MCP host

In VS Code, run **MCP: Add Server** from the Command Palette, choose **Command (stdio)**, and enter the executable and script paths produced by `--print-config`. Name the server `agentic-schemalens-mcp` and start it. In the chat tools selector, enable the server's five tools and choose a model that can call them. In a JSON-based VS Code setup, the top-level key is `servers`; each server entry has `type: "stdio"`, `command` and `args`. [VS Code MCP setup](https://code.visualstudio.com/docs/agent-customization/mcp-servers)

In another host, look for **local MCP server** or **stdio**. Use the same executable and arguments. A client that accepts only remote HTTP connectors cannot launch this local server. [MCP architecture](https://modelcontextprotocol.io/docs/learn/architecture)

## Check the connection and ask the first question

A successful connection lists `start_investigation`, `inspect_catalog`, `profile_relationship`, `sample_orphans` and `conclude_investigation`. Ask the model:

> Use Agentic SchemaLens MCP. Investigate which diagnosis field links to a hospital visit and which visit field links to a patient. Start a new investigation, compare the plausible joins, inspect any missing keys and submit a recommendation with a question for the source-system owner. Cite the measured counts.

The first tool returns a `run_id`. The client passes it on later calls so your run stays separate from other investigations. After the conclusion, the server replays the evidence and returns the verification result. The `trace_file` from the start response is relative to the server's runs directory, normally `output/mcp-runs/` inside the checkout. For another writable location, append `--runs-dir` and an absolute directory path to the server's `args`.

## Verify and troubleshoot

| Symptom | Check |
| --- | --- |
| Server does not appear | Confirm the config uses absolute paths to the virtual environment's Python and the script. Restart the client. |
| Server starts but tools are unavailable | Enable its tools in the chat and choose a model that supports tool calling. |
| Import error for `mcp` | Install `requirements-mcp.txt` using the same interpreter named in `command`. |
| Cannot write a run | Choose a writable directory with `--runs-dir`. |
| The server is quiet in a terminal | It is waiting for MCP messages on stdin. Use `--print-config` to print settings, or let the client start the server. |

From the repository root, verify a completed run with `python3 case_agent.py verify PATH/TO/trace.json`. To test the connection without using model credits, run `.venv/bin/python -m unittest -v test_mcp_server` (use the venv's `python.exe` on Windows). The test uses a real SDK client and child server processes over stdio. [Filmed agent investigation](../examples/agent-run/README.md) · [Separate recorded MCP run](../examples/mcp-run/trace.json)

## Terminal-only agents

If your preferred agent can run terminal tools but lacks MCP support, run `python3 case_agent.py prepare` and open the generated workspace with that agent. Ask it to read `TASK.md` and solve the case. With a configured Codex CLI, `python3 case_agent.py solve` launches that terminal investigation directly. These routes use the same case measurements and trace format.
