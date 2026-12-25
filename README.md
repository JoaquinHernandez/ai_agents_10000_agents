# ai_agents_10000_agents
# AI Agent 10K Swarm

A high-performance, security-hardened, vendor-agnostic orchestration framework designed to safely execute **10,000 autonomous AI agents** using an asynchronous worker-pool queue with an SQLite persistent state layer.


<img width="1344" height="756" alt="image" src="https://github.com/user-attachments/assets/331dd3e1-0ef3-4cbc-8f91-f67e7722fe67" />


## Architecture at 10,000 Scale
- **SQLite Persistent Registry**: 10,000 agents, prompts, steps, memory, and results are kept on disk (`swarm_state.db`) rather than in RAM.
- **Leaky-Bucket Rate Limiting**: Exponential backoff with jitter prevents LLM rate-limit bans (HTTP 429).
- **Partitioned Generation**: Automatically spawns 10,000 specialized agent profiles across 10 operational divisions, 50 departments, and 200 functional domains.
- **Strict Human-in-the-Loop (HITL)**: All mutation tasks (e.g., sending emails) require explicit audit-log review before execution.
- **Vendor Agnostic**: Switch between OpenAI, Anthropic, Gemini, or local Ollama with one `.env` flag.

## Security Warning
- **Always use App Passwords or OAuth2 tokens** for email—never your primary password.
- Keep `DRY_RUN=true` and `REQUIRE_HUMAN_APPROVAL=true` during testing.
- Never commit `.env`, `swarm_state.db`, or logs to Git.

## Quick Start
```bash
git clone <your-repo-url>
cd ai-agent-10k-swarm
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env with your LLM keys and configurations

# 1. Generate 10,000 agent profiles and seed the DB
python generate_10000_agents.py

# 2. Run the swarm with 50 concurrent workers (smoke-test with --limit 100 first)
python run_swarm.py --workers 50 --limit 10000
