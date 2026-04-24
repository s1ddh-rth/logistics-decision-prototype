"""Operational risk calculation.

Two outputs that look similar but serve different purposes:
- The capacity / shortfall numbers drive the prescription (categorical
  risk_level + finance trade-off).
- The weighted 0-100 risk_score is for explanation / display so the UI
  can show *why* the situation is rated the way it is.
They're complementary, not redundant.
"""

import config


def compute_risk(
    num_drivers: int,
    num_orders: int,
    num_express_orders: int,
    weather: str,
    event: str,
    zone_affected_share: float,
) -> dict:
    weather_mult = config.WEATHER_MULTIPLIER[weather]
    event_slow = config.EVENT_SLOWDOWN[event]

    raw_capacity = num_drivers * config.DELIVERIES_PER_DRIVER_PER_SHIFT
    effective_capacity = raw_capacity * weather_mult * (1 - zone_affected_share * event_slow)
    effective_capacity = round(effective_capacity, 2)

    demand = num_orders
    shortfall = max(0, demand - effective_capacity)
    # Express prioritised last: only at risk if shortfall > standard count
    # but the brief says "min(express_demand, capacity_shortfall)" so we follow that:
    # interpretation = how many Express orders are *exposed* to the shortfall.
    express_at_risk = min(num_express_orders, int(round(shortfall)))

    speed_reduction_pct = round((1 - effective_capacity / raw_capacity) * 100, 1) if raw_capacity else 0.0

    weather_score = config.WEATHER_RISK_SCORE[weather]
    traffic_score = config.TRAFFIC_RISK_SCORE[event]
    load_score = min(100, (demand / effective_capacity) * 50) if effective_capacity else 100
    load_score = round(load_score, 1)

    w = config.RISK_WEIGHTS
    risk_score = round(
        w["weather"] * weather_score
        + w["traffic"] * traffic_score
        + w["load"] * load_score
    )

    return {
        "raw_capacity": raw_capacity,
        "effective_capacity": effective_capacity,
        "demand": demand,
        "shortfall": round(shortfall, 2),
        "express_at_risk": express_at_risk,
        "speed_reduction_pct": speed_reduction_pct,
        "risk_score": risk_score,
        "risk_components": {
            "weather": weather_score,
            "traffic": traffic_score,
            "load": load_score,
        },
        "inputs": {
            "weather_multiplier": weather_mult,
            "event_slowdown": event_slow,
            "zone_affected_share": zone_affected_share,
        },
    }


if __name__ == "__main__":
    sample = compute_risk(
        num_drivers=10,
        num_orders=50,
        num_express_orders=20,
        weather="heavy_snow",
        event="major",
        zone_affected_share=0.4,
    )
    import json
    print(json.dumps(sample, indent=2))
