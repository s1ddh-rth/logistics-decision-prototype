"""Tunable constants for the logistics decision engine.

Every assumption from the brief lives here so the engine has a single
source of truth and the README assumptions table stays in sync with code.
"""

SHIFT_HOURS = 8
DELIVERIES_PER_DRIVER_PER_SHIFT = 8

EXPRESS_SLA_HOURS = 2
STANDARD_SLA_HOURS = SHIFT_HOURS

DRIVER_SHIFT_COST = 120.0
EXPRESS_PENALTY = 25.0
STANDARD_PENALTY = 8.0

WEATHER_MULTIPLIER = {
    "clear": 1.0,
    "light": 0.8,
    "heavy_snow": 0.6,
}

EVENT_SLOWDOWN = {
    "none": 0.0,
    "minor": 0.15,
    "major": 0.30,
}

DEFAULT_ZONE_AFFECTED_SHARE = 0.40

DEFAULT_NUM_DRIVERS = 10
DEFAULT_NUM_ORDERS = 50
DEFAULT_EXPRESS_SHARE = 0.40

WEATHER_RISK_SCORE = {"clear": 0, "light": 40, "heavy_snow": 90}
TRAFFIC_RISK_SCORE = {"none": 0, "minor": 40, "major": 75}

RISK_WEIGHTS = {"weather": 0.4, "traffic": 0.3, "load": 0.3}

MAX_EXTRA_DRIVERS_TO_CONSIDER = 3

# LLM providers are tried in this order. Either may be missing — the
# pipeline falls back to templated strings if neither is reachable.
GROQ_MODEL = "llama-3.3-70b-versatile"
ANTHROPIC_MODEL = "claude-haiku-4-5"
