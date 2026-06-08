from flask import Flask, render_template, request, jsonify

from data.fetcher import detect_market, get_stock_name, get_stock_price, get_institutional_investors, get_margin_short_sale, get_cn_northbound_flow, get_cn_margin
from analysis.indicators import compute_indicators, get_all_signals, get_latest_indicators
from analysis.institutional import analyze_institutional, analyze_margin, analyze_cn_northbound, analyze_cn_margin
from analysis.scorer import compute_final_score, get_recommendation

app = Flask(__name__)

MARKET_LABELS = {"TW": "台股", "SH": "滬股", "SZ": "深股"}


def run_analysis(stock_id, market="auto", days=120):
    if market == "auto":
        market, clean_id = detect_market(stock_id)
    else:
        market = market.upper()
        clean_id = stock_id

    market_label = MARKET_LABELS.get(market, market)

    result = {"stock_id": clean_id, "market": market, "market_label": market_label, "error": None}

    try:
        stock_name = get_stock_name(clean_id, market)
        result["stock_name"] = stock_name
    except Exception as e:
        result["error"] = f"無法取得股票名稱: {e}"
        return result

    price_df = get_stock_price(clean_id, market, days=days)
    if price_df.empty:
        result["error"] = f"無法取得 {clean_id} 的股價資料"
        return result

    df = compute_indicators(price_df)
    if df.empty or len(df) < 20:
        result["error"] = "資料不足 (需要至少20筆交易日資料)"
        return result

    tech_signals = get_all_signals(df)
    indicators = get_latest_indicators(df)

    inst_df = None
    inst_votes = {}
    inst_summary = {}
    margin_votes = {}
    margin_summary = {}

    if market == "TW":
        inst_df = get_institutional_investors(clean_id, days=10)
        inst_votes, inst_summary = analyze_institutional(inst_df)

        margin_df = get_margin_short_sale(clean_id, days=5)
        margin_votes, margin_summary = analyze_margin(margin_df)
    else:
        nb_df = get_cn_northbound_flow(clean_id, days=60)
        inst_votes, inst_summary = analyze_cn_northbound(nb_df)

        cn_margin_df = get_cn_margin(stock_id)
        margin_votes, margin_summary = analyze_cn_margin(cn_margin_df)

    score_result = compute_final_score(tech_signals, inst_votes, margin_votes)

    latest = df.iloc[-1]
    prev_close = df.iloc[-2]["close"] if len(df) >= 2 else latest["close"]
    change = latest["close"] - prev_close
    change_pct = (change / prev_close * 100) if prev_close != 0 else 0

    rec, rec_en = get_recommendation(score_result["total"])

    if inst_df is not None and not inst_df.empty:
        inst_records = inst_df.copy()
        inst_records["date"] = inst_records["date"].dt.strftime("%m/%d")
        inst_records = inst_records.to_dict("records")
    else:
        inst_records = []

    clean_votes = []
    for v in score_result.get("votes", []):
        cat, label, score, reason, icon = v
        clean_icon = "▲" if score > 0 else "▼"
        clean_votes.append((cat, label, score, reason, clean_icon))
    score_result["votes"] = clean_votes

    result.update(
        {
            "close": round(latest["close"], 2),
            "change": round(change, 2),
            "change_pct": round(change_pct, 2),
            "tech_signals": tech_signals,
            "indicators": indicators,
            "inst_df": inst_records,
            "inst_summary": inst_summary,
            "margin_summary": margin_summary,
            "score_result": score_result,
            "recommendation": rec,
            "dates": df["date"].dt.strftime("%m/%d").tolist(),
            "prices": [round(p, 2) for p in df["close"].tolist()],
        }
    )

    return result


LABEL_MAP = {
    "foreign_net": "外資",
    "sit_net": "投信",
    "dealer_self_net": "自營(自行)",
    "dealer_hedge_net": "自營(避險)",
    "total_net": "合計",
}

SIGNAL_KEY_LABEL = {
    "ma": "均線 (MA)",
    "macd": "MACD",
    "rsi": "RSI(14)",
    "kdj": "KDJ",
    "bb": "布林通道",
    "rsi_div": "RSI背離",
    "bias": "乖離率",
    "adx": "ADX趨勢",
    "volume": "量價關係",
}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    stock_id = request.form.get("stock_id", "").strip()
    market = request.form.get("market", "auto")
    if not stock_id:
        return render_template("index.html", error="請輸入股票代號")

    result = run_analysis(stock_id, market=market)
    return render_template("report.html", r=result, label_map=LABEL_MAP, signal_key_label=SIGNAL_KEY_LABEL)


@app.route("/api/analyze/<stock_id>")
def api_analyze(stock_id):
    market = request.args.get("market", "auto")
    result = run_analysis(stock_id, market=market)
    return jsonify(result)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5500, debug=False)
