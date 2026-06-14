# World Cup 2026 in Graph — No Strangers

1,245 players. 48 teams. 451 clubs. Any two players are at most a few hops apart.
The World Cup isn't 48 strangers — it's one giant family, and the graph proves it.

Powered by [NeuG](https://github.com/alibaba/neug).

## 🌟 Features

### Web Dashboard
- **Real-time Match Predictions**: NeuG-保罗 AI prediction system with win/draw/loss predictions
- **Match X-Ray**: Visualize shared clubs, teammate pairs, and familiarity between teams
- **Squad DNA**: Club faction analysis showing team cohesion
- **Tournament Tracker**: Live standings, schedule, and match results
- **AI Analysis**: Generate detailed match previews using graph data + LLM
- **Admin Authentication**: Secure admin access for AI features

### CLI Tools
- **connect**: Find shortest path between any two players
- **xray**: Pre-match intelligence on team relationships
- **dna**: Squad cohesion and club faction analysis
- **darkhorse**: Find underrated teams with strong network connectivity
- **empire**: Club influence ranking
- **stats**: Graph overview and statistics

### MCP Server
Integrate with LLM applications via Model Context Protocol.

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- pip

### Installation

```bash
# Install NeuG graph database
pip install neug

# Clone the repository
git clone https://github.com/alibaba/neug-worldcup-2026
cd neug-worldcup-2026

# Load the graph data (< 1 second)
python3 scripts/load_data.py

# Load match schedule
python3 scripts/load_matches.py
```

### Web Dashboard

```bash
# Start the web server
python3 -m wc2026.api

# Open in browser
# http://localhost:8000
```

**First-time setup:**
- Admin credentials are auto-generated on first start
- Check console output for the password (shown only once!)
- Or reset with: `python3 scripts/reset_admin_password.py`

### CLI Usage

```bash
# Six Degrees of Football
python -m wc2026 connect "Messi" "Ronaldo"

# Match X-Ray
python -m wc2026 xray "France" "Senegal"

# Squad DNA
python -m wc2026 dna "Spain"

# Dark Horse Detector
python -m wc2026 darkhorse

# Club Empires
python -m wc2026 empire

# Graph Stats
python -m wc2026 stats
```

All commands support `--json` for machine-readable output:
```bash
python -m wc2026 --json connect "Mbappe" "Haaland"
```

## 🎯 NeuG-保罗 Prediction System

AI-powered match predictions using graph analysis:

- **Network Advantage**: Measures player distribution across global club networks
- **Squad Chemistry**: Analyzes team cohesion through shared clubs
- **Familiarity Index**: Quantifies how well teams know each other
- **Betrayal Factor**: Identifies teammates playing against each other

Predictions include:
- Win/Loss/Draw outcomes
- Confidence levels
- Detailed reasoning
- Historical accuracy tracking

## 🔐 Security Features

- **Admin Authentication**: Session-based auth with hashed passwords
- **Protected Endpoints**: AI features require admin login
- **Parameterized Queries**: Prevents Cypher injection
- **XSS Protection**: Safe error message rendering
- **Path Sanitization**: No internal path leakage in errors

## 📊 Graph Schema

```
(:Player {name, position, jersey_number})
(:Team {name, group_name, fifa_ranking, confederation})
(:Club {name})
(:Group {name})

(:Player)-[:REPRESENTS]->(:Team)
(:Player)-[:PLAYS_FOR]->(:Club)
(:Team)-[:IN_GROUP]->(:Group)
```

## 🛠️ API Endpoints

### Public (No Auth Required)
- `GET /api/today` - Today's matches with predictions
- `GET /api/standings` - Tournament standings
- `GET /api/schedule` - Full schedule
- `GET /api/stats` - Graph statistics

### Admin Only (Auth Required)
- `GET /api/analysis?a={team}&b={team}` - Generate AI analysis
- `POST /api/admin/refresh` - Refresh scores from ESPN
- `POST /api/admin/result` - Update match results
- `POST /api/config` - Update AI configuration

### Authentication
- `POST /api/auth/login` - Login
- `POST /api/auth/logout` - Logout
- `GET /api/auth/status` - Check auth status

## 📖 Documentation

- [Deployment Guide](deployment.md) - Production deployment with HTTPS
- [Test Report](TEST_REPORT.md) - Security and functionality test results

## 🔧 Configuration

### Environment Variables

Create `.env` file:
```bash
# AI Model Configuration (optional)
DASHSCOPE_API_KEY=your-api-key
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
DASHSCOPE_MODEL=qwen-plus

# Timezone (default: UTC+8 China)
SCHEDULE_TZ_OFFSET=8
```

### Admin Management

```bash
# Reset admin password
python3 scripts/reset_admin_password.py

# Refresh scores from ESPN
python3 scripts/refresh_results.py --all
```

## 🌐 MCP Server (LLM Integration)

Use the World Cup graph as a tool in LLM applications:

```bash
# Start the MCP server
python -m wc2026.mcp_server
```

Configure in Claude Code (`.claude/settings.json`):

```json
{
  "mcpServers": {
    "wc2026": {
      "command": "python",
      "args": ["-m", "wc2026.mcp_server"],
      "cwd": "/path/to/neug-worldcup-2026"
    }
  }
}
```

6 tools exposed: `wc2026_connect`, `wc2026_xray`, `wc2026_dna`, `wc2026_darkhorse`, `wc2026_empire`, `wc2026_stats`.

## 💡 Why Graph?

These queries traverse multi-hop relationships that are native to graph databases:

- **Six Degrees**: BFS across a bipartite player-club-team network
- **Match X-Ray**: Pattern matching `(p1)-[:PLAYS_FOR]->(c)<-[:PLAYS_FOR]-(p2)` across team boundaries
- **Dark Horse**: Network centrality derived from club connectivity structure
- **Squad DNA**: Community detection within team subgraphs

Try expressing "find all players on Team A who share a club with any player on Team B" in SQL. Then look at the Cypher:

```cypher
MATCH (p1:Player)-[:REPRESENTS]->(t1:Team {name: "France"}),
      (p2:Player)-[:REPRESENTS]->(t2:Team {name: "Senegal"}),
      (p1)-[:PLAYS_FOR]->(c:Club)<-[:PLAYS_FOR]-(p2)
RETURN p1.name, p2.name, c.name
```

## 📦 Data Sources

- **Team rosters**: Wikipedia, 2026 FIFA World Cup squads
- **Group assignments**: FIFA official draw results
- **Club histories**: Transfermarkt, Wikipedia

All data is included in `data/` — no external downloads needed.

## 📄 License

Data sourced from Wikipedia (CC BY-SA) and Wikidata (CC0). Code is MIT licensed.

## 🤝 Contributing

Contributions welcome! Please read the deployment guide for production setup.

## 📧 Support

- Issues: https://github.com/alibaba/neug-worldcup-2026/issues
- NeuG: https://github.com/alibaba/neug
