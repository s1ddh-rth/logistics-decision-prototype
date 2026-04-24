"""Trade-off math: how many extra drivers minimise total cost?

For each candidate (0..MAX_EXTRA_DRIVERS_TO_CONSIDER) we recompute capacity
under the *same* weather/event multipliers, work out the residual shortfall,
assume Standard orders absorb the shortfall first (Express is the premium
tier we're trying to protect), then sum penalty + extra-driver cost.
"""

import config


def evaluate_options(
    num_drivers: int,
    num_orders: int,
    num_standard_orders: int,
    num_express_orders: int,
    weather: str,
    event: str,
    zone_affected_share: float,
) -> dict:
    weather_mult = config.WEATHER_MULTIPLIER[weather]
    event_slow = config.EVENT_SLOWDOWN[event]
    capacity_factor = weather_mult * (1 - zone_affected_share * event_slow)

    breakdown = []
    for n_extra in range(config.MAX_EXTRA_DRIVERS_TO_CONSIDER + 1):
        new_capacity = (num_drivers + n_extra) * config.DELIVERIES_PER_DRIVER_PER_SHIFT * capacity_factor
        new_shortfall = max(0, num_orders - new_capacity)

        missed_standard = min(num_standard_orders, new_shortfall)
        missed_express = max(0, new_shortfall - num_standard_orders)
        missed_express = min(missed_express, num_express_orders)

        # Round missed counts to whole orders for a sensible penalty figure.
        missed_standard_int = int(round(missed_standard))
        missed_express_int = int(round(missed_express))

        extra_cost = n_extra * config.DRIVER_SHIFT_COST
        penalty_cost = (
            missed_express_int * config.EXPRESS_PENALTY
            + missed_standard_int * config.STANDARD_PENALTY
        )
        total_cost = extra_cost + penalty_cost

        breakdown.append({
            "n_extra": n_extra,
            "new_capacity": round(new_capacity, 2),
            "shortfall": round(new_shortfall, 2),
            "missed_express": missed_express_int,
            "missed_standard": missed_standard_int,
            "extra_cost": round(extra_cost, 2),
            "penalty_cost": round(penalty_cost, 2),
            "total_cost": round(total_cost, 2),
        })

    best = min(breakdown, key=lambda x: x["total_cost"])
    sorted_costs = sorted(b["total_cost"] for b in breakdown)
    next_best_cost = sorted_costs[1] if len(sorted_costs) > 1 else best["total_cost"]
    cost_gap = next_best_cost - best["total_cost"]

    return {
        "best_option_n_extra": best["n_extra"],
        "best_total_cost": best["total_cost"],
        "next_best_total_cost": next_best_cost,
        "cost_gap": round(cost_gap, 2),
        "breakdown_by_option": breakdown,
    }


if __name__ == "__main__":
    result = evaluate_options(
        num_drivers=10,
        num_orders=50,
        num_standard_orders=30,
        num_express_orders=20,
        weather="heavy_snow",
        event="major",
        zone_affected_share=0.4,
    )
    import json
    print(json.dumps(result, indent=2))
