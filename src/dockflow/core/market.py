"""The market station: upgrades the player buys with credits during a shift.

Every upgrade lasts until the end of the shift. Prices and limits come from ScenarioConfig.
"""

from __future__ import annotations

from dataclasses import dataclass

from dockflow.config import ScenarioConfig

SPEED = "speed"
FORKLIFT = "forklift"
BATTERY = "battery"


@dataclass(frozen=True)
class MarketItem:
    key: str
    name: str
    description: str
    price: int
    limit: int  # how many times it can be bought in one shift


def market_items(config: ScenarioConfig) -> list[MarketItem]:
    """The goods on offer, in the order the market shows them (keys 1, 2, 3)."""
    return [
        MarketItem(
            SPEED,
            "Turbo motors",
            f"All forklifts drive {config.speed_upgrade_pct} % faster",
            config.speed_upgrade_cost,
            1,
        ),
        MarketItem(
            FORKLIFT,
            "Extra forklift",
            "One more forklift joins the fleet, fully charged",
            config.extra_forklift_cost,
            config.max_extra_forklifts,
        ),
        MarketItem(
            BATTERY,
            "Long-life batteries",
            f"Battery life of all forklifts +{config.battery_upgrade_pct} %",
            config.battery_upgrade_cost,
            1,
        ),
    ]
