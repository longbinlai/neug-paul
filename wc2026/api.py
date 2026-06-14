"""HTTP server for World Cup 2026 graph analysis dashboard.

Zero external dependencies — uses Python's built-in http.server.

Usage:
    python -m wc2026.api

Serves the API at /api/* and the static frontend at /.
"""

import json
import mimetypes
import os
import re
import sys
from http.server import HTTPServer, SimpleHTTPRequestHandler
from socketserver import ThreadingMixIn
from urllib.parse import urlparse, parse_qs

class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    """HTTPServer that handles each request in a separate thread."""
    daemon_threads = True

from . import graph
from . import schedule as sched
from .chat import chat, get_chat_config
from .db import get_connection
from .auth import (
    init_admin_user, verify_admin, create_session,
    validate_session, delete_session, cleanup_expired_sessions
)

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SITE_DIR = os.path.join(_PROJECT_ROOT, "site")


def _sanitize_error_message(msg: str) -> str:
    """Remove internal paths from error messages."""
    # 移除看起来像文件路径的内容
    msg = re.sub(r'/[^\s:]+(?:/[^\s:]+)*', '[path hidden]', msg)
    # 如果清理后消息太短或为空，返回通用消息
    if len(msg.strip()) < 10:
        return "Invalid input"
    return msg


# Initialize admin user on module load (first time only)
_admin_password = init_admin_user()
if _admin_password:
    print("=" * 60)
    print("  FIRST TIME INITIALIZATION - Admin Credentials Generated")
    print("=" * 60)
    print(f"  Username: admin")
    print(f"  Password: {_admin_password}")
    print("=" * 60)
    print("  Please save this password securely. It will NOT be shown again.")
    print("=" * 60)


def _teams_handler(params):
    conn = get_connection()
    result = conn.execute(
        "MATCH (t:Team) RETURN t.name, t.group_name, t.fifa_ranking, t.confederation "
        "ORDER BY t.name"
    )
    teams = []
    for row in result:
        teams.append({
            "name": row[0], "group": row[1],
            "fifa_ranking": row[2], "confederation": row[3],
        })
    return {"teams": teams}


def _players_handler(params):
    conn = get_connection()
    team = params.get("team", [None])[0]
    q = params.get("q", [None])[0]
    if team:
        result = conn.execute(
            'MATCH (p:Player)-[:REPRESENTS]->(t:Team {name: $team}) '
            'RETURN p.name ORDER BY p.name',
            parameters={"team": team},
        )
    else:
        result = conn.execute(
            "MATCH (p:Player) WHERE p.is_wc_player = true RETURN p.name ORDER BY p.name"
        )
    players = [row[0] for row in result]
    if q:
        q_lower = q.lower()
        players = [p for p in players if q_lower in p.lower()]
    return {"players": players}


def _clubs_handler(params):
    conn = get_connection()
    q = params.get("q", [None])[0]
    result = conn.execute(
        "MATCH (p:Player)-[:PLAYS_FOR]->(c:Club), (p)-[:REPRESENTS]->(t:Team) "
        "WITH c.name AS name, count(DISTINCT t) AS num_teams "
        "WHERE num_teams >= 2 "
        "RETURN name, num_teams ORDER BY num_teams DESC, name"
    )
    clubs = [{"name": row[0], "num_teams": row[1]} for row in result]
    if q:
        q_lower = q.lower()
        clubs = [c for c in clubs if q_lower in c["name"].lower()]
    return {"clubs": clubs}


def _connect_handler(params):
    a = params.get("a", [None])[0]
    b = params.get("b", [None])[0]
    if not a or not b:
        raise ValueError("Parameters 'a' and 'b' are required")
    return graph.find_connection(a, b)


def _xray_handler(params):
    a = params.get("a", [None])[0]
    b = params.get("b", [None])[0]
    if not a or not b:
        raise ValueError("Parameters 'a' and 'b' are required")
    return graph.match_xray(a, b)


