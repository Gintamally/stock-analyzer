import pandas as pd
import numpy as np
from ta.trend import MACD, SMAIndicator, EMAIndicator, ADXIndicator
from ta.momentum import RSIIndicator, StochasticOscillator
from ta.volatility import BollingerBands


def compute_indicators(df):
    if df.empty or len(df) < 30:
        return df

    df = df.copy()
    close = df["close"]
    high = df["high"]
    low = df["low"]

    df["SMA_5"] = SMAIndicator(close=close, window=5).sma_indicator()
    df["SMA_10"] = SMAIndicator(close=close, window=10).sma_indicator()
    df["SMA_20"] = SMAIndicator(close=close, window=20).sma_indicator()
    df["SMA_60"] = SMAIndicator(close=close, window=60).sma_indicator()

    macd = MACD(close=close, window_slow=26, window_fast=12, window_sign=9)
    df["MACD_12_26_9"] = macd.macd()
    df["MACDs_12_26_9"] = macd.macd_signal()
    df["MACDh_12_26_9"] = macd.macd_diff()

    df["RSI_14"] = RSIIndicator(close=close, window=14).rsi()

    stoch = StochasticOscillator(high=high, low=low, close=close, window=14, smooth_window=3)
    df["STOCHk_14_3_3"] = stoch.stoch()
    df["STOCHd_14_3_3"] = stoch.stoch_signal()

    bb = BollingerBands(close=close, window=20, window_dev=2)
    df["BBU_20_2.0"] = bb.bollinger_hband()
    df["BBM_20_2.0"] = bb.bollinger_mavg()
    df["BBL_20_2.0"] = bb.bollinger_lband()

    adx = ADXIndicator(high=high, low=low, close=close, window=14)
    df["ADX_14"] = adx.adx()
    df["DMP_14"] = adx.adx_pos()
    df["DMN_14"] = adx.adx_neg()

    df["BIAS_20"] = (close - df["SMA_20"]) / df["SMA_20"] * 100

    df["MA_Volume"] = df["Volume"].rolling(20).mean()

    return df


def get_ma_signal(df):
    latest = df.iloc[-1]
    close = latest["close"]
    ma5 = latest.get("SMA_5")
    ma20 = latest.get("SMA_20")

    if pd.isna(ma5) or pd.isna(ma20):
        return 0, "MA: 資料不足"

    if close > ma5 > ma20:
        return 1, "MA: 多頭排列 (價>MA5>MA20)"
    elif close < ma5 < ma20:
        return -1, "MA: 空頭排列 (價<MA5<MA20)"
    elif ma5 > ma20:
        return 0.5, "MA: 短多中穩"
    elif ma5 < ma20:
        return -0.5, "MA: 短空中弱"
    return 0, "MA: 盤整"


def get_macd_signal(df):
    if "MACD_12_26_9" not in df.columns:
        return 0, "MACD: 資料不足"

    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) >= 2 else latest

    macd = latest.get("MACD_12_26_9")
    signal = latest.get("MACDs_12_26_9")
    hist = latest.get("MACDh_12_26_9")
    prev_hist = prev.get("MACDh_12_26_9")

    if pd.isna(macd) or pd.isna(signal):
        return 0, "MACD: 資料不足"

    if macd > signal and hist > 0 and prev_hist < hist:
        return 1, "MACD: 黃金交叉, 動能增強"
    elif macd < signal and hist < 0 and prev_hist > hist:
        return -1, "MACD: 死亡交叉, 動能減弱"
    elif macd > signal:
        return 0.5, "MACD: 偏多 (DIF>訊號線)"
    elif macd < signal:
        return -0.5, "MACD: 偏空 (DIF<訊號線)"
    return 0, "MACD: 中性"


