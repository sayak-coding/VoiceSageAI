"""Turn a question into a Plan (intent plus the things it names). Pure functions, no database."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
WEAK = {"average", "general", "overall", "strong", "view", "problem", "issue"}  # too common to identify a theme
STOP = set(
    "a an the of to in on for and or is are was were be do does did we our us it its this that what which how my me about any with at by from".split()
)

# a few everyday words for themes whose names are not what people say (others match by their own label words)
SYNONYMS = {
    "delivery_delay": "late delay delayed slow shipping arrive eta courier",
    "damaged_packaging": "damaged broken crushed torn leaking packaging",
    "wrong_item": "wrong incorrect different mixup",
    "poor_quality": "defective faulty cheap flimsy quality",
    "refund_delay": "refund money back reimbursement",
    "return_pickup_issue": "return pickup",
    "payment_failure": "payment failed declined upi transaction",
    "double_charge": "twice duplicate overcharged double",
    "hidden_charges": "hidden extra fee fees surcharge",
    "app_crash": "crash crashes freezing hangs bug app",
    "checkout_bug": "checkout coupon promo code",
    "unresponsive_support": "support unresponsive ignored waiting helpline",
    "rude_support": "rude agent behaviour unhelpful",
    "fast_delivery": "quick fast prompt early",
    "size_fit": "size fit fitting small large tight",
    "stale_expired": "stale expired rotten spoiled",
}
KPI_WORDS = {
    "avg_rating": "rating ratings stars",
    "csat": "csat satisfaction",
    "nps_proxy": "nps promoter recommend",
    "repeat_purchase_90d": "repeat repurchase retention loyalty returning",
    "avg_resolution_hours": "resolution resolve resolved turnaround",
    "reopen_rate": "reopen reopened reopening",
    "on_time_delivery": "ontime punctual",
    "return_rate": "returns returned",
    "negative_sentiment_rate": "negativity unhappy",
    "net_revenue": "revenue sales turnover",
}
DIM_WORDS = {
    "region": "region zone area",
    "channel": "channel",
    "category": "category categories product",
    "courier": "courier carrier",
    "payment_method": "payment",
}

# (intent, pattern, weight): the intent with the highest total weight wins
RULES = [
    (
        "impact",
        r"\bdid (the |our |that )?(fix|fixing|fixed|it|that|this|\w+ing)\b.{0,30}\b(work|help|improve)|\bhas (it|this|that|\w+( \w+)?) (improved|got better|gotten better)\b.{0,20}\b(since|after)|\bafter (we|the) (fix|fixed|resolved|resolve|changed)|\bwas the fix\b|\bfix(es)? (work|worked|effective)|\bdid .* work\b|\bsince (we |the )?(fix|fixed|resolved)|\bimpact of (the |our )?(fix|change)|\bhave (our |the )?fixes\b",
        5,
    ),
    (
        "whatif",
        r"\bwhat if\b|\bif we (fix|solve|reduce|resolve|improve|cut)|\bfix(ing)? (half|all|\d+ ?%)|\bworth (it|fixing)|\b(save|recover|gain|win back)\b|\broi\b|\bbreak ?even\b",
        3,
    ),
    (
        "forecast",
        r"\bforecast|\bpredict|\bproject(ed|ion)?\b|\bnext (week|weeks|month|months)\b|\bcoming\b|\bupcoming\b|\bwill (it|this|that|\w+) (rise|increase|grow|surge|spike|go up|worsen)|\bexpect(ed)?\b|\bsurge (coming|ahead)\b|\bearly warning\b",
        3,
    ),
    (
        "causal",
        r"\b(cause|causes|causing|affect|impact|hurt|hurts|drive|drives)\b.{0,40}\b(repeat|churn|retention|loyal\w*|come back|buy again|reorder)|\bchurn\b|\bdoes .* really\b|\bproof\b|\bgenuinely\b|\bcausal\b",
        4,
    ),
    (
        "rootcause",
        r"\bwhy\b|\broot cause|\bwhere (is|are|does|do)\b.{0,40}\b(come|coming|concentrat|happen|from|worst)|\bwhich (courier|city|region|state|channel|category|brand|payment\w*)|\bwho is (responsible|causing)|\bdrill|\bwhat is behind\b|\bconcentrat",
        3,
    ),
    (
        "quotes",
        r"\bwhat (are|do) (customers|people|users|buyers) (say|saying|write|writing|complain\w*|think)|\breviews?\b|\bquotes?\b|\bexamples?\b|\bverbatims?\b|\bin their own words\b|\bcomments?\b|\bshow me .*(feedback|complaints)",
        4,
    ),
    (
        "alerts",
        r"\balerts?\b|\bsurg(e|es|ing)\b|\bspik(e|es|ing)\b|\bemerging\b|\bunusual\b|\babnormal\b|\bsudden(ly)?\b|\bnew problems?\b|\bflaring\b",
        3,
    ),
    (
        "priority",
        r"\bfix first\b|\btop \d+\b|\btop priorit|\bpriorit|\bbiggest (problem|issue)|\bmost (important|urgent|serious)|\bworst\b|\bwhat should we (fix|do|focus|tackle)|\bfocus on\b|\bwhere (do|should) we start",
        3,
    ),
    (
        "risk",
        r"\brevenue at risk\b|\bat risk\b|\bexposed\b|\bhow much .*(lose|losing|cost|costing)|\blos(e|ing|s)\b|\bcost(s|ing)?\b|\brupees?\b|\binr\b|₹|\bmoney\b",
        2,
    ),
    (
        "kpi",
        r"\brating|\bcsat\b|\bnps\b|\brepeat\b|\bresolution\b|\breopen|\bon.?time\b|\breturn rate\b|\bnet revenue\b|\bsales\b|\bkpi",
        2,
    ),
    (
        "sentiment",
        r"\bsentiment\b|\bfeel(s|ing)?\b|\bopinion\b|\bhappy\b|\bunhappy\b|\bsatisfied\b|\bpositive\b|\bnegative\b|\bmood\b",
        2,
    ),
    (
        "theme_share",
        r"\bhow (many|often|much)\b|\bshare\b|\bpercent(age)?\b|\bmention(s|ed)?\b|\btalk(s|ing)? about\b|\bcomplain\w*\b|\bvolume\b",
        1,
    ),
    (
        "trend",
        r"\btrend|\bover time\b|\bchang(e|ed|ing)\b|\bcompared?\b|\bvs\b|\bimprov(e|ed|ing)\b|\bwors(e|en|ening)\b|\bgetting (better|worse)\b|\bgrowing\b|\bfalling\b",
        2,
    ),
]
SUGGESTIONS = [
    "What should we fix first?",
    "How much revenue is at risk from late delivery?",
    "What if we fix half of late delivery?",
    "Is anything surging right now?",
    "Where is late delivery concentrated?",
    "Does a slow refund really hurt repeat purchases?",
    "What are customers saying about damaged packaging?",
    "What is the average rating this month?",
]


def stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def tokens(text: str) -> list[str]:
    return [stem(t) for t in re.findall(r"[a-z0-9₹%]+", text.lower()) if t not in STOP]


@dataclass
class Vocab:
    themes: dict[str, dict]  # key -> {label, issue_category, polarity}
    kpis: dict[str, str]  # key -> label
    members: dict[str, list[str]] = field(default_factory=dict)  # dimension -> values (region, channel, category)


@dataclass
class Plan:
    question: str
    intent: str = "none"
    theme: str | None = None
    themes: list[str] = field(default_factory=list)
    kpi: str | None = None
    filters: dict[str, str] = field(default_factory=dict)
    dimension: str | None = None  # for "which courier/city ..." questions
    months: int | None = None
    fix: float | None = None
    n: int = 3
    polarity: str | None = None
    notes: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)


def _theme_scores(q_tokens: set[str], q_text: str, vocab: Vocab) -> list[tuple[float, str]]:
    # document frequency of each word across theme descriptions, so "delivery" (shared) counts less than "refund"
    df: dict[str, int] = {}
    docs: dict[str, set[str]] = {}
    for k, t in vocab.themes.items():
        words = (set(tokens(t["label"] + " " + k.replace("_", " "))) | set(tokens(SYNONYMS.get(k, "")))) - {
            stem(w) for w in WEAK
        }
        docs[k] = words
        for w in words:
            df[w] = df.get(w, 0) + 1
    out = []
    for k, t in vocab.themes.items():
        if t["label"].lower() in q_text:
            out.append((10.0, k))
            continue
        s = sum(1.0 / df[w] ** 0.5 for w in docs[k] & q_tokens)
        label_words = set(tokens(t["label"]))
        if label_words and label_words <= q_tokens:
            s += 1.5
        if s:
            out.append((s, k))
    return sorted(out, reverse=True)


def _window(q: str) -> tuple[int | None, list[str]]:
    m = re.search(r"\blast (\d+) (day|days|week|weeks|month|months|quarter|quarters|year)", q)
    if m:
        n, u = int(m.group(1)), m.group(2)
        return (
            max(1, round(n / 4.3))
            if u.startswith("week")
            else max(1, round(n / 30))
            if u.startswith("day")
            else n * 3
            if u.startswith("quarter")
            else n * 12
            if u.startswith("year")
            else n
        ), []
    if re.search(r"\blast quarter\b|\bpast quarter\b", q):
        return 3, []
    if re.search(
        r"\blast (month|30 days)\b|\bthis month\b|\bcurrent month\b|\blatest\b|\brecent(ly)?\b|\bnow\b|\bright now\b|\btoday\b",
        q,
    ):
        return 1, []
    if re.search(r"\blast year\b|\bpast year\b|\bthis year\b", q):
        return 12, []
    return None, []


def understand(question: str, vocab: Vocab) -> Plan:
    q = " ".join(question.lower().split())[:300]
    plan = Plan(question=question.strip()[:300])
    qt = set(tokens(q))
    ranked = _theme_scores(qt, q, vocab)
    if ranked:
        best = ranked[0][0]
        if best >= 0.45:
            plan.themes = [k for s, k in ranked if s >= 0.6 * best][:3]
            plan.theme = plan.themes[0]
    # KPI: by words, or by (fuzzy) label
    kscore = []
    for k, label in vocab.kpis.items():
        words = set(tokens(label + " " + k.replace("_", " "))) | set(tokens(KPI_WORDS.get(k, "")))
        hit = words & qt
        syn = set(tokens(KPI_WORDS.get(k, ""))) & qt
        own = set(tokens(label + " " + k.replace("_", " ")))
        if syn or (own and len(own & qt) / len(own) >= 0.5):
            kscore.append((len(hit) / (len(words) ** 0.5 or 1), k))
    if kscore:
        plan.kpi = max(kscore)[1]
    # filters (region / channel / category values named in the question)
    theme_words = set()
    for k in plan.themes[:1]:
        theme_words = set(tokens(vocab.themes[k]["label"] + " " + SYNONYMS.get(k, "")))
    for dim, vals in vocab.members.items():
        for v in vals:
            if stem(v.lower()) in theme_words:
                continue  # "app" in "app crash" names the problem, not the channel
            if re.search(rf"\b{re.escape(v.lower())}\b", q):
                plan.filters[dim] = v
                break
    for dim, words in DIM_WORDS.items():
        if re.search(r"\b(which|what|who)\b.{0,12}\b(" + "|".join(words.split()) + r")\b", q) or re.search(
            r"\bby (" + "|".join(words.split()) + r")\b", q
        ):
            plan.dimension = dim
    plan.months, _ = _window(q)
    m = re.search(r"\b(\d{1,3}) ?%", q)
    if m:
        plan.fix = min(1.0, int(m.group(1)) / 100)
    elif re.search(r"\bhalf\b", q):
        plan.fix = 0.5
    elif re.search(r"\b(all|fully|completely|entirely|every)\b", q):
        plan.fix = 1.0
    elif re.search(r"\bquarter of\b", q):
        plan.fix = 0.25
    m = re.search(r"\btop (\d{1,2})\b", q)
    if m:
        plan.n = max(1, min(10, int(m.group(1))))
    if re.search(r"\b(positive|good|praise|liked|love)\b", q) and not plan.theme:
        plan.polarity = "positive"
    elif re.search(r"\b(negative|bad|complain\w*|problems?|issues?)\b", q):
        plan.polarity = "negative"

    scores: dict[str, int] = {}
    for intent, pat, w in RULES:
        if re.search(pat, q):
            scores[intent] = scores.get(intent, 0) + w
    # context nudges
    if plan.kpi and not plan.theme and "risk" not in scores:
        scores["kpi"] = scores.get("kpi", 0) + 2
    if plan.kpi and plan.kpi == "repeat_purchase_90d" and "causal" in scores:
        scores["causal"] += 1
    if plan.theme and not scores:
        scores["theme_summary"] = 1
    if plan.theme is None and set(scores) <= {"theme_share", "trend"} and not plan.kpi:
        scores = {}
    if plan.dimension and "rootcause" not in scores and plan.theme:
        scores["rootcause"] = 3
    if scores:
        # rank by weight; ties go to the more specific (earlier) rule
        order = [r[0] for r in RULES]
        plan.intent = sorted(scores, key=lambda i: (-scores[i], order.index(i) if i in order else 99))[0]
    plan.suggestions = SUGGESTIONS[:5]
    return plan