def _dna_handler(params):
    team = params.get("team", [None])[0]
    if not team:
        raise ValueError("Parameter 'team' is required")
    return graph.team_dna(team)


def _predict_handler(params):
    a = params.get("a", [None])[0]
    b = params.get("b", [None])[0]
    if not a or not b:
        raise ValueError("Parameters 'a' and 'b' are required")
    return graph.predict_match(a, b)


def _simulate_handler(params):
    temp = params.get("temperature", [0.3])[0]
    try:
        temp = float(temp)
    except (TypeError, ValueError):
        temp = 0.3
    return graph.simulate_tournament(temperature=temp)


def _darkhorse_handler(params):
    return graph.find_dark_horses()


def _empire_handler(params):
    return graph.club_empires()


def _betrayal_handler(params):
    a = params.get("a", [None])[0]
    b = params.get("b", [None])[0]
    if not a or not b:
        raise ValueError("Parameters 'a' and 'b' are required")
    return graph.betrayal(a, b)


def _injury_handler(params):
    player = params.get("player", [None])[0]
    if not player:
        raise ValueError("Parameter 'player' is required")
    return graph.injury_impact(player)


def _civilwar_handler(params):
    return graph.civilwar()


def _alumni_handler(params):
    club = params.get("club", [None])[0]
    if not club:
        raise ValueError("Parameter 'club' is required")
    return graph.alumni(club)


def _schedule_handler(params):
    date = params.get("date", [None])[0]
    stage = params.get("stage", [None])[0]
    return sched.get_schedule(date=date, stage=stage)


def _enrich_match(m, persist=False):
    """Compute preview for a match. Paul = graph predicted winner."""
    if not m.get("team_a") or not m.get("team_b"):
        return
    if m.get("preview") and m.get("paul_pick"):
        return
    try:
        pred = graph.predict_match(m["team_a"], m["team_b"])
        xray = graph.match_xray(m["team_a"], m["team_b"])
        bet = graph.betrayal(m["team_a"], m["team_b"])

        m["preview"] = {
            "winner": pred.get("winner"),
            "confidence": pred.get("confidence"),
            "familiarity_index": xray.get("familiarity_index"),
            "shared_clubs": xray.get("num_shared_clubs"),
            "betrayal_index": bet.get("betrayal_index"),
            "reasons": pred.get("reasons", [])[:2],
            "power_a_fifa": pred.get("power_a", {}).get("fifa_ranking"),
            "power_b_fifa": pred.get("power_b", {}).get("fifa_ranking"),
            "power_a_graph": pred.get("power_a", {}).get("graph_power"),
            "power_b_graph": pred.get("power_b", {}).get("graph_power"),
            "coherence_a": round(pred.get("cohesion_a", 0), 1),
            "coherence_b": round(pred.get("cohesion_b", 0), 1),
        }
        m["paul_pick"] = pred.get("winner")
        if persist:
            sched.save_match_fields(m["id"], {"preview": m["preview"], "paul_pick": m["paul_pick"]})
    except Exception:
        pass


def _paul_record():
    """Compute Paul's running record from finished matches."""
    data = sched.load_schedule()
    correct = 0
    total = 0
    for m in data["matches"]:
        if m["status"] == "finished" and m.get("paul_pick") and m.get("score_a") is not None:
            total += 1
            sa, sb = m["score_a"], m["score_b"]
            actual = m["team_a"] if sa > sb else (m["team_b"] if sb > sa else "draw")
            if m["paul_pick"] == actual:
                correct += 1
    return {"correct": correct, "total": total}