def get_rsi_signal(df):
    col = "RSI_14"
    if col not in df.columns:
        return 0, "RSI: 資料不足"

    rsi = df.iloc[-1].get(col)
    if pd.isna(rsi):
        return 0, "RSI: 資料不足"

    prev_rsi = df.iloc[-2].get(col) if len(df) >= 2 else rsi

    if rsi < 30 and rsi > prev_rsi:
        return 1, f"RSI: 超賣區反彈 ({rsi:.0f})"
    elif rsi > 70 and rsi < prev_rsi:
        return -1, f"RSI: 超買區回跌 ({rsi:.0f})"
    elif rsi > 50:
        return 0.5, f"RSI: 偏多 ({rsi:.0f})"
    elif rsi < 50:
        return -0.5, f"RSI: 偏空 ({rsi:.0f})"
    return 0, f"RSI: 中性 ({rsi:.0f})"


def get_kdj_signal(df):
    k_col, d_col = "STOCHk_14_3_3", "STOCHd_14_3_3"
    if k_col not in df.columns:
        return 0, "KDJ: 資料不足"

    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) >= 2 else latest
    k, d = latest.get(k_col), latest.get(d_col)
    pk, pd_ = prev.get(k_col), prev.get(d_col)

    if pd.isna(k) or pd.isna(d):
        return 0, "KDJ: 資料不足"

    if pk <= pd_ and k > d and k < 30:
        return 1, f"KDJ: 低檔黃金交叉 (K={k:.0f})"
    elif pk >= pd_ and k < d and k > 70:
        return -1, f"KDJ: 高檔死亡交叉 (K={k:.0f})"
    elif k > d:
        return 0.5, f"KDJ: 偏多 (K>D, K={k:.0f})"
    elif k < d:
        return -0.5, f"KDJ: 偏空 (K<D, K={k:.0f})"
    return 0, f"KDJ: 中性 (K={k:.0f})"


def get_bb_signal(df):
    if "BBU_20_2.0" not in df.columns:
        return 0, "布林: 資料不足"

    latest = df.iloc[-1]
    close = latest.get("close")
    upper = latest.get("BBU_20_2.0")
    lower = latest.get("BBL_20_2.0")
    mid = latest.get("BBM_20_2.0")

    if pd.isna(close) or pd.isna(upper) or pd.isna(lower):
        return 0, "布林: 資料不足"

    rsi = latest.get("RSI_14")

    if close >= upper and (pd.notna(rsi) and rsi > 70):
        return -1, "布林: 觸上軌+超買 (壓力)"
    elif close <= lower and (pd.notna(rsi) and rsi < 30):
        return 1, "布林: 觸下軌+超賣 (支撐)"
    elif close >= upper:
        return -0.5, "布林: 觸上軌 (壓力)"
    elif close <= lower:
        return 0.5, "布林: 觸下軌 (支撐)"
    elif close > mid:
        return 0.3, "布林: 中軌之上"
    elif close < mid:
        return -0.3, "布林: 中軌之下"
    return 0, "布林: 中性"


def get_rsi_divergence_signal(df):
    col = "RSI_14"
    if col not in df.columns or len(df) < 20:
        return 0, "RSI背離: 資料不足"

    prices = df["close"].values[-20:]
    rsi_vals = df[col].values[-20:]

    price_high_idx = np.argmax(prices)
    price_low_idx = np.argmin(prices)

    rsi_high = rsi_vals[price_high_idx]
    rsi_low = rsi_vals[price_low_idx]

    latest_price = prices[-1]
    latest_rsi = rsi_vals[-1]

    top_divergence = (
        latest_price > prices[price_high_idx]
        and latest_rsi < rsi_high - 5
    )
    bottom_divergence = (
        latest_price < prices[price_low_idx]
        and latest_rsi > rsi_low + 5
    )

    if top_divergence:
        return -1, "RSI背離: 股價創高但RSI走低 (頂背離)"
    elif bottom_divergence:
        return 1, "RSI背離: 股價創新低但RSI走高 (底背離)"
    return 0, "RSI背離: 無異常"


