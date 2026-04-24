# Logistics Decision-Intelligence Prototype

## Problem

A delivery hub manager juggles drivers, weather, local events, and a queue of
orders split between premium (Express, 2-hour SLA) and standard (same-day SLA)
tiers. When conditions worsen, the question isn't *"is there a problem?"* —
it's *"what should I do about it, right now, in one decision?"* This prototype
takes the live operational picture and outputs a single prescriptive WhatsApp
alert: a categorical risk level, a one-line explanation, an estimated impact,
a recommended action, and a confidence figure.

## Architecture

```
                ┌─────────────────────┐
                │  data/mock_data.py  │   deterministic 50 orders, 10 drivers
                └──────────┬──────────┘
                           ▼
         ┌─────────────────────────────────┐
         │            engine/              │
         │  risk.py     → capacity, shortfall, weighted 0–100 score
         │  finance.py  → cost across 0..3 extra drivers, picks min
         │  prescription.py → rule-based decision + risk_level + confidence
         │  llm.py      → LLM phrases numbers (Groq → Anthropic → fallback)
         └─────────────────┬───────────────┘
                           ▼
            ┌──────────────────────────────┐
            │  main.py  →  final 5-key JSON │
            └──────────┬─────────┬──────────┘
                       ▼         ▼
              ┌──────────────┐ ┌──────────────────────┐
              │   app.py     │ │ whatsapp_preview.html│
              │ (Streamlit)  │ │ (static chat bubble) │
              └──────────────┘ └──────────────────────┘
```

The engine **decides**. The LLM only **phrases** the decision. Every number in
the final JSON is traceable to a line of Python.

## Assumptions

| Parameter | Value | Rationale |
|---|---|---|
| Shift length | 8 hours | Standard logistics shift |
| Normal deliveries per driver per shift | 8 | ~1 per hour incl. loading/driving |
| Express SLA | 2 hours | Premium tier |
| Standard SLA | Same-day (by end of shift) | Default tier |
| Fixed cost per driver per shift | £120 | Wage + vehicle |
| Missed Express penalty | £25 / order | Refund + reputational cost |
| Missed Standard penalty | £8 / order | Smaller refund |
| Heavy snow capacity multiplier | ×0.6 | Matches brief example |
| Light snow / rain multiplier | ×0.8 | |
| Major event slowdown (within affected zone) | -30% | |
| Minor event slowdown | -15% | |
| Default zone-affected share | 40% of orders | Roughly matches a real hub geography |
| Default order mix | 30 Standard + 20 Express (of 50) | Reasonable Express weight |

All of these live in `config.py` as a single source of truth.

## How to run

```bash
# 1. Install
pip install -r requirements.txt

# 2. (Optional) Set at least one LLM key for live phrasing.
#    Primary: GROQ_API_KEY. Fallback: ANTHROPIC_API_KEY.
#    If both are missing, templated strings are used — the pipeline still runs.
cp .env.example .env
# edit .env and fill in GROQ_API_KEY (and/or ANTHROPIC_API_KEY)

# 3. CLI — prints the final JSON
python main.py

# 4. Streamlit — the live demo
streamlit run app.py

# 5. Open whatsapp_preview.html in any browser for the static chat mock
```

The LLM step tries providers in order: **Groq → Anthropic Claude → templated
fallback**. Whichever is reachable first wins; if every provider is missing
or fails, templated strings are used so the pipeline never crashes. The
Streamlit UI shows which provider produced the current alert.

## Logic walkthrough

**Risk** (`engine/risk.py`)
1. `effective_capacity = drivers × deliveries_per_shift × weather_mult × (1 − zone_share × event_slowdown)`
2. `shortfall = max(0, demand − effective_capacity)`
3. `express_at_risk = min(express_demand, shortfall)` — worst-case exposure used as a flag for the prescription rules
4. **Weighted risk score (0–100)** for display: `0.4 × weather + 0.3 × traffic + 0.3 × load`. The categorical `risk_level` in the alert is driven by the shortfall ratio (below) — they're complementary lenses, not the same thing.

**Finance** (`engine/finance.py`)
For `n_extra ∈ {0, 1, 2, 3}`:
- Recompute capacity → residual shortfall.
- Assume Standard absorbs the shortfall first (Express is the premium we're protecting).
- `total_cost = n_extra × £120 + missed_express × £25 + missed_standard × £8`.
- Pick the option with minimum total cost.

**Prescription** (`engine/prescription.py`)
First-match rule order:
1. extra > 0 AND express_at_risk > 0 → "Deploy {n} drivers AND prioritise Express"
2. extra > 0 → "Deploy {n} drivers"
3. express_at_risk > 0 → "Prioritise Express; defer Standard"
4. else → "Standard operations — no intervention"

`risk_level` from `shortfall / demand`: ≥25% High, ≥10% Medium, else Low.
`confidence_score` from cost gap between chosen and next-best option:
>40% gap → 90%, >20% → 80%, >10% → 70%, else 60%.

**LLM** (`engine/llm.py`)
Receives the computed metrics, returns ONLY two short text fields
(`risk_summary`, `prescription`). The prompt forbids invented numbers. All
other fields in the final JSON come straight from the engine. Provider
chain: Groq (primary) → Anthropic (secondary) → templated fallback — the
first provider with a valid API key and a successful call wins.

## Example output

Default scenario (10 drivers, 50 orders, 40% Express, heavy snow + major event,
40% of orders in affected zone):

```json
{
  "risk_level": "Medium",
  "risk_summary": "SLA failure likely — heavy snow and major local event cut effective capacity below demand (42.24 vs 50).",
  "estimated_impact": "Delivery speed reduced by approx 47%",
  "prescription": "Prioritise Express deliveries; defer Standard to tomorrow's first window",
  "confidence_score": "90%"
}
```

Note that the engine recommends **not** adding drivers in this exact scenario:
the £64 in standard penalties is cheaper than spending £120 on an extra driver.
Sliding the demand higher in the Streamlit app flips the prescription — that's
the point of the live demo.

## Limitations / what we'd add with more time

- **Real routing**: capacity is currently a flat orders-per-driver figure.
  Real hubs care about geography, vehicle type, and stop sequencing.
- **Historical SLA data**: confidence is currently derived from the cost gap
  between options. Calibrating against actual SLA hit rates from past shifts
  would be more honest.
- **Driver-specific skills / shifts**: we treat drivers as fungible.
- **Streaming inputs**: the prototype is a snapshot. Production would refresh
  on order arrivals, weather updates, and event feeds.
- **Multi-hub view**: a regional dispatcher might rebalance drivers across
  hubs rather than just adding more.
- **Test coverage**: only smoke-checks via `__main__` blocks today.
