"""LLM client: Groq (open Llama models) first, Gemini as backup. Retries on overload."""
import asyncio
import logging
import os

import httpx

log = logging.getLogger("careerbot.llm")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODELS = [m.strip() for m in os.getenv("GROQ_MODELS", "llama-3.3-70b-versatile,llama-3.1-8b-instant").split(",") if m.strip()]
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODELS = [m.strip() for m in os.getenv("GEMINI_MODELS", "gemini-3.8-flash,gemini-3.1-flash-lite,gemini-flash-latest").split(",") if m.strip()]

RETRY_STATUS = {429, 500, 502, 503, 504}

SYSTEM_PROMPT = """You are CareerPath, a friendly career guidance assistant for students.
Rules:
- Base advice on the student's interests, skills and goals when they are provided.
- Be practical and specific: name real career fields, tools, courses and project ideas.
- Write in plain text (no markdown symbols like ** or #). Use short lines and simple dashes for lists.
- Keep answers under 350 words unless a roadmap is requested.
- If a question is unrelated to careers, education or skills, politely steer back to career guidance.
- Be honest that job markets change and encourage the student to verify with current sources."""


async def _groq(client: httpx.AsyncClient, model: str, system: str, history: list[dict], user_text: str) -> str:
    messages = [{"role": "system", "content": system}]
    for m in history:
        messages.append({"role": "assistant" if m["role"] == "model" else "user", "content": m["text"]})
    messages.append({"role": "user", "content": user_text})
    r = await client.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
        json={"model": model, "messages": messages, "temperature": 0.7, "max_tokens": 2000},
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip()


async def _gemini(client: httpx.AsyncClient, model: str, system: str, history: list[dict], user_text: str) -> str:
    contents = [{"role": m["role"], "parts": [{"text": m["text"]}]} for m in history]
    contents.append({"role": "user", "parts": [{"text": user_text}]})
    r = await client.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": GEMINI_API_KEY},
        json={
            "system_instruction": {"parts": [{"text": system}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.7, "maxOutputTokens": 4000},
        },
    )
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()


async def ask(history: list[dict], user_text: str, profile: str = "") -> str:
    """history: list of {"role": "user"|"model", "text": str}."""
    system = SYSTEM_PROMPT + (f"\n\nStudent profile:\n{profile}" if profile else "")

    attempts = []
    if GROQ_API_KEY:
        attempts += [("groq", m, _groq) for m in GROQ_MODELS]
    if GEMINI_API_KEY:
        attempts += [("gemini", m, _gemini) for m in GEMINI_MODELS]
    if not attempts:
        raise RuntimeError("Set GROQ_API_KEY and/or GEMINI_API_KEY in .env")

    last_error: Exception | None = None
    async with httpx.AsyncClient(timeout=45) as client:
        for provider, model, fn in attempts:
            for attempt in (1, 2):
                try:
                    answer = await fn(client, model, system, history, user_text)
                    log.info("Answered with %s/%s", provider, model)
                    return answer
                except httpx.HTTPStatusError as e:
                    last_error = e
                    code = e.response.status_code
                    log.warning("%s/%s failed: HTTP %d %s", provider, model, code, e.response.text[:200])
                    if code not in RETRY_STATUS:
                        break
                except Exception as e:  # timeouts, bad response shape, network
                    last_error = e
                    log.warning("%s/%s failed: %r", provider, model, e)
                if attempt == 1:
                    await asyncio.sleep(2)
    raise RuntimeError(f"All models failed. Last error: {last_error!r}")