"""Provider-aware prompt optimization service powered by Google Gemini."""

import os

from dotenv import load_dotenv
from google import genai
from google.genai import errors

from app.models.schemas import (
    OptimizeRequest,
    OptimizeResponse,
    Provider,
    ReasoningEffort,
)

load_dotenv()

MODEL_CANDIDATES: list[str] = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
]

PROVIDER_GUIDANCE: dict[Provider, str] = {
    "openai": (
        "Structure with clear role/objective framing, explicit constraints, "
        "concrete instructions, and an unambiguous expected output format."
    ),
    "anthropic": (
        "Use clear, well-organized sections or XML-style tags where helpful, "
        "explicit boundaries/edge cases, and clear reasoning instructions."
    ),
    "gemini": (
        "Keep instructions direct, structured, and context-clear with explicit "
        "formatting rules and constraints."
    ),
}

EFFORT_GUIDANCE: dict[ReasoningEffort, str] = {
    "low": (
        "Keep the optimized prompt concise and direct. Remove ambiguity and add "
        "only essential constraints without over-engineering it."
    ),
    "medium": (
        "Provide a well-structured prompt covering objective, context/inputs, "
        "key constraints, and desired output structure."
    ),
    "high": (
        "Produce a thorough, production-grade prompt with clear role/objective, "
        "step-by-step instructions, edge cases, constraints, assumptions, and "
        "output/verification criteria."
    ),
}


def _build_meta_prompt(request: OptimizeRequest) -> str:
    provider_rule = PROVIDER_GUIDANCE[request.provider]
    effort_rule = EFFORT_GUIDANCE[request.reasoning_effort]
    system_block = (
        f"Intended System Prompt:\n{request.system_prompt}\n\n"
        if request.system_prompt
        else ""
    )

    return (
        "You are an expert prompt engineering assistant. Rewrite the user's raw "
        "prompt into an optimized prompt tailored to the target configuration.\n\n"
        f"Target Provider: {request.provider}\n"
        f"Target Model: {request.model}\n"
        f"Reasoning Effort: {request.reasoning_effort}\n"
        f"Provider Style Guidance: {provider_rule}\n"
        f"Effort Guidance: {effort_rule}\n\n"
        f"{system_block}"
        "Instructions:\n"
        "- Preserve the user's original intent and requirements.\n"
        "- Avoid contradicting any provided system prompt.\n"
        "- Return ONLY the rewritten prompt text—no preamble, no commentary, "
        "and no surrounding markdown code fences.\n\n"
        f"Raw Prompt:\n{request.prompt}"
    )


async def optimize_prompt(request: OptimizeRequest) -> OptimizeResponse:
    """Optimize a prompt for the requested provider configuration using Gemini."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not configured. Add it to backend/.env or your environment."
        )

    client = genai.Client(api_key=api_key)
    meta_prompt = _build_meta_prompt(request)

    last_error: Exception | None = None
    optimized_text: str | None = None

    for model_name in MODEL_CANDIDATES:
        try:
            response = await client.aio.models.generate_content(
                model=model_name,
                contents=meta_prompt,
            )
            if response.text and response.text.strip():
                optimized_text = response.text.strip()
                break
        except errors.APIError as exc:
            last_error = exc
            if exc.code in (429, 500, 502, 503, 504):
                continue
            raise RuntimeError(f"Gemini API error ({exc.code}): {exc.message}") from exc
        except Exception as exc:
            last_error = exc
            continue

    if not optimized_text:
        raise RuntimeError(
            f"All Gemini candidate models failed ({', '.join(MODEL_CANDIDATES)}). "
            f"Last error: {last_error}"
        )

    return OptimizeResponse(
        original_prompt=request.prompt,
        optimized_prompt=optimized_text,
        provider=request.provider,
        model=request.model,
        reasoning_effort=request.reasoning_effort,
    )