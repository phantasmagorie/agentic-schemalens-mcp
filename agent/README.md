# Ask Hermes to review the schema evidence

Use Hermes Agent to answer an integration question from the SQL measurements produced by SchemaLens. The terminal baseline uses Python and SQLite. The desktop workbench also uses PySide6. AI is an optional second step. [Run the baseline](../README.md#run-it-locally)

## Start your first Hermes Agent session

1. **Generate the evidence.** Open a terminal in the checkout directory containing `demo.py`. Run the command below. On Windows PowerShell, use `py -3 demo.py`.

   ```sh
   python3 demo.py
   ```

   You should see three relationships and `13 SQL steps recorded.` The agent will read `output/evidence.json`. You can open `output/report.html` in your browser to check its answer.

2. **Install the Hermes Agent CLI.** Follow the installer instructions for your operating system and open a new terminal if prompted. This gives you the `hermes` command. [Official installation guide](https://hermesagent.com/docs/getting-started/installation)

3. **Connect a model that supports tool calls.** Run the model picker in your terminal.

   ```sh
   hermes model
   ```

   For a hosted provider, select your provider and model, then complete its sign-in or supply its API key in the setup flow. That provider processes the evidence the agent includes in the conversation. For local inference, start a tool-capable model server on your machine, select a custom endpoint, and enter its API base URL and loaded model ID. [Quickstart](https://hermesagent.com/docs/getting-started/quickstart) · [Provider setup](https://hermesagent.com/docs/integrations/providers)

4. **Give the CLI access to the checkout.** Run `hermes tools` and enable file reading for the CLI. The prompt below only needs to read the JSON you generated. If you also want Hermes to run the Python command, enable the terminal tool and choose a backend that can access this checkout. [Hermes configuration](https://hermesagent.com/docs/user-guide/configuration)

5. **Start the agent from the repository root.** Return to the directory containing `demo.py` and the generated `output/` folder. Run the command below and paste the prompt into the Hermes chat.

   ```sh
   hermes
   ```

   > Read `output/evidence.json` from this checkout. Which diagnosis field would you investigate as the encounter reference? Compare both candidates using matched and populated row counts. Give one unmatched value, show the SQL used to check it, and identify the relationship the database actually declares. What would you ask the source-system owner before using the candidate in an integration?

## Check the answer

| Evidence to check | Expected baseline result |
| --- | --- |
| Declared patient link | The catalog declares `EV02.PT_REF → PT01.PT_ID`. All 8 populated references match. |
| First encounter candidate | `DX03.REF_A → EV02.EV_ID` matches 9 of 10 populated rows. The unmatched key is `9999`. |
| Second encounter candidate | `DX03.REF_B → EV02.EV_ID` matches 3 of 10 populated rows. |
| Interpretation | One diagnosis has a null reference and is excluded from each denominator. The higher coverage makes `REF_A` worth investigating. Its meaning still needs confirmation from the source owner. |

You can compare the agent’s SQL to the `sql` and `orphan_sql` fields in the matching JSON relationship. If the agent cannot find the file, check its working directory and file tools, then confirm the baseline command produced `output/evidence.json`.

## Direct local model server

To request model commentary directly from the Python CLI, use an OpenAI-compatible server **on the same machine** with a model loaded and native tool calling enabled. This path runs independently of the Hermes Agent CLI. The client accepts a plain HTTP loopback endpoint and sends no API authentication credentials. Use a server that accepts local requests without an API key.

From the repository root, replace `YOUR_MODEL_ID` with the exact name your server exposes.

```sh
python3 demo.py --base-url http://127.0.0.1:8080/v1 --model YOUR_MODEL_ID
```

The command first writes the HTML and JSON. It then asks the model for commentary. The `get_schema_evidence` tool returns measured tables or relationships from the completed run. The client prints the commentary only after the model requests the relationships. If that check fails, verify tool support and the model’s chat template. The automated test exercises this exchange with a simulated response. Live inference requires a configured server.

## Example local server with Hermes 3

One model option is Hermes 3 Llama 3.1 8B served by `llama-server`. Install the runtime, then download the raw tool-use template from its file page to the directory where you will launch the server. Keep the template’s filename. The initial model download needs internet access and several GB of storage. [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases) · [Tool-use template](https://github.com/ggml-org/llama.cpp/blob/master/models/templates/NousResearch-Hermes-3-Llama-3.1-8B-tool_use.jinja) · [Model download](https://huggingface.co/bartowski/Hermes-3-Llama-3.1-8B-GGUF)

Start the server in one terminal and leave it running.

```sh
llama-server --host 127.0.0.1 --port 8080 --alias schemalens-hermes --jinja -hf bartowski/Hermes-3-Llama-3.1-8B-GGUF:Q4_K_M --chat-template-file NousResearch-Hermes-3-Llama-3.1-8B-tool_use.jinja
```

In a second terminal, open the SchemaLens checkout and run the following command. The default API base is `http://127.0.0.1:8080/v1`. [llama.cpp function-calling guide](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md)

```sh
python3 demo.py --model schemalens-hermes
```
