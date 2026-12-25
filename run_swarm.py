import argparse
import asyncio
import json
import logging
import os
from pathlib import Path
from dotenv import load_dotenv

from src.database import SwarmDB
from src.llm_client import UnifiedLLMClient
from src.agent_runtime import RuntimeAgent

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("SwarmEngine")


async def worker(queue: asyncio.Queue, llm: UnifiedLLMClient, db: SwarmDB, results: list):
    while True:
        agent_spec = await queue.get()
        try:
            agent = RuntimeAgent(agent_spec, llm, db)
            res = await agent.execute()
            results.append(res)
        except Exception as exc:
            logger.error("Worker failed on agent %s: %s", agent_spec["agent_id"], exc)
        finally:
            queue.task_done()


async def main():
    parser = argparse.ArgumentParser(description="Run the 10,000 AI Agent Swarm")
    parser.add_argument("--workers", type=int, default=50, help="Concurrent workers (default: 50)")
    parser.add_argument("--limit", type=int, default=10000, help="Total agents to process (1-10000)")
    args = parser.parse_args()

    db = SwarmDB()
    await db.initialize()

    pending_agents = await db.get_pending_agents(limit=args.limit)
    if not pending_agents:
        logger.error("No pending agents found. Run: python generate_10000_agents.py first!")
        return

    logger.info(
        "Starting 10K Swarm | Total Pending: %d | Worker Pool: %d | Vendor: %s",
        len(pending_agents), args.workers, os.getenv("LLM_VENDOR", "openai")
    )

    llm = UnifiedLLMClient()
    queue = asyncio.Queue()
    for agent_spec in pending_agents:
        await queue.put(agent_spec)

    results = []
    workers_tasks = [
        asyncio.create_task(worker(queue, llm, db, results))
        for _ in range(min(args.workers, len(pending_agents)))
    ]

    # Report progress periodically
    total = len(pending_agents)
    while not queue.empty():
        await asyncio.sleep(5)
        completed = total - queue.qsize()
        logger.info("Progress: %d/%d processed (%.1f%%)", completed, total, (completed / total) * 100)

    await queue.join()

    for w_task in workers_tasks:
        w_task.cancel()

    audit_path = Path(os.getenv("AUDIT_LOG_PATH", "audit_log.jsonl"))
    with audit_path.open("w", encoding="utf-8") as f:
        for res in results:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")

    completed = sum(1 for r in results if r.get("status") == "completed")
    pending = sum(1 for r in results if r.get("status") == "pending_approval")
    blocked = sum(1 for r in results if "blocked" in str(r.get("status")))

    logger.info(
        "Swarm complete! %d executed | %d pending human approval | %d blocked. Audit logged to %s",
        completed, pending, blocked, audit_path
    )


if __name__ == "__main__":
    asyncio.run(main())
