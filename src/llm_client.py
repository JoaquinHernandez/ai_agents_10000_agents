import asyncio
import logging
import os
import time
from typing import Dict, List
import httpx

logger = logging.getLogger("LLMClient")


class UnifiedLLMClient:
    def __init__(self):
        self.vendor = os.getenv("LLM_VENDOR", "openai").lower()
        self.model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.api_key = os.getenv("LLM_API_KEY", "")
        self.ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

        # Rate Limit Token Bucket
        rpm = int(os.getenv("MAX_REQUESTS_PER_MINUTE", "1200"))
        self.rate_limit_delay = 60.0 / rpm
        self.last_call_time = 0.0
        self.lock = asyncio.Lock()
        self.timeout = httpx.Timeout(30.0)

    async def _throttle(self) -> None:
        async with self.lock:
            now = time.time()
            elapsed = now - self.last_call_time
            if elapsed < self.rate_limit_delay:
                await asyncio.sleep(self.rate_limit_delay - elapsed)
            self.last_call_time = time.time()

    async def chat(self, messages: List[Dict[str, str]], retries: int = 3) -> str:
        for attempt in range(retries):
            await self._throttle()
            try:
                if self.vendor == "openai":
                    return await self._openai(messages)
                elif self.vendor == "anthropic":
                    return await self._anthropic(messages)
                elif self.vendor == "gemini":
                    return await self._gemini(messages)
                elif self.vendor == "ollama":
                    return await self._ollama(messages)
                raise ValueError(f"Unknown vendor: {self.vendor}")
            except Exception as exc:
                if attempt == retries - 1:
                    raise exc
                backoff = (2 ** attempt) + 0.5
                logger.warning("LLM call failed (%s), retrying in %.1fs...", exc, backoff)
                await asyncio.sleep(backoff)
        return "{}"

    async def _openai(self, messages: List[Dict[str, str]]) -> str:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "response_format": {"type": "json_object"},
                    "messages": messages,
                },
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]

    async def _anthropic(self, messages: List[Dict[str, str]]) -> str:
        sys_msg = next((m["content"] for m in messages if m["role"] == "system"), "")
        chat_msgs = [m for m in messages if m["role"] != "system"]
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": self.model,
                    "max_tokens": 1024,
                    "system": sys_msg,
                    "messages": chat_msgs,
                },
            )
            r.raise_for_status()
            return r.json()["content"][0]["text"]

    async def _gemini(self, messages: List[Dict[str, str]]) -> str:
        sys_msg = next((m["content"] for m in messages if m["role"] == "system"), "")
        contents = [
            {
                "role": "model" if m["role"] == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in messages
            if m["role"] != "system"
        ]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.post(
                url,
                json={
                    "systemInstruction": {"parts": [{"text": sys_msg}]},
                    "contents": contents,
                    "generationConfig": {"responseMimeType": "application/json"},
                },
            )
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]

    async def _ollama(self, messages: List[Dict[str, str]]) -> str:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.post(
                f"{self.ollama_url}/api/chat",
                json={
                    "model": self.model,
                    "format": "json",
                    "stream": False,
                    "messages": messages,
                },
            )
            r.raise_for_status()
            return r.json()["message"]["content"]
