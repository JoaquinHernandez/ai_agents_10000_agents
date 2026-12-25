import json
import logging
import os
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, ValidationError

from src.database import SwarmDB
from src.llm_client import UnifiedLLMClient
from src.tools import SENSITIVE_TOOLS, TOOL_REGISTRY

logger = logging.getLogger("AgentRuntime")


class AgentDecision(BaseModel):
    thought: str = Field(..., description="Internal thought process")
    status: str = Field(..., pattern="^(continue|done)$")
    action: Optional[str] = Field(default=None)
    arguments: Dict[str, Any] = Field(default_factory=dict)
    final_answer: Optional[str] = Field(default=None)


class RuntimeAgent:
    def __init__(self, spec: Dict[str, Any], llm: UnifiedLLMClient, db: SwarmDB):
        self.spec = spec
        self.agent_id = spec["agent_id"]
        self.allowed_tools = json.loads(spec["allowed_tools"])
        self.max_steps = int(os.getenv("MAX_AGENT_STEPS", "4"))
        self.llm = llm
        self.db = db

    def _system_prompt(self) -> str:
        return (
            f"You are AI Agent {self.agent_id} ({self.spec['name']}).\n"
            f"Division: {self.spec['division']}, Dept: {self.spec['department']}, Role: {self.spec['role']}.\n"
            f"{self.spec['system_prompt']}\n"
            f"Allowed Tools: {self.allowed_tools}\n\n"
            "Format your output ONLY as valid JSON:\n"
            '{"thought": "...", "status": "continue"|"done", "action": "<tool>", "arguments": {...}, "final_answer": "<summary>"}'
        )

    async def execute(self) -> Dict[str, Any]:
        # Seed initial memory if empty
        history = await self.db.get_memory(self.agent_id)
        if not history:
            await self.db.append_memory(self.agent_id, "system", self._system_prompt())
            await self.db.append_memory(self.agent_id, "user", f"Goal: {self.spec['goal']}")
            history = await self.db.get_memory(self.agent_id)

        require_approval = os.getenv("REQUIRE_HUMAN_APPROVAL", "true").lower() == "true"

        for step in range(1, self.max_steps + 1):
            try:
                raw_response = await self.llm.chat(history)
                decision = AgentDecision.model_validate_json(raw_response)
            except (ValidationError, json.JSONDecodeError) as exc:
                logger.warning("[%s] Step %d invalid JSON: %s", self.agent_id, step, exc)
                await self.db.update_agent_status(self.agent_id, "blocked_schema", step)
                return {"agent_id": self.agent_id, "status": "blocked_schema"}
            except Exception as exc:
                logger.error("[%s] Step %d LLM Error: %s", self.agent_id, step, exc)
                await self.db.update_agent_status(self.agent_id, "error", step)
                return {"agent_id": self.agent_id, "status": "error"}

            await self.db.append_memory(self.agent_id, "assistant", raw_response)

            if decision.status == "done":
                await self.db.update_agent_status(
                    self.agent_id, "completed", step, decision.final_answer
                )
                return {
                    "agent_id": self.agent_id,
                    "status": "completed",
                    "steps": step,
                    "answer": decision.final_answer,
                }

            # Security verification
            if not decision.action or decision.action not in self.allowed_tools or decision.action not in TOOL_REGISTRY:
                await self.db.update_agent_status(self.agent_id, "blocked_tool", step)
                return {"agent_id": self.agent_id, "status": "blocked_tool", "attempted": decision.action}

            # Human-in-the-Loop Approval gate
            if require_approval and decision.action in SENSITIVE_TOOLS:
                await self.db.update_agent_status(self.agent_id, "pending_approval", step)
                return {
                    "agent_id": self.agent_id,
                    "status": "pending_approval",
                    "action": decision.action,
                    "arguments": decision.arguments,
                }

            # Run tool execution
            try:
                fn = TOOL_REGISTRY[decision.action]
                observation = fn(**decision.arguments)
            except Exception as exc:
                observation = f"Tool Error: {exc}"

            await self.db.append_memory(
                self.agent_id, "user", f"Tool '{decision.action}' output:\n{observation}"
            )
            history = await self.db.get_memory(self.agent_id)

        await self.db.update_agent_status(self.agent_id, "max_steps_reached", self.max_steps)
        return {"agent_id": self.agent_id, "status": "max_steps_reached"}
