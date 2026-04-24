"""Deterministic mock dataset: orders, drivers, and external variables.

The brief calls for ~50 orders, ~10 drivers, plus a weather/event context.
We seed the RNG so every run produces the same dataset — the demo needs to
be reproducible.
"""

import random
from dataclasses import dataclass, asdict
from typing import Literal

import config

SEED = 42

ZONES = ["central", "north", "south", "east", "west"]
AFFECTED_ZONE = "central"


@dataclass
class Order:
    order_id: str
    tier: Literal["express", "standard"]
    zone: str


@dataclass
class Driver:
    driver_id: str
    on_shift: bool


def generate_orders(
    num_orders: int = config.DEFAULT_NUM_ORDERS,
    express_share: float = config.DEFAULT_EXPRESS_SHARE,
    zone_affected_share: float = config.DEFAULT_ZONE_AFFECTED_SHARE,
    seed: int = SEED,
) -> list[Order]:
    rng = random.Random(seed)
    num_express = round(num_orders * express_share)
    num_in_zone = round(num_orders * zone_affected_share)

    tiers = ["express"] * num_express + ["standard"] * (num_orders - num_express)
    rng.shuffle(tiers)

    other_zones = [z for z in ZONES if z != AFFECTED_ZONE]
    zones = [AFFECTED_ZONE] * num_in_zone + [
        rng.choice(other_zones) for _ in range(num_orders - num_in_zone)
    ]
    rng.shuffle(zones)

    return [
        Order(order_id=f"ORD-{i:04d}", tier=tiers[i], zone=zones[i])
        for i in range(num_orders)
    ]


def generate_drivers(num_drivers: int = config.DEFAULT_NUM_DRIVERS) -> list[Driver]:
    return [
        Driver(driver_id=f"DRV-{i:03d}", on_shift=True) for i in range(num_drivers)
    ]


def default_external_vars() -> dict:
    """Default scenario matches the brief's worked example: heavy snow + major event."""
    return {
        "weather": "heavy_snow",
        "event": "major",
        "zone_affected_share": config.DEFAULT_ZONE_AFFECTED_SHARE,
    }


def build_scenario(
    num_drivers: int = config.DEFAULT_NUM_DRIVERS,
    num_orders: int = config.DEFAULT_NUM_ORDERS,
    express_share: float = config.DEFAULT_EXPRESS_SHARE,
    weather: str = "heavy_snow",
    event: str = "major",
    zone_affected_share: float = config.DEFAULT_ZONE_AFFECTED_SHARE,
) -> dict:
    """Bundle everything the engine needs into one dict."""
    orders = generate_orders(num_orders, express_share, zone_affected_share)
    drivers = generate_drivers(num_drivers)

    num_express = sum(1 for o in orders if o.tier == "express")
    num_standard = num_orders - num_express

    return {
        "drivers": drivers,
        "orders": orders,
        "num_drivers": num_drivers,
        "num_orders": num_orders,
        "num_express_orders": num_express,
        "num_standard_orders": num_standard,
        "external": {
            "weather": weather,
            "event": event,
            "zone_affected_share": zone_affected_share,
        },
    }


if __name__ == "__main__":
    scenario = build_scenario()
    print(f"Drivers: {scenario['num_drivers']}")
    print(f"Orders: {scenario['num_orders']} "
          f"(Express: {scenario['num_express_orders']}, "
          f"Standard: {scenario['num_standard_orders']})")
    print(f"External: {scenario['external']}")
    print(f"Sample order: {asdict(scenario['orders'][0])}")
