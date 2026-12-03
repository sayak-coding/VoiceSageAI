"""Ask your data: question reading is deterministic and never builds SQL from the question."""

import pytest
import yaml

from voicesageai.ask import Vocab, understand
from voicesageai.contracts import contract_path

THEMES = yaml.safe_load(contract_path("theme_taxonomy.yaml").read_text(encoding="utf-8"))["themes"]
VOCAB = Vocab(
    themes=THEMES,
    kpis={"avg_rating": "Average rating", "csat": "CSAT (% scoring 4 or 5)", "repeat_purchase_90d": "Repeat purchase within 90 days",
          "on_time_delivery": "On-time delivery rate", "net_revenue": "Net revenue"},
    members={"region": ["North", "South"], "channel": ["App", "Website"]},
)  # fmt: skip


@pytest.mark.parametrize(
    "question,intent,theme",
    [
        ("What should we fix first?", "priority", None),
        ("show me the top 5 problems", "priority", None),
        ("How much revenue is at risk from late delivery?", "risk", "delivery_delay"),
        ("what if we fix half of late delivery", "whatif", "delivery_delay"),
        ("Is anything surging right now?", "alerts", None),
        ("Where is late delivery concentrated?", "rootcause", "delivery_delay"),
        ("Does a slow refund really hurt repeat purchases?", "causal", "refund_delay"),
        ("what are customers saying about damaged packaging", "quotes", "damaged_packaging"),
        ("Will payment failures go up next month?", "forecast", "payment_failure"),
        ("how many mention refunds in the last 3 months", "theme_share", "refund_delay"),
        ("how are customers feeling lately", "sentiment", None),
        ("did fixing late delivery work?", "impact", "delivery_delay"),
        ("has refund delay improved since we fixed it", "impact", "refund_delay"),
        ("hello", "none", None),
    ],
)  # fmt: skip
def test_questions_are_read_correctly(question, intent, theme):
    p = understand(question, VOCAB)
    assert (p.intent, p.theme) == (intent, theme)


def test_details_are_extracted():
    p = understand("what if we fix 30% of late delivery", VOCAB)
    assert p.fix == pytest.approx(0.3)
    assert understand("what if we fix half of late delivery", VOCAB).fix == 0.5
    assert understand("how many mention refunds in the last 3 months", VOCAB).months == 3
    p = understand("what is net revenue in the South?", VOCAB)
    assert (p.intent, p.kpi, p.filters) == ("kpi", "net_revenue", {"region": "South"})
    assert understand("Which courier causes late delivery?", VOCAB).dimension == "courier"
    # "app" in "app crash" names the problem, not the channel
    assert understand("is app crash getting worse", VOCAB).filters == {}


def test_hostile_text_is_just_text():
    p = understand("'; DROP TABLE fact_feedback; -- what should we fix first", VOCAB)
    assert p.intent == "priority" and len(p.question) <= 300
    assert understand("x" * 5000, VOCAB).question == "x" * 300


class _Db:
    def tables(self):
        return {"revenue_at_risk", "priority_scores", "theme_forecast", "root_causes", "causal_effects"}

    def rows(self, *a, **k):
        raise AssertionError("no query may run for a theme outside the user's department")

    one = scalar = rows


def test_department_users_cannot_ask_about_other_departments():
    from voicesageai.ask import answer
    from voicesageai.ask.answer import Ctx

    ctx = Ctx(db=_Db(), tx=THEMES, allowed=["refund_delay"], scopes=["metrics"])
    for q in ("how much revenue is at risk from late delivery", "what if we fix half of late delivery",
              "will late delivery go up next month", "where is late delivery concentrated"):  # fmt: skip
        a = answer(understand(q, VOCAB), ctx)
        assert "another department" in a["answer"], q
    # company KPIs and review text need their own permissions
    assert "not available" in answer(understand("what is the average rating", VOCAB), ctx)["answer"]
    assert "permission" in answer(understand("what are customers saying about slow refund", VOCAB), ctx)["answer"]
