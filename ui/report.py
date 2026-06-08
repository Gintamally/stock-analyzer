from rich.console import Console, Group
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich import box
from analysis.scorer import get_recommendation

console = Console()


def colorize_change(val, format_str="{:+,.0f}"):
    if val > 0:
        return f"[green]{format_str.format(val)}[/green]"
    elif val < 0:
        return f"[red]{format_str.format(val)}[/red]"
    return f"[white]{format_str.format(val)}[/white]"


def get_rec_style(recommendation):
    if "強力買進" in recommendation:
        return f"[bold bright_green]{recommendation}[/bold bright_green]"
    elif "買進" in recommendation:
        return f"[bold green]{recommendation}[/bold green]"
    elif "賣出" in recommendation:
        return f"[bold red]{recommendation}[/bold red]"
    return f"[bold yellow]{recommendation}[/bold yellow]"


INST_LABEL_MAP = {
    "foreign_net": "外資",
    "sit_net": "投信",
    "dealer_self_net": "自營(自行)",
    "dealer_hedge_net": "自營(避險)",
    "total_net": "合計",
}


def build_header(stock_name, stock_id, close, change, change_pct):
    change_str = colorize_change(change, "{:+,.2f}")
    pct_str = colorize_change(change_pct, "{:+.2f}%")
    header = Panel(
        f"[bold]{stock_name} ({stock_id})[/bold]  "
        f"[dim]|[/dim]  收盤: [bold cyan]{close:.2f}[/bold cyan]  "
        f"[dim]|[/dim]  {change_str} ({pct_str})",
        box=box.HEAVY,
        border_style="bright_blue",
        padding=(0, 2),
    )
    return header


def build_score_panel(result):
    total = result["total"]
    buy_n = result["buy_count"]
    sell_n = result["sell_count"]
    neutral_n = result["neutral_count"]
    rec, _ = get_recommendation(total)

    def _make_line(texts):
        line = Text("  ")
        for t in texts:
            line.append(t)
        return line

    parts = []
    parts.append(
        _make_line([
            Text("✅ 看多: ", style="bold"),
            Text(f"{buy_n} 個    ", style="bold green"),
            Text("❌ 看空: ", style="bold"),
            Text(f"{sell_n} 個    ", style="bold red"),
            Text("⚪ 中立: ", style="bold"),
            Text(f"{neutral_n} 個", style="bold white"),
        ])
    )
    parts.append(Text("  " + "─" * 48))

    for v in result["votes"]:
        cat, label, q, desc, icon = v
        icon_char = "▲" if q > 0 else "▼"
        icon_style = "bold green" if q > 0 else "bold red"
        parts.append(
            _make_line([
                Text(icon_char, style=icon_style),
                Text(f" {desc}"),
            ])
        )

    parts.append(Text("  " + "─" * 48))

    total_str = f"{total:+.1f}"
    total_style = "green" if total > 0 else ("red" if total < 0 else "white")
    if "強力買進" in rec:
        rec_style = "bold bright_green"
    elif "買進" in rec:
        rec_style = "bold green"
    elif "賣出" in rec:
        rec_style = "bold red"
    else:
        rec_style = "bold yellow"
    parts.append(
        _make_line([
            Text("合計: ", style="bold"),
            Text(total_str, style=total_style),
            Text("  ▶  建議: ", style="bold"),
            Text(rec, style=rec_style),
        ])
    )

    return Panel(Group(*parts), box=box.HEAVY, border_style="bright_blue", title="📋 綜合分析")



def build_tech_table(indicators):
    table = Table(title="📊 技術指標數值", box=box.ROUNDED, header_style="bold cyan")
    table.add_column("指標", style="cyan")
    table.add_column("數值", justify="right")

    show_fields = [
        ("MA5", "MA5"), ("MA10", "MA10"), ("MA20", "MA20"), ("MA60", "MA60"),
        ("RSI(14)", "RSI(14)"),
        ("MACD", "MACD"), ("MACD訊號", "MACD訊號"), ("MACD柱", "MACD柱"),
        ("K值", "K值"), ("D值", "D值"),
        ("布林中軌", "布林中軌"), ("布林上軌", "布林上軌"), ("布林下軌", "布林下軌"),
        ("乖離率(20)", "乖離率(20)"),
        ("ADX", "ADX"), ("+DI", "+DI"), ("-DI", "-DI"),
    ]

    for label, key in show_fields:
        val = indicators.get(key, "-")
        if val != "-":
            val_str = f"{val:,.2f}" if isinstance(val, (int, float)) else str(val)
        else:
            val_str = "-"
        table.add_row(label, val_str)

    return table


def build_inst_table(inst_df, summary):
    if inst_df.empty:
        return Panel("[yellow]無法人籌碼資料[/yellow]", box=box.ROUNDED)

    cols = []
    table = Table(title="🏦 三大法人買賣超 (近5日)", box=box.ROUNDED, header_style="bold yellow")
    table.add_column("日期", style="yellow")

    for col, label in INST_LABEL_MAP.items():
        if col in inst_df.columns:
            cols.append((col, label))
            table.add_column(label, justify="right")

    recent = inst_df.tail(5)
    for _, row in recent.iterrows():
        vals = [
            row["date"].strftime("%m/%d") if hasattr(row["date"], "strftime") else str(row["date"])
        ]
        for col, _ in cols:
            v = row.get(col, 0)
            vals.append(colorize_change(int(v), "{:+,}"))
        table.add_row(*vals)

    footer = Table.grid(padding=(0, 2))
    footer.add_column()
    for col, s in summary.items():
        label = s.get("label", col)
        trend = s.get("trend", "")
        strength = s.get("strength", "")
        detail = (
            f"[bold]{label}:[/bold] "
            f"今日 {colorize_change(int(s['latest']), '{:+,}')} 張"
            f"{' | 近5日 ' + trend + strength if trend else ''}"
        )
        footer.add_row(detail)

    return Group(table, Panel(footer, box=box.SIMPLE, border_style="dim white"))


def build_margin_table(margin_summary):
    if not margin_summary:
        return Panel("[yellow]無融資融券資料[/yellow]", box=box.ROUNDED)

    table = Table(title="💰 融資融券", box=box.ROUNDED, header_style="bold magenta")
    table.add_column("項目", style="magenta")
    table.add_column("餘額", justify="right")
    table.add_column("增減", justify="right")

    for label, info in margin_summary.items():
        change = info.get("change", 0)
        table.add_row(
            label,
            f"{info['value']:,}",
            colorize_change(change, "{:+,}"),
        )

    return table


def print_report(
    stock_name, stock_id, df, indicators,
    inst_df, inst_summary, margin_summary,
    score_result, chart_str=None, market_label=None,
):
    latest = df.iloc[-1]
    close = latest["close"]
    prev_close = df.iloc[-2]["close"] if len(df) >= 2 else close
    change = close - prev_close
    change_pct = (change / prev_close * 100) if prev_close != 0 else 0

    console.print()
    console.print(build_header(stock_name, stock_id, close, change, change_pct))

    if chart_str:
        console.print(Panel(chart_str, box=box.SIMPLE, border_style="dim white"))

    console.print(build_score_panel(score_result))
    console.print(build_tech_table(indicators))
    console.print(build_inst_table(inst_df, inst_summary))
    console.print(build_margin_table(margin_summary))

    console.print()


def print_error(msg):
    console.print(f"[red]❌ {msg}[/red]")


def print_info(msg):
    console.print(f"[dim]{msg}[/dim]")
