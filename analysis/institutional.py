import pandas as pd
import numpy as np


def analyze_institutional(df):
    if df.empty:
        return {}, {}

    labels = {
        "foreign_net": "外資",
        "sit_net": "投信",
        "dealer_self_net": "自營(自行)",
        "dealer_hedge_net": "自營(避險)",
        "total_net": "三大法人合計",
    }

    summary = {}
    votes = {}

    for col, label in labels.items():
        if col not in df.columns:
            continue
        val = df.iloc[-1].get(col, 0) if not df.empty else 0
        if pd.isna(val):
            continue
        values = df[col].values
        if len(values) >= 5:
            recent = values[-5:]
            tot = sum(recent)
            trend = "買超" if tot > 0 else ("賣超" if tot < 0 else "持平")
            strength = "強" if abs(tot) > 10000 else ("中" if abs(tot) > 3000 else "弱")
        else:
            trend = "資料不足"
            strength = ""

        summary[col] = {
            "label": label,
            "latest": int(val) if pd.notna(val) else 0,
            "trend": trend,
            "strength": strength,
        }

        if col == "foreign_net":
            if val > 3000:
                votes[col] = (1, f"外資買超 {int(val):+,} 張")
            elif val < -3000:
                votes[col] = (-1, f"外資賣超 {int(val):+,} 張")
        elif col == "sit_net":
            if val > 1000:
                votes[col] = (1, f"投信買超 {int(val):+,} 張")
            elif val < -1000:
                votes[col] = (-1, f"投信賣超 {int(val):+,} 張")
        elif col == "total_net":
            if val > 5000:
                votes[col] = (1, f"三大法人買超 {int(val):+,} 張")
            elif val < -5000:
                votes[col] = (-1, f"三大法人賣超 {int(val):+,} 張")

    if len(df) >= 3:
        for col, name, threshold in [
            ("foreign_net", "外資", 8000),
            ("sit_net", "投信", 3000),
        ]:
            if col not in df.columns:
                continue
            recent_sum = df[col].iloc[-3:].sum()
            if pd.isna(recent_sum):
                continue
            key = f"{col}_3d"
            if recent_sum > threshold:
                votes[key] = (1, f"{name}近3日買超 {int(recent_sum):+,} 張")
            elif recent_sum < -threshold:
                votes[key] = (-1, f"{name}近3日賣超 {int(recent_sum):+,} 張")

    conseq_analysis = _analyze_consecutive(df)
    if conseq_analysis:
        for name, col, count, is_buy in conseq_analysis:
            key = f"{col}_consec"
            if is_buy:
                votes[key] = (1, f"{name}連{count}日買超")
            else:
                votes[key] = (-1, f"{name}連{count}日賣超")

    return votes, summary


def _analyze_consecutive(df):
    results = []
    for col, name in [
        ("foreign_net", "外資"),
        ("sit_net", "投信"),
        ("total_net", "三大法人"),
    ]:
        if col not in df.columns or len(df) < 3:
            continue
        values = df[col].values[-10:]
        if len(values) == 0:
            continue

        count = 0
        last_nonzero = 0
        for v in reversed(values):
            if pd.isna(v):
                break
            if v > 0:
                if last_nonzero >= 0:
                    count += 1
                    last_nonzero = 1
                else:
                    break
            elif v < 0:
                if last_nonzero <= 0:
                    count += 1
                    last_nonzero = -1
                else:
                    break
            else:
                break

        if count >= 3:
            results.append((name, col, count, last_nonzero > 0))

    return results


