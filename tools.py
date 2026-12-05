from __future__ import annotations

SAFETY_TERMS = ("overheat", "danger", "unsafe", "burn", "smoke", "smell", "hot")


def pricing_snapshot(current: float, cost: float, competitor: float | None) -> dict[str, float]:
    market_target = (current + competitor) / 2 if competitor is not None else current
    recommended = round(max(market_target, cost / 0.7), 2)
    margin = (recommended - cost) / recommended * 100
    return {"recommended": recommended, "gross_margin": margin}


def review_safety_flags(text: str) -> list[str]:
    lines = [line.strip(" -•\t") for line in text.splitlines() if line.strip()]
    return [line for line in lines if any(term in line.lower() for term in SAFETY_TERMS)]


def crew_tools_for(agent_key: str) -> list:
    from crewai.tools import tool

    if agent_key == "pricing_analyst":
        @tool("Gross margin calculator")
        def gross_margin_calculator(unit_cost: float, current_price: float, competitor_price: float) -> str:
            """Calculate an advisory price with a 30 percent gross-margin floor using the given prices."""
            result = pricing_snapshot(current_price, unit_cost, competitor_price if competitor_price > 0 else None)
            return (
                f"Suggested test price: ${result['recommended']:.2f}; "
                f"gross margin before other costs: {result['gross_margin']:.1f} percent. "
                "This is an advisory calculation, not a store update."
            )

        return [gross_margin_calculator]

    if agent_key == "feedback_analyst":
        @tool("Review safety phrase scanner")
        def review_safety_scanner(review_text: str) -> str:
            """Flag supplied review lines containing common product safety concern phrases."""
            flagged = review_safety_flags(review_text)
            if not flagged:
                return "No configured safety keywords detected; this does not prove that no safety issue exists."
            return "Human investigation recommended for these supplied review lines: " + " | ".join(flagged)

        return [review_safety_scanner]

    return []
