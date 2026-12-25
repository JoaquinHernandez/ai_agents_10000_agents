import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional
import aiosqlite


class SwarmDB:
    def __init__(self, db_path: str = "swarm_state.db"):
        self.db_path = db_path

    async def initialize(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS agents (
                    agent_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    division TEXT NOT NULL,
                    department TEXT NOT NULL,
                    role TEXT NOT NULL,
                    goal TEXT NOT NULL,
                    system_prompt TEXT NOT NULL,
                    allowed_tools TEXT NOT NULL,
                    status TEXT DEFAULT 'pending',
                    steps_taken INTEGER DEFAULT 0,
                    final_answer TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(agent_id) REFERENCES agents(agent_id)
                )
            """)
            await db.commit()

    async def clear_all(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("DROP TABLE IF EXISTS memory")
            await db.execute("DROP TABLE IF EXISTS agents")
            await db.commit()
        await self.initialize()

    async def insert_agents_batch(self, agents_data: List[Dict[str, Any]]) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.executemany("""
                INSERT OR REPLACE INTO agents 
                (agent_id, name, division, department, role, goal, system_prompt, allowed_tools, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                (
                    a["agent_id"], a["name"], a["division"], a["department"],
                    a["role"], a["goal"], a["system_prompt"],
                    json.dumps(a["allowed_tools"]), "pending"
                )
                for a in agents_data
            ])
            await db.commit()

    async def get_pending_agents(self, limit: int = 10000) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM agents WHERE status = 'pending' ORDER BY agent_id LIMIT ?",
                (limit,)
            ) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]

    async def update_agent_status(
        self, agent_id: str, status: str, steps: int, final_answer: Optional[str] = None
    ) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE agents SET status = ?, steps_taken = ?, final_answer = ? WHERE agent_id = ?",
                (status, steps, final_answer, agent_id)
            )
            await db.commit()

    async def append_memory(self, agent_id: str, role: str, content: str) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO memory (agent_id, role, content) VALUES (?, ?, ?)",
                (agent_id, role, content)
            )
            await db.commit()

    async def get_memory(self, agent_id: str) -> List[Dict[str, str]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT role, content FROM memory WHERE agent_id = ? ORDER BY id ASC",
                (agent_id,)
            ) as cursor:
                rows = await cursor.fetchall()
                return [{"role": r["role"], "content": r["content"]} for r in rows]
