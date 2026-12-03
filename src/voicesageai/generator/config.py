"""Generator configuration and scenario engine (taxonomy + planted issues)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
CONTRACTS_DIR = ROOT / "contracts"

SCALES = {"tiny": 400, "small": 3000, "default": 20000, "large": 60000}


@dataclass(frozen=True)
class GeneratorConfig:
    seed: int = 42
    scale: str = "default"
    dirty_rate: float = 0.0  # 0 = perfectly clean; ~0.02 = realistic raw feed
    contracts_dir: Path = CONTRACTS_DIR
    end_date: date | None = None  # last simulated day; None = the scenario's end (2025-12-31)
    as_of: datetime | None = None  # "now" of the feed: nothing is created after it (used with end_date=today)

    @property
    def n_customers(self) -> int:
        return SCALES[self.scale]


def load_yaml(name: str, contracts_dir: Path = CONTRACTS_DIR) -> dict:
    return yaml.safe_load((contracts_dir / name).read_text(encoding="utf-8"))


@dataclass(frozen=True)
class PlantedIssue:
    id: str
    theme: str
    category: str
    sub_category: str
    region: str
    channel: str
    start: date
    end: date
    severity: float
    story: str

    def matches(self, d: date, region: str, channel: str, cats: set, subcats: set) -> bool:
        if not (self.start <= d <= self.end):
            return False
        if self.region != "ALL" and self.region != region:
            return False
        if self.channel != "ALL" and self.channel != channel:
            return False
        if self.category != "ALL" and self.category not in cats:
            return False
        if self.sub_category != "ALL" and self.sub_category not in subcats:
            return False
        return True


class Scenario:
    """Resolves incident probabilities for a theme given an order/ticket context."""

    def __init__(self, cfg: GeneratorConfig):
        tax = load_yaml("theme_taxonomy.yaml", cfg.contracts_dir)
        scn = load_yaml("planted_issues.yaml", cfg.contracts_dir)
        self.themes: dict[str, dict] = tax["themes"]
        self.start: date = scn["simulation"]["start_date"]
        self.end: date = cfg.end_date or scn["simulation"]["end_date"]
        self.issues = [
            PlantedIssue(
                id=i["id"],
                theme=i["theme"],
                category=i["category"],
                sub_category=i["sub_category"],
                region=i["region"],
                channel=i["channel"],
                start=i["start_date"],
                end=i["end_date"],
                severity=float(i["severity"]),
                story=i["story"],
            )
            for i in scn["issues"]
            if i["start_date"] <= self.end  # issues that have not started yet at the feed's end are not planted
        ]
        self._by_theme: dict[str, list[PlantedIssue]] = {}
        for i in self.issues:
            self._by_theme.setdefault(i.theme, []).append(i)

    def severity(self, theme: str, d: date, region: str, channel: str, cats: set, subcats: set) -> float:
        sev = 0.0
        for i in self._by_theme.get(theme, ()):
            if i.matches(d, region, channel, cats, subcats):
                sev = max(sev, i.severity)
        return sev

    def prob(self, theme: str, d: date, region: str, channel: str, cats: set, subcats: set) -> float:
        spec = self.themes[theme]
        only_cat = spec.get("only_category")
        if only_cat and only_cat not in cats:
            return 0.0
        only_ch = spec.get("only_channels")
        if only_ch and channel not in only_ch:
            return 0.0
        sev = self.severity(theme, d, region, channel, cats, subcats)
        return spec["base_rate"] + sev * (spec["max_rate"] - spec["base_rate"])

    def active_issues(self, d: date) -> list[PlantedIssue]:
        return [i for i in self.issues if i.start <= d <= i.end]
