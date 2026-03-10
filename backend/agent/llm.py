"""
llm.py — Unified LLM client for PayMind AI.

Supports OpenAI (GPT-4o-mini), Google Gemini, and Groq (LLaMA).
Priority: OpenAI → Gemini → Groq → empty string (triggers keyword fallback).

Set OPENAI_API_KEY, GEMINI_API_KEY, or GROQ_API_KEY in backend/.env to activate.
"""

import os


def get_llm_response(
    prompt: str,
    system_prompt: str = "",
    json_mode: bool = False,
) -> str:
    """
    Request a text completion from the configured LLM provider.
    Returns an empty string if no API key is configured,
    signalling callers to fall back to keyword-based logic.
    """
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    gemini_key  = os.getenv("GEMINI_API_KEY", "").strip()

    if openai_key:
        result = _call_openai(prompt, system_prompt, json_mode, openai_key)
        if result:
            return result

    if gemini_key:
        result = _call_gemini(prompt, system_prompt, gemini_key)
        if result:
            return result

    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        result = _call_groq(prompt, system_prompt, json_mode, groq_key)
        if result:
            return result

    return ""   # No LLM configured or all providers failed


# ---------------------------------------------------------------------------
# OpenAI
# ---------------------------------------------------------------------------

def _call_openai(
    prompt: str, system_prompt: str, json_mode: bool, api_key: str
) -> str:
    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        kwargs: dict = {
            "model": "gpt-4o-mini",
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": 1200,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        resp = client.chat.completions.create(**kwargs)
        return resp.choices[0].message.content.strip()
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Google Gemini (new google-genai SDK >= 1.0)
# ---------------------------------------------------------------------------

# Models tried in order — stops at first success
_GEMINI_MODELS = [
    "gemini-2.0-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
]


# ---------------------------------------------------------------------------
# Groq (OpenAI-compatible, LLaMA models)
# ---------------------------------------------------------------------------

_GROQ_MODEL = "llama-3.1-8b-instant"


def _call_groq(
    prompt: str, system_prompt: str, json_mode: bool, api_key: str
) -> str:
    try:
        from groq import Groq

        client = Groq(api_key=api_key)
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        kwargs: dict = {
            "model": _GROQ_MODEL,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": 1200,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        resp = client.chat.completions.create(**kwargs)
        return resp.choices[0].message.content.strip()
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Google Gemini (new google-genai SDK >= 1.0)
# ---------------------------------------------------------------------------

def _call_gemini(prompt: str, system_prompt: str, api_key: str) -> str:
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)

        for model in _GEMINI_MODELS:
            try:
                config = types.GenerateContentConfig(
                    system_instruction=system_prompt if system_prompt else None,
                    temperature=0.3,
                    max_output_tokens=1200,
                )
                resp = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=config,
                )
                return resp.text.strip()
            except Exception as model_err:
                err_str = str(model_err)
                # 429 = quota exhausted → try next model
                # 404 = model not available → try next model
                if "429" in err_str or "404" in err_str:
                    continue
                # Any other error (auth, network) → stop trying
                break
        return ""
    except Exception:
        return ""
