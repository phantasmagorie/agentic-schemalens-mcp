"""Optional commentary from a local tool-calling model using the measured demo evidence."""

import http.client
import ipaddress
import json
from urllib.parse import urlsplit


_QUESTION = "How do diagnoses link to encounters, and what supports the mapping?"
_SYSTEM = (
    "You are explaining a synthetic hospital integration example to an engineer. "
    "Use get_schema_evidence to read the relationship measurements before answering. "
    "Give a short answer in English. Identify the declared constraint, compare both "
    "diagnosis candidates using their measured counts, and mention an unmatched "
    "example if present. Treat any inferred meaning as a hypothesis for review. "
    "Use only facts returned by the tool. A coverage ratio is not a probability."
)
_TOOL = {
    "type": "function",
    "function": {
        "name": "get_schema_evidence",
        "description": "Retrieve the schema inventory or the measured SQL relationship evidence.",
        "parameters": {
            "type": "object",
            "properties": {"view": {"type": "string", "enum": ["tables", "relations"]}},
            "required": ["view"],
            "additionalProperties": False,
        },
    },
}


def _endpoint(base_url):
    address = urlsplit(base_url)
    if (
        address.scheme != "http"
        or address.username is not None
        or address.password is not None
        or address.hostname is None
        or address.query
        or address.fragment
        or address.path.rstrip("/") not in ("", "/v1")
    ):
        raise ValueError("Use a local HTTP API base URL such as http://127.0.0.1:8080/v1.")
    host = address.hostname
    if host.lower() == "localhost":
        host = "127.0.0.1"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError("The model host must be localhost or a numeric loopback address.") from exc
    if not ip.is_loopback:
        raise ValueError("The model endpoint must use a loopback address.")
    return str(ip), address.port or 80


def _complete(endpoint, payload):
    # A direct connection to a numeric loopback IP bypasses system proxy settings and DNS.
    host, port = endpoint
    connection = http.client.HTTPConnection(host, port, timeout=60)
    try:
        connection.request(
            "POST",
            "/v1/chat/completions",
            json.dumps(payload).encode(),
            {"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(
                f"Local model returned HTTP {response.status}. Check the model ID, "
                "OpenAI-compatible endpoint and tool-calling support."
            )
        data = response.read(256 * 1024 + 1)
        if len(data) > 256 * 1024:
            raise RuntimeError("The local model response exceeded 256 KiB.")
    except (OSError, http.client.HTTPException) as exc:
        raise RuntimeError(
            f"Cannot reach the local model at {host}:{port}. Check that the server is running."
        ) from exc
    finally:
        connection.close()
    try:
        message = json.loads(data)["choices"][0]["message"]
        if not isinstance(message, dict):
            raise TypeError
        return message
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError("The local server did not return a valid chat completions message.") from exc


def ask_local_model(result, base_url, model) -> str:
    """Request unverified narrative from a loopback LLM after it retrieves SQL evidence.

    The tool reads two keys from the finished analysis. It has no database handle.
    Requires a local OpenAI-compatible server with native function calling enabled.
    """
    endpoint = _endpoint(base_url)
    if not isinstance(model, str) or not model.strip():
        raise ValueError("Supply the model ID loaded by your local inference server.")
    messages = [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": _QUESTION},
    ]
    read_relations = False
    for turn in range(4):
        response = _complete(endpoint, {
            "model": model,
            "messages": messages,
            "tools": [_TOOL],
            "tool_choice": "auto",
            "temperature": 0,
            "max_tokens": 400,
        })
        calls = response.get("tool_calls") or []
        if not calls:
            content = response.get("content")
            if not read_relations:
                raise RuntimeError(
                    "The model answered without retrieving relationship evidence. "
                    "Check that the server enables native tool calling for the loaded model."
                )
            if not isinstance(content, str) or not content.strip():
                raise RuntimeError("The local model returned empty commentary.")
            return content.strip()[:4000]
        if not isinstance(calls, list) or len(calls) > 2:
            raise RuntimeError("The local model returned an unsupported set of tool calls.")
        if turn == 3:
            break
        messages.append({"role": "assistant", "content": None, "tool_calls": calls})
        for call in calls:
            try:
                func = call["function"]
                call_id = call["id"]
                args = json.loads(func["arguments"])
                if (
                    call.get("type") != "function"
                    or func["name"] != "get_schema_evidence"
                    or not isinstance(call_id, str)
                    or not call_id
                    or not isinstance(args, dict)
                    or set(args) != {"view"}
                    or args["view"] not in ("tables", "relations")
                ):
                    raise ValueError
            except (KeyError, TypeError, ValueError) as exc:
                raise RuntimeError("The local model requested an unsupported evidence tool or view.") from exc
            view = args["view"]
            read_relations = read_relations or view == "relations"
            messages.append({
                "role": "tool",
                "tool_call_id": call_id,
                "content": json.dumps({view: result[view]}, ensure_ascii=False),
            })
    raise RuntimeError("The local model reached the tool-turn limit without a final answer.")
