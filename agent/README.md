# Ask an agent about the evidence

If you use **Hermes Agent** with a configured model and local terminal/file tools, start Hermes in this repository and give it the following prompt. This runs the analysis through your agent and lets you ask follow-up questions about the results.

> Run `python3 demo.py` in this repository. Read `output/evidence.json`. Which diagnosis column would you investigate first? Compare both candidates using matched and populated counts, give one unmatched value, and distinguish catalog evidence from inference. Cite the SQL you used and say what the source-system owner should confirm.

For Windows, replace the command in the prompt with `py -3 demo.py`. Hermes uses the model and provider configured in your own installation. [Hermes Agent documentation](https://github.com/NousResearch/hermes-agent)

Alternatively, to use **a local model server directly**, start an OpenAI-compatible server on your own machine with native tool calling enabled and a model already loaded. The demo can request a short explanation backed by its measured evidence. Replace `YOUR_MODEL_ID` with the exact ID exposed by the server, for example a tool-capable Hermes model you already serve.

```sh
python3 demo.py --base-url http://127.0.0.1:8080/v1 --model YOUR_MODEL_ID
```

`local_model.py` lets the model request the schema or the measured relationships. The tool serves the completed analysis and accepts no SQL. The client prints model commentary in the terminal for review. The evidence files are written first and remain available if the optional model call fails.

## Example local server with Hermes 3

Install `llama-server` from the [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases). Download the [Hermes 3 tool-use template](https://raw.githubusercontent.com/ggml-org/llama.cpp/master/models/templates/NousResearch-Hermes-3-Llama-3.1-8B-tool_use.jinja) into the directory where you will start the server. Keep that filename. The first launch downloads the quantized model and needs an internet connection and several GB of disk space.

```sh
llama-server --host 127.0.0.1 --port 8080 --alias schemalens-hermes --jinja -hf bartowski/Hermes-3-Llama-3.1-8B-GGUF:Q4_K_M --chat-template-file NousResearch-Hermes-3-Llama-3.1-8B-tool_use.jinja
```

Once the server is ready, run this from the SchemaLens repository in a second terminal.

```sh
python3 demo.py --model schemalens-hermes
```

If the client reports that the model answered without retrieving evidence, check the selected chat template and tool support. The client only accepts commentary after the model has requested the measured relationships. The automated test exercises this protocol with a substitute server response. Hardware, model inference, and the optional setup above were outside the offline verification run. [llama.cpp function-calling guide](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md)