def _today_handler(params):
    date = params.get("date", [None])[0]
    today_data = sched.get_today_matches(date_str=date)

    for m in today_data["matches"]:
        _enrich_match(m, persist=True)

    for m in today_data.get("tomorrow", []):
        _enrich_match(m, persist=True)

    # Merge analysis_report from JSON cache (not stored in NeuG)
    _merge_analysis_cache(today_data["matches"])
    _merge_analysis_cache(today_data.get("yesterday", []))
    _merge_analysis_cache(today_data.get("tomorrow", []))

    today_data["paul_record"] = _paul_record()
    return today_data


def _merge_analysis_cache(matches):
    """Merge analysis_report from schedule.json into match dicts."""
    try:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "schedule.json")
        if not os.path.exists(path):
            return
        with open(path, encoding="utf-8") as f:
            json_data = json.load(f)
        json_matches = {m["id"]: m for m in json_data.get("matches", [])}
        for m in matches:
            jm = json_matches.get(m["id"])
            if jm and jm.get("analysis_report"):
                m["analysis_report"] = jm["analysis_report"]
    except Exception:
        pass


def _standings_handler(params):
    return sched.get_standings()


def _analysis_handler(params):
    """Generate LLM-powered match analysis with caching."""
    a = params.get("a", [None])[0]
    b = params.get("b", [None])[0]
    if not a or not b:
        raise ValueError("Parameters 'a' and 'b' are required")

    # Check cache first (from JSON, since analysis_report is stored in JSON)
    import json as _json
    _schedule_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "schedule.json")
    _cached_report = None
    _cached_match_id = None
    if os.path.exists(_schedule_path):
        with open(_schedule_path, encoding="utf-8") as _f:
            _json_data = _json.load(_f)
        for _m in _json_data.get("matches", []):
            if (_m.get("team_a") == a and _m.get("team_b") == b) or \
               (_m.get("team_a") == b and _m.get("team_b") == a):
                if _m.get("analysis_report"):
                    _cached_report = _m["analysis_report"]
                    _cached_match_id = _m["id"]
                    break
    if _cached_report:
        return {"cached": True, "report": _cached_report, "match_id": _cached_match_id}

    # Load schedule data for writing later
    data = sched.load_schedule()

    # Collect graph data
    try:
        pred = graph.predict_match(a, b)
        xray = graph.match_xray(a, b)
        bet = graph.betrayal(a, b)
        dna_a = graph.team_dna(a)
        dna_b = graph.team_dna(b)
    except Exception as e:
        raise ValueError(f"Failed to collect graph data: {e}")

    # Build prompt for LLM
    bridge_player = xray.get('bridge_player') or {}
    top_betrayal = bet.get('top_betrayal') or {}
    graph_context = f"""Match: {a} vs {b}

Prediction: {pred.get('winner')} wins ({pred.get('confidence')}% confidence)
Graph Power: {a}={pred.get('power_a', {}).get('graph_power')}, {b}={pred.get('power_b', {}).get('graph_power')}
FIFA Ranking: {a}={pred.get('power_a', {}).get('fifa_ranking')}, {b}={pred.get('power_b', {}).get('fifa_ranking')}
Cohesion: {a}={pred.get('cohesion_a')}%, {b}={pred.get('cohesion_b')}%

X-Ray:
- Shared clubs: {xray.get('num_shared_clubs')}
- Teammate pairs: {xray.get('teammate_pairs')}
- Familiarity index: {xray.get('familiarity_index')}
- Bridge player: {bridge_player.get('name', 'N/A')}

Betrayal:
- Total betrayals: {bet.get('total_betrayals')}
- Top betrayal: {top_betrayal.get('player_a', 'N/A')} vs {top_betrayal.get('player_b', 'N/A')} at {top_betrayal.get('club', 'N/A')}

Squad DNA {a}:
- Cohesion: {dna_a.get('cohesion_pct')}%
- Top factions: {', '.join(f"{f['club']}({f['count']})" for f in dna_a.get('factions', [])[:3])}
- Lone wolves: {dna_a.get('num_lone_wolves')}

Squad DNA {b}:
- Cohesion: {dna_b.get('cohesion_pct')}%
- Top factions: {', '.join(f"{f['club']}({f['count']})" for f in dna_b.get('factions', [])[:3])}
- Lone wolves: {dna_b.get('num_lone_wolves')}
"""

    # Call LLM
    from .chat import _call_llm, _get_config
    api_key, base_url, model = _get_config()
    if not api_key:
        return {"cached": False, "report": "API key not configured", "graph_data": graph_context}

    messages = [
        {"role": "system", "content": """你是世界杯2026的足球分析师，为普通球迷撰写比赛前瞻。

**写作要求：**
1. 用通俗易懂的语言，像和朋友聊天一样
2. 800-1200字
3. 不要使用任何技术术语，如果要提到数据，用日常语言解释

**术语转换：**
- 不要说"图权力值/Graph Power"，改说"球员在欧洲顶级联赛的经验"
- 不要说"凝聚力指数"，改说"有多少球员平时就在同一支球队踢球，彼此熟悉"
- 不要说"背叛指数"，改说"有多少对球员平时是俱乐部队友，现在要在世界杯上对抗"
- 不要说"派系/Factions"，改说"来自同一俱乐部的小团体"
- 不要说"孤狼"，改说"在异国他乡独自征战的球员"
- 不要说"桥梁球员"，改说"连接两队的关键人物"

**结构：**
1. 开场：这场比赛有什么看点？
2. 两队对比：用通俗语言解释两队的不同特点
3. 有趣的故事：队友变对手的故事
4. 预测：给出你的判断和理由

**示例：**
❌ 错误："墨西哥的图权力值高达63，凝聚力指数仅26.9%"
✅ 正确："墨西哥的球员大多在欧洲顶级联赛效力，经验丰富，但他们平时各自为战，默契度不高"

❌ 错误："南非的凝聚力指数61.5%，派系规模庞大"
✅ 正确："南非有一半球员平时就在同一支球队踢球，彼此非常熟悉，配合默契"
"""},
        {"role": "user", "content": f"请基于以下数据，用通俗易懂的语言撰写 {a} vs {b} 的前瞻报告：\n\n{graph_context}"}
    ]

    try:
        response = _call_llm(messages, api_key, model, base_url)
        report = response["choices"][0]["message"].get("content", "Failed to generate report")
    except Exception as e:
        return {"cached": False, "report": f"LLM error: {e}", "graph_data": graph_context}

    # Cache the result — merge with existing JSON reports so others aren't lost
    _schedule_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "schedule.json")
    _existing_reports = {}
    if os.path.exists(_schedule_path):
        with open(_schedule_path, encoding="utf-8") as _f:
            _json_data = json.load(_f)
        for _jm in _json_data.get("matches", []):
            if _jm.get("analysis_report"):
                _existing_reports[_jm["id"]] = _jm["analysis_report"]

    for m in data["matches"]:
        # Restore existing reports
        if m["id"] in _existing_reports:
            m["analysis_report"] = _existing_reports[m["id"]]
        # Set the new report
        if (m.get("team_a") == a and m.get("team_b") == b) or \
           (m.get("team_a") == b and m.get("team_b") == a):
            m["analysis_report"] = report
            _cached_match_id = m["id"]

    sched.save_schedule(data)
    return {"cached": False, "report": report, "match_id": _cached_match_id}


