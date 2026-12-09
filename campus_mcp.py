"""Read-only MCP server for the campus guide, using JSON-RPC over stdio."""

import json
import sys

from campus_knowledge import parse_guide, rank_campus_texts
from campus_sources import assemble


def load_entries():
    data, _ = assemble()
    return parse_guide(data.decode("utf-8"))


PROTOCOLS = {"2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"}
TOOLS = [
    {
        "name": "search_campus",
        "description": "Find relevant campus guide entries. Returns original text with region, date and source; an empty result means no matching evidence was found.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "minLength": 1, "maxLength": 400},
                "limit": {"type": "integer", "minimum": 1, "maximum": 6, "default": 3},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "get_campus_entry",
        "description": "Read the complete original campus guide entry by its ID for citation verification.",
        "inputSchema": {
            "type": "object",
            "properties": {"entry_id": {"type": "string", "pattern": "^[A-Z]{2,8}(?:-[A-Z]{2,12})?-[0-9]{2,8}$"}},
            "required": ["entry_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
]


def tool_result(value, error=False):
    result = {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False)}]}
    if error:
        result["isError"] = True
    return result


def call_tool(name, arguments):
    if not isinstance(arguments, dict):
        return tool_result({"error": "Invalid arguments."}, True)
    if name == "search_campus":
        query = arguments.get("query")
        limit = arguments.get("limit", 3)
        if (set(arguments) - {"query", "limit"} or not isinstance(query, str)
                or not 1 <= len(query.strip()) <= 400 or type(limit) is not int
                or not 1 <= limit <= 6):
            return tool_result({"error": "Provide a query of 1–400 characters and a limit of 1–6."}, True)
        entries = load_entries()
        by_text = {entry.text: entry.entry_id for entry in entries}
        matches = rank_campus_texts(list(by_text), query, limit)
        return tool_result({"status": "found" if matches else "no_match",
                            "entries": [{"entry_id": by_text[text], "text": text}
                                        for text, _ in matches]})
    if name == "get_campus_entry":
        if set(arguments) != {"entry_id"} or not isinstance(arguments["entry_id"], str):
            return tool_result({"error": "Provide one entry ID."}, True)
        for entry in load_entries():
            if entry.entry_id == arguments["entry_id"]:
                return tool_result({"status": "found", "entry_id": entry.entry_id, "text": entry.text})
        return tool_result({"status": "no_match"})
    return tool_result({"error": "Unknown tool."}, True)


def respond(method, params):
    if method == "initialize":
        version = params.get("protocolVersion")
        return {"protocolVersion": version if version in PROTOCOLS else "2025-11-25",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "campus-knowledge", "version": "1.0.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        return call_tool(params.get("name"), params.get("arguments", {}))
    raise KeyError(method)


def main():
    for line in sys.stdin:
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            print(json.dumps({"jsonrpc": "2.0", "id": None,
                              "error": {"code": -32700, "message": "Parse error"}}), flush=True)
            continue
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
            print(json.dumps({"jsonrpc": "2.0", "id": None,
                              "error": {"code": -32600, "message": "Invalid request"}}), flush=True)
            continue
        if "id" not in message:
            continue
        reply = {"jsonrpc": "2.0", "id": message["id"]}
        params = message.get("params", {})
        try:
            if not isinstance(params, dict):
                raise TypeError()
            reply["result"] = respond(message["method"], params)
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        except TypeError:
            reply["error"] = {"code": -32602, "message": "Invalid params"}
        except (OSError, ValueError):
            reply["error"] = {"code": -32603, "message": "Campus guide could not be read."}
        print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
