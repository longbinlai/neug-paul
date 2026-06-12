"""MCP server exposing World Cup 2026 graph analysis as LLM tools.

Usage:
    python -m wc2026.mcp_server

Configure in Claude Code (.claude/settings.json):
    {
      "mcpServers": {
        "wc2026": {
          "command": "python",
          "args": ["-m", "wc2026.mcp_server"],
          "cwd": "/path/to/neug-worldcup-2026"
        }
      }
    }
"""

import json
import sys

try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import TextContent, Tool

    HAS_MCP = True
except ImportError:
    HAS_MCP = False

from . import graph
from .db import close

TOOLS = [
    {
        "name": "wc2026_connect",
        "description": (
            "Find the shortest connection between two World Cup 2026 players "
            "through shared clubs and national teams. "
            "Example: connect('Messi', 'Son Heung-min') shows the chain of "
            "players and clubs/teams linking them."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "player_a": {"type": "string", "description": "First player name (fuzzy match supported)"},
                "player_b": {"type": "string", "description": "Second player name (fuzzy match supported)"},
            },
            "required": ["player_a", "player_b"],
        },
    },
    {
        "name": "wc2026_xray",
        "description": (
            "Pre-match intelligence report: analyze club connections between "
            "two national teams. Shows shared clubs, former teammate pairs, "
            "familiarity index, and bridge players."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "team_a": {"type": "string", "description": "First team name"},
                "team_b": {"type": "string", "description": "Second team name"},
            },
            "required": ["team_a", "team_b"],
        },
    },
    {
        "name": "wc2026_dna",
        "description": (
            "Analyze a national team's squad structure: club factions "
            "(groups of teammates from the same club), lone wolves, "
            "and overall squad cohesion."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "team": {"type": "string", "description": "Team name"},
            },
            "required": ["team"],
        },
    },
    {
        "name": "wc2026_darkhorse",
        "description": (
            "Find dark horse teams: those underrated by FIFA rankings "
            "but well-connected in the global club network. Graph power "
            "is computed from club connectivity."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "wc2026_empire",
        "description": (
            "Rank clubs by their World Cup 2026 influence: how many "
            "national teams and players each club contributes."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "wc2026_predict",
        "description": (
            "Predict the outcome of a World Cup match using graph analysis. "
            "Combines network power, squad cohesion, and familiarity to make "
            "a prediction with confidence % and reasoning."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "team_a": {"type": "string", "description": "First team name"},
                "team_b": {"type": "string", "description": "Second team name"},
            },
            "required": ["team_a", "team_b"],
        },
    },
    {
        "name": "wc2026_simulate",
        "description": (
            "Simulate the entire World Cup 2026 tournament using graph metrics. "
            "Predicts group stage results, knockout bracket, and ultimate champion."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "wc2026_stats",
        "description": (
            "Overview statistics of the World Cup 2026 graph: "
            "node/edge counts, average path distances, most diverse teams."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "wc2026_betrayal",
        "description": (
            "Betrayal Index: find all pairs of World Cup players from two "
            "opposing teams who shared a club historically. Shows temporal "
            "overlap (years as teammates), current teammates, and a betrayal "
            "intensity score. Great for pre-match drama."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "team_a": {"type": "string", "description": "First team name"},
                "team_b": {"type": "string", "description": "Second team name"},
            },
            "required": ["team_a", "team_b"],
        },
    },
    {
        "name": "wc2026_injury",
        "description": (
            "Injury Impact Simulator: compute how much a team loses if a "
            "key player is injured. Measures connectivity drop, lost teammate "
            "links, and whether the player is a structural pillar of the "
            "squad's club network."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "player": {"type": "string", "description": "Player name (fuzzy match supported)"},
            },
            "required": ["player"],
        },
    },
    {
        "name": "wc2026_civilwar",
        "description": (
            "Club Civil War Rankings: find clubs whose World Cup players "
            "represent the most different national teams — teammates at club "
            "level who become rivals on the international stage. Shows "
            "potential matchup counts and group-stage wars."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "wc2026_alumni",
        "description": (
            "Club Alumni at the World Cup: find all World Cup players who "
            "ever played for a given club (current + historical via transfer "
            "records). Groups by national team, shows career timeline and "
            "stint periods."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "club": {"type": "string", "description": "Club name (fuzzy match supported)"},
            },
            "required": ["club"],
        },
    },
]

HANDLERS = {
    "wc2026_connect": lambda args: graph.find_connection(args["player_a"], args["player_b"]),
    "wc2026_predict": lambda args: graph.predict_match(args["team_a"], args["team_b"]),
    "wc2026_simulate": lambda args: graph.simulate_tournament(),
    "wc2026_xray": lambda args: graph.match_xray(args["team_a"], args["team_b"]),
    "wc2026_dna": lambda args: graph.team_dna(args["team"]),
    "wc2026_darkhorse": lambda args: graph.find_dark_horses(),
    "wc2026_empire": lambda args: graph.club_empires(),
    "wc2026_stats": lambda args: graph.graph_stats(),
    "wc2026_betrayal": lambda args: graph.betrayal(args["team_a"], args["team_b"]),
    "wc2026_injury": lambda args: graph.injury_impact(args["player"]),
    "wc2026_civilwar": lambda args: graph.civilwar(),
    "wc2026_alumni": lambda args: graph.alumni(args["club"]),
}


def run_mcp_server():
    """Run the MCP server using the mcp SDK."""
    import asyncio

    server = Server("wc2026")

    @server.list_tools()
    async def list_tools():
        return [Tool(**t) for t in TOOLS]

    @server.call_tool()
    async def call_tool(name, arguments):
        handler = HANDLERS.get(name)
        if not handler:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]
        try:
            result = handler(arguments or {})
            return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]
        except Exception as e:
            return [TextContent(type="text", text=json.dumps({"error": str(e)}))]

    async def main():
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())

    try:
        asyncio.run(main())
    finally:
        close()


def run_json_rpc_server():
    """Minimal JSON-RPC server over stdin/stdout (no mcp dependency)."""
    sys.stderr.write("wc2026 MCP server running (minimal JSON-RPC mode)\n")
    sys.stderr.write(f"Available tools: {', '.join(HANDLERS.keys())}\n")
    sys.stderr.flush()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue

        method = req.get("method", "")
        params = req.get("params", {})
        req_id = req.get("id")

        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {"name": "wc2026", "version": "0.1.0"},
                    "capabilities": {"tools": {}},
                },
            }
        elif method == "tools/list":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"tools": TOOLS},
            }
        elif method == "tools/call":
            tool_name = params.get("name", "")
            arguments = params.get("arguments", {})
            handler = HANDLERS.get(tool_name)
            if handler:
                try:
                    result = handler(arguments)
                    text = json.dumps(result, ensure_ascii=False, indent=2)
                except Exception as e:
                    text = json.dumps({"error": str(e)})
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": text}]},
                }
            else:
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
                }
        else:
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {},
            }

        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()

    close()


def main():
    if HAS_MCP:
        run_mcp_server()
    else:
        run_json_rpc_server()


if __name__ == "__main__":
    main()
