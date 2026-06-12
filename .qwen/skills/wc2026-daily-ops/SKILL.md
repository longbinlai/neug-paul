---
name: wc2026-daily-ops
description: Daily operational workflow for the World Cup 2026 graph demo site — reconcile real match data, compute graph predictions, generate storyline content, and manage frontend features
source: auto-skill
extracted_at: '2026-06-12T14:38:59.079Z'
updated_at: '2026-06-12T22:45:00.000Z'
---

# World Cup 2026 Daily Operations Workflow

## Overview

This skill covers the end-to-end process of running the WC2026 graph demo site day-by-day: updating real match data, computing graph predictions via the API, generating operational storyline content, and managing frontend features.

## Prerequisites

- Graph database loaded: `python3 scripts/load_data.py`
- API server running: `python3 -m wc2026.api` (port 8000)
- `data/schedule.json` with correct real-world schedule
- DashScope API Key in `.env` for LLM-powered analysis reports

## Step-by-Step Workflow

### 1. Verify/Update Real Schedule Data

The `demo_storyline.json` and original `schedule.json` contain **fictional** match data. Always reconcile with real results first.

**Key sources for real data:**
- Wikipedia: `https://en.wikipedia.org/wiki/2026_FIFA_World_Cup` (group assignments + match schedule)
- ESPN: `https://www.espn.com/soccer/schedule/_/date/YYYYMMDD/league/fifa.world`
- BBC: `https://www.bbc.com/sport/football/world-cup/scores-fixtures`

**Schedule format** (72 group stage matches, 12 groups × 6 matches):
- Round 1: June 11-17 (24 matches, 2-4 per day)
- Round 2: June 18-23 (24 matches)
- Round 3: June 24-27 (24 matches)

Use `scripts/generate_real_schedule.py` to generate correct schedule data with real results.

### 2. Load Graph DB + Start API

```bash
python3 scripts/load_data.py        # Creates neug_db with 1245 players, 48 teams
python3 -m wc2026.api               # Starts on port 8000
```

**Important**: If port 8000 is already in use, kill existing process: `lsof -ti:8000 | xargs kill -9`

### 3. Compute Graph Predictions

For each match, call three APIs to get full prediction data:

```bash
# Match prediction (winner, confidence, reasons)
curl "http://localhost:8000/api/predict?a=TeamA&b=TeamB"

# X-Ray (shared clubs, familiarity, bridge players)
curl "http://localhost:8000/api/xray?a=TeamA&b=TeamB"

# Betrayal analysis (teammate pairs, intensity)
curl "http://localhost:8000/api/betrayal?a=TeamA&b=TeamB"

# Squad DNA (club factions, cohesion)
curl "http://localhost:8000/api/dna?team=TeamName"
```

**Persist predictions** into schedule.json by calling `/api/today?date=YYYY-MM-DD` which auto-enriches upcoming matches with `preview` and `paul_pick` fields.

**Enriched preview fields** (added to each match):
- `winner`, `confidence` — prediction result
- `shared_clubs`, `familiarity_index`, `betrayal_index` — graph metrics
- `reasons` — top 2 prediction factors
- `power_a_fifa`, `power_b_fifa` — FIFA rankings
- `power_a_graph`, `power_b_graph` — graph power scores
- `coherence_a`, `coherence_b` — squad cohesion percentages

### 4. Record Match Results

After matches finish, update via API:

```bash
curl -X POST http://localhost:8000/api/admin/result \
  -H "Authorization: Bearer admin" \
  -H "Content-Type: application/json" \
  -d '{"match_id": "M-1", "score_a": 2, "score_b": 0}'
```

Or directly edit `data/schedule.json`: set `status: "finished"`, `score_a`, `score_b`.

### 5. Generate LLM-Powered Analysis Reports

New endpoint for AI-generated match analysis:

```bash
curl "http://localhost:8000/api/analysis?a=TeamA&b=TeamB"
```

**Workflow**:
1. Collects graph data (predict + xray + betrayal + DNA for both teams)
2. Calls LLM (Qwen via DashScope) with structured prompt
3. Generates 800-1200 word Chinese analysis report
4. **Caches result** in `schedule.json` under `analysis_report` field
5. Subsequent calls return cached result with `cached: true`

**Requirements**: DashScope API Key must be configured in `.env`:
```
DASHSCOPE_API_KEY=sk-your-key
DASHSCOPE_MODEL=qwen-plus
```

**Frontend integration**: Each match card has a "生成 AI 深度分析" button that triggers generation. Cached reports show "已缓存" badge.

### 6. Generate Operational Content

Create `data/ops_day{N}_story.md` with:

1. **Match results table** with graph predictions vs actual outcomes
2. **NeuG-保罗介绍** — explain that NeuG-保罗 is the AI prediction system based on NeuG graph database
3. **Narrative stories** per match — use graph data (confidence, shared clubs, betrayal pairs, cohesion) to tell data-driven stories
4. **Prediction reasoning** — for each match, show why NeuG predicted the winner (network advantage, cohesion gap, key intel, graph power)
5. **NeuG-保罗 vs 传统预测** — tracking table showing running record
6. **Social media copy** — 3-5 posts: result flash, NeuG-保罗 intro, data story, interactive hook, betrayal angle
7. **Next-day preview** — highlight upcoming predictions and storylines
8. **Feature hooks** — guide users to specific Match Lab / Team Scanner views

### Key Data Points to Surface

