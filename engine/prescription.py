"""Decision rules: combine risk + finance into a prescription.

This is where the engine commits to an action. Rule order matters — first
match wins. Risk level and confidence are derived here too so the LLM
formatter never has to compute anything itself.
"""


def _risk_level(shortfall: float, demand: int) -> str:
    if demand == 0:
        return "Low"
    ratio = shortfall / demand
    if ratio >= 0.25:
        return "High"
    if ratio >= 0.10:
        return "Medium"
    return "Low"


def _confidence(best_total_cost: float, next_best_cost: float) -> str:
    if best_total_cost <= 0:
        # No cost to act → very confident the do-nothing is right
        # (or every option is free, which is fine).
        return "90%"
    gap_ratio = (next_best_cost - best_total_cost) / best_total_cost
    if gap_ratio > 0.40:
        return "90%"
    if gap_ratio > 0.20:
        return "80%"
    if gap_ratio > 0.10:
        return "70%"
    return "60%"


def _prescription_text(n_extra: int, express_at_risk: int) -> str:
    if n_extra > 0 and express_at_risk > 0:
        return f"Deploy {n_extra} additional drivers AND prioritise Express deliveries"
    if n_extra > 0:
        return f"Deploy {n_extra} additional drivers"
    if express_at_risk > 0:
        return "Prioritise Express deliveries; defer Standard to tomorrow's first window"
    return "Standard operations — no intervention needed"


def build_prescription(risk: dict, finance: dict) -> dict:
    n_extra = finance["best_option_n_extra"]
    express_at_risk = risk["express_at_risk"]

    return {
        "risk_level": _risk_level(risk["shortfall"], risk["demand"]),
        "estimated_impact": f"Delivery speed reduced by approx {round(risk['speed_reduction_pct'])}%",
        "prescription_action": _prescription_text(n_extra, express_at_risk),
        "confidence_score": _confidence(finance["best_total_cost"], finance["next_best_total_cost"]),
    }


if __name__ == "__main__":
    from engine.risk import compute_risk
    from engine.finance import evaluate_options

    risk = compute_risk(
        num_drivers=10, num_orders=50, num_express_orders=20,
        weather="heavy_snow", event="major", zone_affected_share=0.4,
    )
    finance = evaluate_options(
        num_drivers=10, num_orders=50, num_standard_orders=30, num_express_orders=20,
        weather="heavy_snow", event="major", zone_affected_share=0.4,
    )
    import json
    print(json.dumps(build_prescription(risk, finance), indent=2))
