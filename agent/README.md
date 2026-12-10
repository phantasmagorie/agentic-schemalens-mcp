# Run a schema investigation with Hermes Agent

The assignment is to identify the likely encounter reference in a synthetic diagnosis table. Hermes runs the investigation with the model you choose. Python exposes a small set of database tools; SQLite executes the measurements.

## Set up the agent

1. Install Python 3.10 or later. Check it with `python3 --version` (Windows: `py -3 --version`).
2. Install the Hermes Agent CLI for your platform, then open a new terminal and check `hermes --version`. [Official installation guide](https://hermesagent.com/docs/getting-started/installation)
3. Run `hermes model`. For a hosted model, choose the provider and complete its sign-in or API-key setup. For a local model, start a server that supports tool calls, choose its endpoint in Hermes, and enter its URL and model ID. The provider you select processes the synthetic observations that the agent receives. [Provider setup](https://hermesagent.com/docs/integrations/providers) · [Hermes quickstart](https://hermesagent.com/docs/getting-started/quickstart)
4. Configure a terminal backend that can see the checkout and run its Python interpreter. Run `hermes tools` to review the tools available to the CLI. The project launcher asks Hermes to use the terminal toolset. [Hermes CLI options](https://hermesagent.com/docs/user-guide/cli)
5. From the directory containing `case_agent.py` and `fixture.sql`, run:

   ```sh
   python3 case_agent.py solve
   ```

### Connecting a model on your own machine

For Ollama, download a model that supports tool calls, start the local service, and run `ollama list` to get the exact model name. In `hermes model`, select **Custom endpoint**, enter `http://localhost:11434/v1`, and choose that model. Default local Ollama accepts requests without an API key. Check the provider guide for the context window your Hermes version requires and size the server accordingly. [Ollama quickstart](https://docs.ollama.com/quickstart) · [Hermes and Ollama](https://docs.ollama.com/integrations/hermes) · [Hermes provider guide](https://hermesagent.com/docs/integrations/providers)

## What the model is responsible for

| Decision | What the agent can inspect |
| --- | --- |
| Which columns could connect a diagnosis and an encounter? | Table names, column types, primary keys and declared foreign keys from the database catalog. |
| How well does each proposed join work? | Counts of populated, matched and null references, then the source rows whose values have no target. |
| Is the stronger link established well enough for an integration? | Its measured coverage, the declared constraints, and the evidence that still needs confirmation from a source-system owner. |

If Hermes cannot launch, make sure `hermes --version` succeeds in the same terminal. If it starts but cannot use its tools, check the chosen model's tool-call support and whether the terminal backend can see the project. If you use a local server, leave it running for the entire session.

## Find and verify your run

The first investigation writes `output/agent-run/trace.json`. A second run uses a fresh directory and prints its path. To choose your own directory, use `python3 case_agent.py solve --run-dir output/my-investigation`.

Open the trace to see the sequence of tool calls. Each measurement includes the SQL plus the rows SQLite returned. The final event includes the agent's recommendation, its evidence and a question for the source owner. To verify the first run from a fresh in-memory database:

```sh
python3 case_agent.py verify output/agent-run/trace.json
```

Look for `"verified": true`. This rechecks the fixture fingerprint, tool calls, results and verdict record. Clinical meaning still requires the source owner's confirmation.

## Inspect the filmed run

The recording follows an **OpenAI Codex agent** working in an isolated folder with only the case tool and the synthetic fixture. To run the same assignment with Hermes, use the launcher above. Both agents use the same catalog, SQL measurement tools and evidence format. [Read the filmed investigation](../examples/agent-run/README.md) · [Recorded tool calls and SQL rows](../examples/agent-run/trace.json)

Another terminal-capable AI agent can take the same assignment. From a fresh folder containing `case_agent.py` and `fixture.sql`, initialize a run and print its instructions:

```sh
python3 case_agent.py start --driver "YOUR_AGENT_NAME"
python3 case_agent.py prompt
```

Give that prompt to the agent, allow it to run the case tool in the folder, and verify its completed trace. The driver label records the identity supplied at startup. It is not a provider attestation.