- **Graph confidence**: Low confidence (<55%) = "honest uncertainty" narrative
- **Shared clubs / familiarity index**: High familiarity that helped the underdog = "weaponized knowledge" story
- **Betrayal pairs**: Current teammates on opposing sides = strongest narrative hook
- **Cohesion vs network reach**: When low-cohesion team beats high-cohesion team = "spread beats concentration" angle
- **NeuG-保罗's record**: Running correct/total tracker creates ongoing tension

## Frontend Features & Bug Fixes

### Refresh Button
- Location: Top header, next to date navigation
- Function: Calls `loadContent()` to refresh all match data from API
- Use case: During live matches or after results are updated
- Implementation: `refreshResults()` function in `home.js`

### Date Navigation
- **Bug fix**: Timezone issue in `shiftDate()` and `formatDate()` — was using `new Date('2026-06-11T00:00:00')` which shifts to previous day in negative UTC offsets
- **Fix**: Use manual parsing: `new Date(year, month-1, day)` to avoid timezone issues

### Cache Versioning
- When updating JS files, increment version in `index.html`: `<script src="js/main.js?v=N">`
- Users' browsers cache aggressively; version bump forces reload

### NeuG Branding
- "保罗" renamed to "NeuG-保罗" throughout the site
- Each match card links to `https://github.com/alibaba/neug` with "Powered by NeuG"
- Footer also links to NeuG repo

### Prediction Reasoning Display
- Each match card has expandable "NeuG 预测依据" section
- Shows: Network Advantage, Cohesion Gap, Key Intel, Familiarity factors
- Uses `<details>` element for progressive disclosure

## Admin Authentication System

### Overview

The site implements role-based access control to protect LLM-powered features from public abuse. Admin credentials are stored with SHA256+salt hash in `data/.admin.json` (gitignored).

### Default Credentials

**First-time initialization** auto-generates a strong random password (22 characters). The password is printed to console ONCE and stored hashed in `data/.admin.json`.

```
============================================================
  FIRST TIME INITIALIZATION - Admin Credentials Generated
============================================================
  Username: admin
  Password: <auto-generated-22-char-password>
============================================================
  Please save this password securely. It will NOT be shown again.
============================================================
```

**To reset password:**
```bash
python3 scripts/reset_admin_password.py [optional-new-password]
# Without argument, generates a new random password
```

### Protected Endpoints (Require Bearer Token)

| Endpoint | Purpose |
|----------|---------|
| `POST /api/auth/login` | Login (returns token) |
| `POST /api/auth/logout` | Logout (invalidates token) |
| `GET /api/auth/status` | Check auth status |
| `GET/POST /api/analysis` | Generate AI reports |
| `POST /api/chat` | AI chat |
| `POST /api/config` | Modify API settings |
| `POST /api/admin/result` | Update match scores |

### Public vs Admin Access

**Public users can:**
- View all match data, predictions, standings
- View cached AI analysis reports (once generated by admin)
- Use Match Lab, Team Scanner, Tournament pages

**Admin only can:**
- Generate new AI analysis reports
- Use AI Chat
- Configure API Key / Model settings
- Update match results

### Frontend Auth Flow

1. Token stored in `localStorage` as `admin_token`
2. All API requests include `Authorization: Bearer {token}` header
3. 401 responses auto-redirect to `#login` page
4. Sidebar dynamically shows/hides admin nav items based on login status
5. "生成 AI 分析" button only visible to admin; cached reports visible to all

### Session Management

- Sessions stored in-memory (Python dict)
- 24-hour expiry, auto-cleaned on access
- Server restart invalidates all sessions

## Important Notes

- Match IDs use format `M-{number}` (1-72 for group stage)
- The `paul_pick` field = whatever `predict_match()` returns as winner (can be "draw" if confidence diff ≤ 5%)
- **Draw prediction**: When the two teams' scores are within 5%, the prediction is "draw". Draw predictions are counted in NeuG-保罗's record (correct or incorrect).
- The `_enrich_match()` function in api.py auto-computes preview + paul_pick for ALL matches (not just upcoming)
- Always verify team names match exactly what's in the graph DB (e.g., "Czech Republic" not "Czechia", "Ivory Coast" not "Côte d'Ivoire")
- LLM analysis reports are cached in `schedule.json` — first generation takes 10-20 seconds, subsequent calls are instant
- When updating JS files, always increment version in `index.html` (`?v=N`) to bust browser cache
- Clear cached preview data when adding new fields: `python3 -c "import json; d=json.load(open('data/schedule.json')); [m.pop('preview',None) or m.pop('paul_pick',None) for m in d['matches']]; json.dump(d,open('data/schedule.json','w'),indent=2)"`

## Settings Page (Admin Only)

The Settings page (`#settings`) allows admin to configure:
- **API Key**: DashScope API key for LLM calls
- **Base URL**: Default `https://dashscope.aliyuncs.com/compatible-mode/v1`
- **Model**: Default `qwen-plus`

Settings are saved to `.env` file. The "Test Connection" button verifies the config works.

## LLM Analysis Report Guidelines

The AI analysis prompt instructs the model to:
1. Use **plain language** instead of technical graph terms
2. Avoid terms like "图权力值", "凝聚力指数", "背叛指数"
3. Instead use: "欧洲联赛经验", "彼此熟悉程度", "队友变对手"
4. Generate 800-1200 words in Chinese
5. Structure: Opening → Team comparison → Teammate stories → Prediction

**Timeout**: LLM calls have 180-second timeout (increased from 60s for complex tool-calling scenarios).

## Homepage Prediction Stats Card

The homepage displays a "NeuG-保罗 预测战绩" card showing:
- **预测正确** (correct predictions)
- **已完赛** (finished matches)
- **准确率** (accuracy percentage)

This card only appears when there are finished matches with predictions.