def _config_handler(params):
    """Get or save AI model configuration."""
    config_file = os.path.join(_PROJECT_ROOT, ".env")
    
    # Read current config
    config = {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
        "configured": False
    }
    
    if os.path.exists(config_file):
        with open(config_file) as f:
            for line in f:
                line = line.strip()
                if line.startswith("DASHSCOPE_API_KEY="):
                    key = line.split("=", 1)[1].strip().strip('"').strip("'")
                    config["configured"] = bool(key)
                elif line.startswith("DASHSCOPE_BASE_URL="):
                    config["base_url"] = line.split("=", 1)[1].strip().strip('"').strip("'")
                elif line.startswith("DASHSCOPE_MODEL="):
                    config["model"] = line.split("=", 1)[1].strip().strip('"').strip("'")
    
    return config


def _config_post_handler(body):
    """Save AI model configuration."""
    config_file = os.path.join(_PROJECT_ROOT, ".env")
    
    # Read existing config
    existing = {}
    if os.path.exists(config_file):
        with open(config_file) as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    key, val = line.split("=", 1)
                    existing[key.strip()] = val.strip()
    
    # Update with new values
    if body.get("api_key"):
        existing["DASHSCOPE_API_KEY"] = body["api_key"]
    if body.get("base_url"):
        existing["DASHSCOPE_BASE_URL"] = body["base_url"]
    if body.get("model"):
        existing["DASHSCOPE_MODEL"] = body["model"]
    
    # Write back
    with open(config_file, "w") as f:
        for key, val in existing.items():
            f.write(f"{key}={val}\n")
    
    return {"success": True}