def analyze_margin(df):
    if df.empty or len(df) < 2:
        return {}, {}

    summary = {}
    votes = {}

    if "margin_balance" in df.columns:
        cur = df.iloc[-1].get("margin_balance", 0)
        prv = df.iloc[-2].get("margin_balance", 0) if len(df) >= 2 else cur
        change = cur - prv if (pd.notna(cur) and pd.notna(prv)) else 0
        summary["融資餘額"] = {
            "value": int(cur) if pd.notna(cur) else 0,
            "change": int(change) if pd.notna(change) else 0,
        }

    if "short_balance" in df.columns:
        cur = df.iloc[-1].get("short_balance", 0)
        prv = df.iloc[-2].get("short_balance", 0) if len(df) >= 2 else cur
        change = cur - prv if (pd.notna(cur) and pd.notna(prv)) else 0
        summary["融券餘額"] = {
            "value": int(cur) if pd.notna(cur) else 0,
            "change": int(change) if pd.notna(change) else 0,
        }

    margin_change = summary.get("融資餘額", {}).get("change", 0)
    short_change = summary.get("融券餘額", {}).get("change", 0)

    if margin_change > 0 and short_change > 0:
        votes["margin"] = (-1, "資增券增 (多空分歧)")
    elif margin_change < 0 and short_change < 0:
        votes["margin"] = (1, "資減券減 (籌碼沉澱)")
    elif margin_change > 0 and short_change < 0:
        votes["margin"] = (-0.5, "資增券減 (散戶偏多)")
    elif margin_change < 0 and short_change > 0:
        votes["margin"] = (0.5, "資減券增 (散戶偏空, 可能軋空)")

    return votes, summary


def analyze_cn_northbound(df):
    if df.empty or len(df) < 2:
        return {}, {}

    summary = {}
    votes = {}

    val = df.iloc[-1].get("change_shares", 0)
    prv = df.iloc[-2].get("change_shares", 0) if len(df) >= 2 else val

    if pd.notna(val):
        change_label = "增持" if val > 0 else "減持"
        summary["northbound"] = {
            "label": "北向資金",
            "change_shares": int(val),
            "trend": change_label,
        }

    if pd.notna(val) and val > 0:
        votes["northbound"] = (1, f"北向資金增持 {int(val):+,} 股")
    elif pd.notna(val) and val < 0:
        votes["northbound"] = (-1, f"北向資金減持 {int(val):+,} 股")

    if len(df) >= 3:
        recent = df["change_shares"].iloc[-3:].sum()
        if pd.notna(recent):
            if recent > 0:
                votes["northbound_3d"] = (1, f"北向資金近3日增持 {int(recent):+,} 股")
            elif recent < 0:
                votes["northbound_3d"] = (-1, f"北向資金近3日減持 {int(recent):+,} 股")

    conseq = _analyze_cn_consecutive(df)
    if conseq:
        name, count, is_buy = conseq
        if is_buy:
            votes["northbound_consec"] = (1, f"北向資金連{count}日增持")
        else:
            votes["northbound_consec"] = (-1, f"北向資金連{count}日減持")

    return votes, summary


def _analyze_cn_consecutive(df):
    values = df["change_shares"].values[-10:]
    if len(values) == 0:
        return None

    count = 0
    last_nonzero = 0
    for v in reversed(values):
        if pd.isna(v):
            break
        if v > 0:
            if last_nonzero >= 0:
                count += 1
                last_nonzero = 1
            else:
                break
        elif v < 0:
            if last_nonzero <= 0:
                count += 1
                last_nonzero = -1
            else:
                break
        else:
            break

    if count >= 3:
        return ("北向資金", count, last_nonzero > 0)
    return None


def analyze_cn_margin(df):
    if df.empty or len(df) < 2:
        return {}, {}

    summary = {}
    votes = {}

    if "融资余额" in df.columns:
        cur = float(df.iloc[-1].get("融资余额", 0))
        prv = float(df.iloc[-2].get("融资余额", 0)) if len(df) >= 2 else cur
        change = cur - prv
        summary["融資餘額"] = {
            "value": int(cur),
            "change": int(change),
        }

    if "融券余量" in df.columns:
        cur = float(df.iloc[-1].get("融券余量", 0))
        prv = float(df.iloc[-2].get("融券余量", 0)) if len(df) >= 2 else cur
        change = cur - prv
        summary["融券餘額"] = {
            "value": int(cur),
            "change": int(change),
        }

    margin_change = summary.get("融資餘額", {}).get("change", 0)
    short_change = summary.get("融券餘額", {}).get("change", 0)

    if margin_change > 0 and short_change > 0:
        votes["margin"] = (-1, "融資融券同步增加 (多空分歧)")
    elif margin_change < 0 and short_change < 0:
        votes["margin"] = (1, "融資融券同步減少 (籌碼沉澱)")
    elif margin_change > 0 and short_change < 0:
        votes["margin"] = (-0.5, "融資增+融券減 (散戶偏多)")
    elif margin_change < 0 and short_change > 0:
        votes["margin"] = (0.5, "融資減+融券增 (散戶偏空)")

    return votes, summary
