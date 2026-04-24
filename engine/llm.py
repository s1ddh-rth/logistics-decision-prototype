"""LLM formatter — phrases the engine's numbers into natural language.

CRITICAL CONTRACT: the LLM never *decides* anything. It only converts
already-computed metrics into two short text fields (risk_summary,
prescription). All numbers in the final JSON come from the engine.

Provider order: Groq (primary) → Anthropic Claude (secondary) → templated
fallback. The pipeline never crashes: if both API providers are unavailable
or fail, we return templated strings built from the computed metrics.
"""

import json
import os
from typing import Callable

import config

try:
    from groq import Groq
    _GROQ_AVAILABLE = True
except ImportError:
    _GROQ_AVAILABLE = False

try:
    from anthropic import Anthropic
    _ANTHROPIC_AVAILABLE = True
except ImportError:
    _ANTHROPIC_AVAILABLE = False


PROMPT_TEMPLATE = """You are formatting a logistics alert for a hub manager's WhatsApp.

Given these computed facts, produce two short text fields. Do not invent numbers.
Use ONLY facts provided.

Facts:
{facts}

Return ONLY a JSON object with these two keys, no preamble:
- "risk_summary": ONE sentence, max 15 words, stating WHY operational risk is elevated (reference weather/traffic/load — not just numbers)
- "prescription": ONE sentence, max 20 words, an imperative command for the hub manager"""


def _facts_for_prompt(metrics: dict) -> dict:
    """Subset of metrics worth showing the LLM — keep prompt tight."""
    return {
        "weather": metrics["external"]["weather"],
        "event": metrics["external"]["event"],
        "drivers_on_shift": metrics["num_drivers"],
        "pending_orders": metrics["num_orders"],
        "express_orders": metrics["num_express_orders"],
        "effective_capacity": metrics["risk"]["effective_capacity"],
        "shortfall": metrics["risk"]["shortfall"],
        "express_at_risk": metrics["risk"]["express_at_risk"],
        "speed_reduction_pct": metrics["risk"]["speed_reduction_pct"],
        "risk_level": metrics["prescription"]["risk_level"],
        "recommended_extra_drivers": metrics["finance"]["best_option_n_extra"],
        "recommended_action": metrics["prescription"]["prescription_action"],
    }


def _fallback(metrics: dict) -> dict:
    facts = _facts_for_prompt(metrics)
    weather = facts["weather"].replace("_", " ")
    event = facts["event"]

    causes = []
    if weather != "clear":
        causes.append(weather)
    if event != "none":
        causes.append(f"{event} local event")
    cause_str = " and ".join(causes) if causes else "elevated demand"

    summary = (
        f"SLA failure likely — {cause_str} cut effective capacity below demand "
        f"({facts['effective_capacity']} vs {facts['pending_orders']})."
    )
    return {
        "risk_summary": summary,
        "prescription": facts["recommended_action"],
    }


def _parse_llm_json(text: str) -> dict:
    """LLM sometimes wraps JSON in code fences — strip and parse."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.rsplit("```", 1)[0]
    return json.loads(text.strip())


def _call_groq(prompt: str) -> str:
    client = Groq(api_key=os.environ["GROQ_API_KEY"])
    response = client.chat.completions.create(
        model=config.GROQ_MODEL,
        max_tokens=300,
        response_format={"type": "json_object"},
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content


def _call_anthropic(prompt: str) -> str:
    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    response = client.messages.create(
        model=config.ANTHROPIC_MODEL,
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


def _active_providers() -> list[tuple[str, Callable[[str], str]]]:
    """(name, call_fn) pairs, in preference order, skipping any provider
    whose SDK or API key is missing."""
    providers: list[tuple[str, Callable[[str], str]]] = []
    if _GROQ_AVAILABLE and os.environ.get("GROQ_API_KEY"):
        providers.append(("groq", _call_groq))
    if _ANTHROPIC_AVAILABLE and os.environ.get("ANTHROPIC_API_KEY"):
        providers.append(("anthropic", _call_anthropic))
    return providers


def format_alert(metrics: dict) -> dict:
    """Returns {risk_summary, prescription, provider}. Never raises.

    `provider` tells the caller which path produced the text — useful for
    the Streamlit footer ("via groq" / "via anthropic" / "templated fallback").
    """
    providers = _active_providers()
    if not providers:
        out = _fallback(metrics)
        out["provider"] = "fallback"
        return out

    facts = _facts_for_prompt(metrics)
    prompt = PROMPT_TEMPLATE.format(facts=json.dumps(facts, indent=2))

    for name, call in providers:
        try:
            text = call(prompt)
            parsed = _parse_llm_json(text)
            if "risk_summary" not in parsed or "prescription" not in parsed:
                continue
            return {
                "risk_summary": str(parsed["risk_summary"]),
                "prescription": str(parsed["prescription"]),
                "provider": name,
            }
        except Exception:
            continue

    out = _fallback(metrics)
    out["provider"] = "fallback"
    return out


if __name__ == "__main__":
    sample_metrics = {
        "num_drivers": 10, "num_orders": 50, "num_express_orders": 20,
        "external": {"weather": "heavy_snow", "event": "major"},
        "risk": {"effective_capacity": 42.24, "shortfall": 7.76, "express_at_risk": 8, "speed_reduction_pct": 47.2},
        "finance": {"best_option_n_extra": 0},
        "prescription": {
            "risk_level": "Medium",
            "prescription_action": "Prioritise Express deliveries; defer Standard to tomorrow's first window",
        },
    }
    print(json.dumps(format_alert(sample_metrics), indent=2))