def _auth_login_handler(body):
    """Handle admin login."""
    username = body.get("username", "")
    password = body.get("password", "")
    
    if not username or not password:
        return {"success": False, "error": "用户名和密码不能为空"}
    
    if not verify_admin(username, password):
        return {"success": False, "error": "用户名或密码错误"}
    
    token = create_session(username)
    return {"success": True, "token": token, "username": username}


def _auth_logout_handler(body, token):
    """Handle admin logout."""
    if token:
        delete_session(token)
    return {"success": True}


def _auth_status_handler(token):
    """Check authentication status."""
    username = validate_session(token) if token else None
    return {
        "authenticated": username is not None,
        "username": username
    }


# APIs that require admin authentication
ADMIN_REQUIRED_PATHS = {
    "/api/analysis",
    "/api/chat",
    "/api/admin/result",
    "/api/admin/refresh",
}


def _is_admin_required(path):
    """Check if path requires admin authentication."""
    return path in ADMIN_REQUIRED_PATHS or path == "/api/config"


API_ROUTES = {
    "/api/stats": lambda p: graph.graph_stats(),
    "/api/teams": _teams_handler,
    "/api/players": _players_handler,
    "/api/clubs": _clubs_handler,
    "/api/connect": _connect_handler,
    "/api/xray": _xray_handler,
    "/api/dna": _dna_handler,
    "/api/predict": _predict_handler,
    "/api/simulate": _simulate_handler,
    "/api/darkhorse": _darkhorse_handler,
    "/api/empire": _empire_handler,
    "/api/betrayal": _betrayal_handler,
    "/api/injury": _injury_handler,
    "/api/civilwar": _civilwar_handler,
    "/api/alumni": _alumni_handler,
    "/api/schedule": _schedule_handler,
    "/api/today": _today_handler,
    "/api/standings": _standings_handler,
    "/api/analysis": _analysis_handler,
    "/api/config": _config_handler,
}


class DashboardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=_SITE_DIR, **kwargs)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        # Check authentication for admin-required paths
        if _is_admin_required(path):
            token = self._get_token_from_header()
            username = validate_session(token) if token else None
            if not username:
                self._json_response(401, {"error": "未登录", "code": "unauthorized"})
                return

        if path == "/api/auth/status":
            token = self._get_token_from_header()
            self._json_response(200, _auth_status_handler(token))
        elif path == "/api/chat/config":
            self._json_response(200, get_chat_config())
        elif path.startswith("/api/"):
            self._handle_api(path, params)
        else:
            file_path = os.path.join(_SITE_DIR, path.lstrip("/"))
            if os.path.isfile(file_path):
                super().do_GET()
            else:
                self.path = "/index.html"
                super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        # Auth endpoints don't require authentication
        if path == "/api/auth/login":
            self._handle_auth_login()
        elif path == "/api/auth/logout":
            self._handle_auth_logout()
        else:
            # Check authentication for admin-required paths
            if _is_admin_required(path):
                token = self._get_token_from_header()
                username = validate_session(token) if token else None
                if not username:
                    self._json_response(401, {"error": "未登录", "code": "unauthorized"})
                    return

            if path == "/api/chat":
                self._handle_chat()
            elif path == "/api/admin/result":
                self._handle_admin_result()
            elif path == "/api/config":
                self._handle_config_post()
            elif path == "/api/admin/refresh":
                self._handle_admin_refresh()
            else:
                self._json_response(404, {"detail": f"Not found: {path}"})

    def _get_token_from_header(self):
        """Extract Bearer token from Authorization header."""
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return auth[7:]
        return None

    def _handle_auth_login(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)
        try:
            data = json.loads(body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._json_response(400, {"detail": "Invalid JSON body"})
            return
        result = _auth_login_handler(data)
        self._json_response(200, result)

    def _handle_auth_logout(self):
        token = self._get_token_from_header()
        result = _auth_logout_handler({}, token)
        self._json_response(200, result)

    def _handle_chat(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)
        try:
            data = json.loads(body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._json_response(400, {"detail": "Invalid JSON body"})
            return

        messages = data.get("messages", [])
        api_key = data.get("api_key")

        if not messages:
            self._json_response(400, {"detail": "messages is required"})
            return

        try:
            result = chat(messages, api_key_override=api_key)
            self._json_response(200, result)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._json_response(500, {"detail": "Internal server error"})

    def _handle_admin_result(self):
        # Authentication already checked in do_POST
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)
        try:
            data = json.loads(body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._json_response(400, {"detail": "Invalid JSON body"})
            return
        match_id = data.get("match_id")
        score_a = data.get("score_a")
        score_b = data.get("score_b")
        if not match_id or score_a is None or score_b is None:
            self._json_response(400, {"detail": "match_id, score_a, score_b required"})
            return
        try:
            result = sched.update_result(match_id, score_a, score_b)
            self._json_response(200, result)
        except ValueError as e:
            self._json_response(400, {"detail": _sanitize_error_message(str(e))})
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._json_response(500, {"detail": "Internal server error"})

    def _handle_config_post(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)
        try:
            data = json.loads(body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._json_response(400, {"detail": "Invalid JSON body"})
            return

        try:
            result = _config_post_handler(data)
            self._json_response(200, result)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._json_response(500, {"detail": "Internal server error"})

    def _handle_admin_refresh(self):
        """Trigger ESPN score refresh via refresh_results.py logic."""
        import subprocess
        result = subprocess.run(
            ["python3", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "refresh_results.py"), "--all"],
            capture_output=True, text=True, timeout=30
        )
        self._json_response(200, {"output": result.stdout, "errors": result.stderr})

    def _handle_api(self, path, params):
        handler = API_ROUTES.get(path)
        if not handler:
            self._json_response(404, {"detail": f"Not found: {path}"})
            return

        try:
            result = handler(params)
            self._json_response(200, result)
        except ValueError as e:
            self._json_response(400, {"detail": _sanitize_error_message(str(e))})
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._json_response(500, {"detail": "Internal server error"})

    def _json_response(self, code, data):
        body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        if "/api/" in (args[0] if args else ""):
            sys.stderr.write(f"  API: {args[0]}\n")


def main():
    port = int(os.environ.get("PORT", 8000))
    server = ThreadingHTTPServer(("0.0.0.0", port), DashboardHandler)
    print(f"\n  World Cup 2026 Graph Dashboard")
    print(f"  http://localhost:{port}")
    print(f"  API: http://localhost:{port}/api/stats")
    print(f"\n  Press Ctrl+C to stop.\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Shutting down...")
        server.shutdown()
        from .db import close
        close()


if __name__ == "__main__":
    main()
