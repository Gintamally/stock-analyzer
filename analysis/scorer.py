import math

TECH_KEYS = {
    "ma": "MA均線",
    "macd": "MACD",
    "rsi": "RSI",
    "kdj": "KDJ",
    "bb": "布林通道",
    "rsi_div": "RSI背離",
    "bias": "乖離率",
    "adx": "ADX趨勢",
    "volume": "量價關係",
}


def _quantize(score):
    if score >= 0.8:
        return 1
    elif score <= -0.8:
        return -1
    elif score > 0:
        return 0.5
    elif score < 0:
        return -0.5
    return 0


def _build_vote_list(score, reason, category, label):
    q = _quantize(score)
    if q == 0:
        return []
    icon = "[green]▲[/green]" if q > 0 else "[red]▼[/red]"
    return [(category, label, q, reason, icon)]


def build_tech_votes(tech_signals):
    votes = []
    for key, (score, reason) in tech_signals.items():
        label = TECH_KEYS.get(key, key)
        votes.extend(_build_vote_list(score, reason, "tech", label))
    return votes


def build_inst_votes(inst_votes):
    votes = []
    for key, (score, reason) in inst_votes.items():
        if score == 0:
            continue
        icon = "[green]▲[/green]" if score > 0 else "[red]▼[/red]"
        votes.append(("inst", key, score, reason, icon))
    return votes


def build_margin_votes(margin_votes):
    votes = []
    for key, (score, reason) in margin_votes.items():
        if score == 0:
            continue
        icon = "[green]▲[/green]" if score > 0 else "[red]▼[/red]"
        votes.append(("margin", key, score, reason, icon))
    return votes


def compute_final_score(tech_signals, inst_votes, margin_votes):
    all_votes = []
    all_votes.extend(build_tech_votes(tech_signals))
    all_votes.extend(build_inst_votes(inst_votes))
    all_votes.extend(build_margin_votes(margin_votes))

    total = sum(v[2] for v in all_votes)

    tech_votes = [v for v in all_votes if v[0] == "tech"]
    inst_votes_flat = [v for v in all_votes if v[0] == "inst"]
    margin_votes_flat = [v for v in all_votes if v[0] == "margin"]

    tech_score = sum(v[2] for v in tech_votes) if tech_votes else 0
    inst_score = sum(v[2] for v in inst_votes_flat) if inst_votes_flat else 0
    margin_score = sum(v[2] for v in margin_votes_flat) if margin_votes_flat else 0

    buy_count = sum(1 for v in all_votes if v[2] > 0)
    sell_count = sum(1 for v in all_votes if v[2] < 0)
    neutral_count = sum(
        1 for v in all_votes if v[2] == 0
    )

    result = {
        "total": round(total, 1),
        "tech_score": round(tech_score, 1),
        "inst_score": round(inst_score, 1),
        "margin_score": round(margin_score, 1),
        "buy_count": buy_count,
        "sell_count": sell_count,
        "neutral_count": neutral_count,
        "total_count": len(all_votes),
        "votes": all_votes,
    }

    return result


def get_recommendation(score):
    if score >= 6:
        return "強力買進", "Strong Buy"
    elif score >= 3:
        return "買進", "Buy"
    elif score >= -2:
        return "持有/觀望", "Hold"
    elif score >= -6:
        return "賣出", "Sell"
    else:
        return "強力賣出", "Strong Sell"