def get_bias_signal(df):
    col = "BIAS_20"
    if col not in df.columns:
        return 0, "乖離率: 資料不足"

    bias = df.iloc[-1].get(col)
    if pd.isna(bias):
        return 0, "乖離率: 資料不足"

    if bias > 8:
        return -1, f"乖離率: 過大 ({bias:.1f}%) 可能拉回"
    elif bias < -8:
        return 1, f"乖離率: 過低 ({bias:.1f}%) 可能反彈"
    elif bias > 5:
        return -0.3, f"乖離率: 偏高 ({bias:.1f}%)"
    elif bias < -5:
        return 0.3, f"乖離率: 偏低 ({bias:.1f}%)"
    return 0, f"乖離率: 正常 ({bias:.1f}%)"


def get_adx_signal(df):
    col = "ADX_14"
    if col not in df.columns:
        return 0, "ADX: 資料不足"

    adx = df.iloc[-1].get(col)
    dmp = df.iloc[-1].get("DMP_14")
    dmn = df.iloc[-1].get("DMN_14")

    if pd.isna(adx) or pd.isna(dmp) or pd.isna(dmn):
        return 0, "ADX: 資料不足"

    if adx < 20:
        return 0, f"ADX: 無趨勢 ({adx:.0f}) 盤整觀望"
    elif adx > 25:
        if dmp > dmn:
            return 1, f"ADX: 多頭趨勢 ({adx:.0f})"
        else:
            return -1, f"ADX: 空頭趨勢 ({adx:.0f})"
    return 0, f"ADX: 中性 ({adx:.0f})"


def get_volume_signal(df):
    if "MA_Volume" not in df.columns or len(df) < 2:
        return 0, "量價: 資料不足"

    latest = df.iloc[-1]
    prev = df.iloc[-2]
    vol = latest.get("Volume", 0)
    ma_vol = latest.get("MA_Volume", 0)
    price_change = latest["close"] - prev["close"]

    if pd.isna(vol) or pd.isna(ma_vol) or ma_vol == 0:
        return 0, "量價: 資料不足"

    if price_change > 0 and vol > ma_vol * 1.5:
        return 1, "量價: 價漲量增 (健康)"
    elif price_change > 0 and vol < ma_vol * 0.5:
        return -0.5, "量價: 價漲量縮 (動能不足)"
    elif price_change < 0 and vol > ma_vol * 1.5:
        return -1, "量價: 價跌量增 (出貨)"
    elif price_change < 0 and vol < ma_vol * 0.5:
        return 0.3, "量價: 價跌量縮 (賣壓減輕)"
    return 0, "量價: 量價正常"


def get_all_signals(df):
    signals = {}
    signals["ma"] = get_ma_signal(df)
    signals["macd"] = get_macd_signal(df)
    signals["rsi"] = get_rsi_signal(df)
    signals["kdj"] = get_kdj_signal(df)
    signals["bb"] = get_bb_signal(df)
    signals["rsi_div"] = get_rsi_divergence_signal(df)
    signals["bias"] = get_bias_signal(df)
    signals["adx"] = get_adx_signal(df)
    signals["volume"] = get_volume_signal(df)
    return signals


def get_latest_indicators(df):
    if df.empty:
        return {}

    latest = df.iloc[-1]
    result = {}
    field_map = {
        "SMA_5": "MA5", "SMA_10": "MA10", "SMA_20": "MA20", "SMA_60": "MA60",
        "RSI_14": "RSI(14)",
        "MACD_12_26_9": "MACD", "MACDs_12_26_9": "MACD訊號", "MACDh_12_26_9": "MACD柱",
        "STOCHk_14_3_3": "K值", "STOCHd_14_3_3": "D值",
        "BBU_20_2.0": "布林上軌", "BBM_20_2.0": "布林中軌", "BBL_20_2.0": "布林下軌",
        "BIAS_20": "乖離率(20)",
        "ADX_14": "ADX", "DMP_14": "+DI", "DMN_14": "-DI",
    }
    for col, label in field_map.items():
        val = latest.get(col)
        result[label] = round(val, 2) if pd.notna(val) else "-"
    return result
