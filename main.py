"""CLI entry point — runs the full pipeline and prints the final JSON.

Pipeline: build scenario → risk → finance → prescription → LLM-formatted text
→ assemble final 5-key JSON matching the brief.
"""

import json

from dotenv import load_dotenv

from data.mock_data import build_scenario
from engine.finance import evaluate_options
from engine.llm import format_alert
from engine.prescription import build_prescription
from engine.risk import compute_risk


def run_pipeline(
    num_drivers: int = 10,
    num_orders: int = 50,
    express_share: float = 0.40,
    weather: str = "heavy_snow",
    event: str = "major",
    zone_affected_share: float = 0.40,
) -> dict:
    """Returns a dict containing both the final alert JSON and all intermediate
    metrics — the Streamlit app needs the intermediates for display."""
    scenario = build_scenario(
        num_drivers=num_drivers,
        num_orders=num_orders,
        express_share=express_share,
        weather=weather,
        event=event,
        zone_affected_share=zone_affected_share,
    )

    risk = compute_risk(
        num_drivers=scenario["num_drivers"],
        num_orders=scenario["num_orders"],
        num_express_orders=scenario["num_express_orders"],
        weather=weather,
        event=event,
        zone_affected_share=zone_affected_share,
    )

    finance = evaluate_options(
        num_drivers=scenario["num_drivers"],
        num_orders=scenario["num_orders"],
        num_standard_orders=scenario["num_standard_orders"],
        num_express_orders=scenario["num_express_orders"],
        weather=weather,
        event=event,
        zone_affected_share=zone_affected_share,
    )

    prescription = build_prescription(risk, finance)

    metrics_for_llm = {
        "num_drivers": scenario["num_drivers"],
        "num_orders": scenario["num_orders"],
        "num_express_orders": scenario["num_express_orders"],
        "external": scenario["external"],
        "risk": risk,
        "finance": finance,
        "prescription": prescription,
    }
    text_fields = format_alert(metrics_for_llm)

    final_alert = {
        "risk_level": prescription["risk_level"],
        "risk_summary": text_fields["risk_summary"],
        "estimated_impact": prescription["estimated_impact"],
        "prescription": text_fields["prescription"],
        "confidence_score": prescription["confidence_score"],
    }

    return {
        "alert": final_alert,
        "scenario": scenario,
        "risk": risk,
        "finance": finance,
        "prescription": prescription,
        "llm_provider": text_fields.get("provider", "fallback"),
    }


def main():
    load_dotenv()
    result = run_pipeline()
    print(json.dumps(result["alert"], indent=2))


if __name__ == "__main__":
    main()
