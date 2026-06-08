import argparse
from datetime import datetime

from data.fetcher import (
    detect_market, get_stock_name, get_stock_price,
    get_institutional_investors, get_margin_short_sale,
    get_cn_northbound_flow, get_cn_margin,
)
from analysis.indicators import compute_indicators, get_all_signals, get_latest_indicators
from analysis.institutional import (
    analyze_institutional, analyze_margin,
    analyze_cn_northbound, analyze_cn_margin,
)
from analysis.scorer import compute_final_score
from ui.report import print_report, print_error, print_info
from ui.chart import plot_price_chart

MARKET_LABELS = {"TW": "台股", "SH": "滬股", "SZ": "深股"}


def analyze_stock(stock_id, market="auto", days=120, show_chart=True):
    if market == "auto":
        market, clean_id = detect_market(stock_id)
    else:
        market = market.upper()
        clean_id = stock_id

    market_label = MARKET_LABELS.get(market, market)
    print_info(f"🔍 正在查詢 {market_label} {clean_id} ...")

    stock_name = get_stock_name(clean_id, market)
    print_info(f"📄 股票名稱: {stock_name}")

    print_info(f"📈 抓取股價資料 ({days}天)...")
    price_df = get_stock_price(clean_id, market, days=days)
    if price_df.empty:
        print_error(f"無法取得 {clean_id} 的股價資料")
        return

    print_info(f"📐 計算技術指標...")
    df = compute_indicators(price_df)
    if df.empty or len(df) < 20:
        print_error("資料不足 (需要至少20筆交易日資料)")
        return

    tech_signals = get_all_signals(df)
    indicators = get_latest_indicators(df)

    inst_df = None
    inst_votes = {}
    inst_summary = {}
    margin_summary = {}
    margin_votes = {}

    if market == "TW":
        print_info(f"🏦 抓取法人籌碼資料...")
        inst_df = get_institutional_investors(clean_id, days=10)
        inst_votes, inst_summary = analyze_institutional(inst_df)

        print_info(f"💰 抓取融資融券資料...")
        margin_df = get_margin_short_sale(clean_id, days=5)
        margin_votes, margin_summary = analyze_margin(margin_df)
    else:
        print_info(f"🏦 抓取北向資金資料...")
        nb_df = get_cn_northbound_flow(clean_id, days=60)
        inst_votes, inst_summary = analyze_cn_northbound(nb_df)

        print_info(f"💰 抓取融資融券資料...")
        cn_margin_df = get_cn_margin(stock_id)
        margin_votes, margin_summary = analyze_cn_margin(cn_margin_df)

    print_info(f"⚖️ 計算綜合評分...")
    score_result = compute_final_score(tech_signals, inst_votes, margin_votes)

    chart_str = None
    if show_chart:
        chart_str = plot_price_chart(df)

    print_report(
        stock_name=stock_name,
        stock_id=clean_id,
        market_label=market_label,
        df=df,
        indicators=indicators,
        inst_df=inst_df,
        inst_summary=inst_summary,
        margin_summary=margin_summary,
        score_result=score_result,
        chart_str=chart_str,
    )


def main():
    parser = argparse.ArgumentParser(
        description="StockAnalyzer - 台股/陸股分析工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
範例:
  python main.py 2330              # 台積電 (台股)
  python main.py 600519            # 貴州茅臺 (滬股, 自動判斷)
  python main.py 000858            # 五糧液   (深股, 自動判斷)
  python main.py 600519 -m sh      # 顯式指定滬股
  python main.py 300750 -d 180     # 寧德時代 180天
  python main.py 2330 --no-chart   # 不顯示圖表
        """,
    )
    parser.add_argument("stock", nargs="?", help="股票代號 (如 2330 / 600519 / 000858)")
    parser.add_argument(
        "-m", "--market", default="auto",
        choices=["auto", "tw", "sh", "sz"],
        help="市場 (auto自動判斷, tw台股, sh滬股, sz深股)",
    )
    parser.add_argument("-d", "--days", type=int, default=120, help="分析天數 (預設: 120)")
    parser.add_argument("--no-chart", action="store_true", help="不顯示股價圖")

    args = parser.parse_args()

    if not args.stock:
        parser.print_help()
        print()
        print_info("請提供股票代號，例如: python main.py 2330")
        return

    analyze_stock(
        stock_id=args.stock,
        market=args.market,
        days=args.days,
        show_chart=not args.no_chart,
    )


if __name__ == "__main__":
    main()
