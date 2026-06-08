import plotext as plt
import numpy as np


def plot_price_chart(df, width=60, height=15):
    if df.empty or len(df) < 5:
        return ""

    prices = df["close"].values
    dates = df["date"].dt.strftime("%m/%d").values

    if len(prices) > width:
        step = max(1, len(prices) // width)
        plot_prices = prices[::step]
        plot_labels = dates[::step]
    else:
        plot_prices = prices
        plot_labels = dates

    plt.clear_figure()
    plt.plot(plot_prices, label="收盤價", color="bright-cyan")
    plt.title("股價走勢圖")
    plt.xlabel("日期")
    plt.ylabel("價格")

    y_min = min(plot_prices) * 0.98
    y_max = max(plot_prices) * 1.02
    plt.ylim(y_min, y_max)

    num_ticks = min(8, len(plot_labels))
    step = max(1, len(plot_labels) // num_ticks)
    tick_positions = list(range(0, len(plot_prices), step))
    tick_labels = [plot_labels[i] for i in tick_positions]
    if tick_positions:
        plt.xticks(tick_positions, tick_labels)

    plt.plot_size(width, height)
    return plt.build()


def plot_volume_chart(df, width=60, height=8):
    if df.empty or "Volume" not in df.columns:
        return ""

    volumes = df["Volume"].values
    if len(volumes) < 2:
        return ""

    if len(volumes) > width:
        step = max(1, len(volumes) // width)
        volumes = volumes[::step]

    plt.clear_figure()
    plt.bar(range(len(volumes)), volumes / 1_000_000, color="bright-blue", label="成交量(百萬)")
    plt.title("成交量")
    plt.plot_size(width, height)
    return plt.build()
