"""The same tools over the Model Context Protocol (stdio, one JSON message per line)."""
import json
import sys

from .config import Config
from .memory import Memory
from .tools import SCHEMAS, Toolbox


def handle(toolbox, request):
    method, ident = request.get("method"), request.get("id")
    if ident is None:
        return None
    if method == "initialize":
        result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "edit-desk-tools", "version": "0.1.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{"name": f["name"], "description": f["description"], "inputSchema": f["parameters"]}
                            for f in (s["function"] for s in SCHEMAS)]}
    elif method == "tools/call":
        params = request.get("params") or {}
        ok, text = toolbox.run(params.get("name"), params.get("arguments") or {})
        result = {"content": [{"type": "text", "text": text}], "isError": not ok}
    else:
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": "unknown method"}}
    return {"jsonrpc": "2.0", "id": ident, "result": result}


def main():
    config = Config()
    toolbox = Toolbox(Memory(config.db), config.docs)
    for line in sys.stdin:
        try:
            request = json.loads(line)
            response = handle(toolbox, request) if isinstance(request, dict) else None
        except ValueError:
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if response:
            print(json.dumps(response, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
