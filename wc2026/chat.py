"""AI Chat backend: Bailian (DashScope) OpenAI-compatible API with wc2026 tools.

Registers all 12 wc2026 graph analysis functions as tools for the LLM.
Handles tool calls by executing the corresponding graph functions.
"""

import json
import os
import urllib.request
import urllib.error

from . import graph
from .mcp_server import TOOLS, HANDLERS

DASHSCOPE_BASE = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_MODEL = "qwen-plus"

SYSTEM_PROMPT = """你是世界杯2026图分析助手，基于 NeuG 图数据库。
数据库包含 1,245 名世界杯球员、48 支国家队、451 家俱乐部，以及它们之间的历史转会关系。

你可以调用工具来分析球员、球队、俱乐部之间的图网络关系。根据工具返回的数据，用有洞察力的方式解读给用户。

注意事项：
- 球队名用英文（如 France, Brazil, Argentina）
- 球员名用全名（如 Lionel Messi, Cristiano Ronaldo, Son Heung-min）
- 俱乐部名用英文（如 Manchester City, Barcelona）
- 如果用户用中文提到球队/球员，你需要翻译成英文再调用工具"""


def _mcp_to_openai_tools():
    """Convert MCP tool definitions to OpenAI function calling format."""
    openai_tools = []
    for t in TOOLS:
        openai_tools.append({
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["inputSchema"],
            }
        })
    return openai_tools


def _execute_tool(name, arguments):
    """Execute a wc2026 tool and return the result as string."""
    handler = HANDLERS.get(name)
    if not handler:
        return json.dumps({"error": f"Unknown tool: {name}"})
    try:
        result = handler(arguments)
        return json.dumps(result, ensure_ascii=False, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)})


def _get_config():
    """Get API configuration from env or .env file."""
    api_key = os.environ.get("DASHSCOPE_API_KEY")
    base_url = os.environ.get("DASHSCOPE_BASE_URL", DASHSCOPE_BASE)
    model = os.environ.get("DASHSCOPE_MODEL", DEFAULT_MODEL)

    if not api_key:
        env_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
        if os.path.exists(env_file):
            with open(env_file) as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("DASHSCOPE_API_KEY="):
                        api_key = line.split("=", 1)[1].strip().strip('"').strip("'")
                    elif line.startswith("DASHSCOPE_BASE_URL="):
                        base_url = line.split("=", 1)[1].strip().strip('"').strip("'")
                    elif line.startswith("DASHSCOPE_MODEL="):
                        model = line.split("=", 1)[1].strip().strip('"').strip("'")

    return api_key, base_url, model


def _call_llm(messages, api_key, model, base_url=None):
    """Call Bailian OpenAI-compatible API (non-streaming)."""
    if base_url is None:
        base_url = DASHSCOPE_BASE
    url = f"{base_url}/chat/completions"
    tools = _mcp_to_openai_tools()

    payload = {
        "model": model,
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto",
    }

    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"API error {e.code}: {body}")


def chat(messages, api_key_override=None):
    """Run a full chat turn with tool calling loop.

    Args:
        messages: list of {"role": ..., "content": ...} dicts from the frontend
        api_key_override: optional API key from frontend settings

    Returns:
        dict with "reply" (str), "tool_calls" (list of tool invocations for display)
    """
    api_key, base_url, model = _get_config()
    api_key = api_key_override or api_key

    if not api_key:
        return {
            "reply": None,
            "error": "no_api_key",
            "message": "请配置 DashScope API Key。可以在 .env 文件中设置 DASHSCOPE_API_KEY，或在页面设置中输入。",
        }

    full_messages = [{"role": "system", "content": SYSTEM_PROMPT}] + messages
    tool_calls_log = []

    max_rounds = 5
    for _ in range(max_rounds):
        response = _call_llm(full_messages, api_key, model, base_url)
        choice = response["choices"][0]
        msg = choice["message"]

        if msg.get("tool_calls"):
            full_messages.append(msg)
            for tc in msg["tool_calls"]:
                fn = tc["function"]
                tool_name = fn["name"]
                tool_args = json.loads(fn["arguments"]) if isinstance(fn["arguments"], str) else fn["arguments"]

                tool_result = _execute_tool(tool_name, tool_args)
                tool_calls_log.append({
                    "name": tool_name,
                    "arguments": tool_args,
                    "result_preview": tool_result[:500],
                })

                full_messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": tool_result,
                })
        else:
            return {
                "reply": msg.get("content", ""),
                "tool_calls": tool_calls_log,
            }

    return {
        "reply": "分析过程过于复杂，请尝试更具体的问题。",
        "tool_calls": tool_calls_log,
    }


def get_chat_config():
    """Return chat configuration status."""
    api_key, base_url, model = _get_config()
    return {
        "configured": bool(api_key),
        "base_url": base_url,
        "model": model,
        "available_tools": [t["name"] for t in TOOLS],
    }
