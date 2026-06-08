import re
import yfinance as yf
import pandas as pd
import requests
import logging
from datetime import datetime, timedelta
from data.cache import cache

logging.getLogger("yfinance").setLevel(logging.CRITICAL)
logging.getLogger("urllib3").setLevel(logging.CRITICAL)
logging.getLogger("akshare").setLevel(logging.CRITICAL)

TWSE_BASE = "https://www.twse.com.tw"
TW_SUFFIXES = (".TW", ".TWO")
CN_SUFFIX_MAP = {"SH": ".SS", "SZ": ".SZ"}


def detect_market(stock_id):
    stock_id = stock_id.strip().upper()
    if stock_id.startswith("SH:"):
        return "SH", stock_id[3:]
    if stock_id.startswith("SZ:"):
        return "SZ", stock_id[3:]
    clean = stock_id
    if re.match(r"^\d{4,6}$", clean):
        if len(clean) == 6:
            if clean.startswith("6"):
                return "SH", clean
            if clean.startswith(("00", "30")):
                return "SZ", clean
        return "TW", clean
    return "TW", clean


def _yf_ticker(stock_id, market="TW"):
    if market == "TW":
        for suffix in TW_SUFFIXES:
            try:
                ticker = yf.Ticker(f"{stock_id}{suffix}")
                info = ticker.info
                if info.get("longName") or info.get("shortName"):
                    return ticker, suffix
            except Exception:
                continue
        return yf.Ticker(f"{stock_id}.TW"), ".TW"
    suffix = CN_SUFFIX_MAP.get(market, ".SS")
    return yf.Ticker(f"{stock_id}{suffix}"), suffix


def get_stock_name(stock_id, market="TW"):
    cache_key = f"name_{market}_{stock_id}"
    cached = cache.get(cache_key)
    if cached:
        return cached
    try:
        ticker, _ = _yf_ticker(stock_id, market)
        info = ticker.info
        name = info.get("longName") or info.get("shortName") or stock_id
    except Exception:
        name = stock_id
    cache.set(cache_key, name)
    return name


def get_stock_price(stock_id, market="TW", days=120):
    cache_key = f"price_{market}_{stock_id}_{days}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    df = pd.DataFrame()
    if market == "TW":
        for suffix in TW_SUFFIXES:
            try:
                ticker = yf.Ticker(f"{stock_id}{suffix}")
                df = ticker.history(period=f"{days}d")
                if not df.empty:
                    break
            except Exception:
                continue
    else:
        suffix = CN_SUFFIX_MAP.get(market, ".SS")
        try:
            ticker = yf.Ticker(f"{stock_id}{suffix}")
            df = ticker.history(period=f"{days}d")
        except Exception:
            pass

    if df.empty:
        return df

    try:
        df = df.reset_index()
        if "Date" in df.columns:
            df.rename(columns={"Date": "date"}, inplace=True)
        elif "Datetime" in df.columns:
            df.rename(columns={"Datetime": "date"}, inplace=True)

        df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)

        col_map = {
            "Open": "open", "High": "high", "Low": "low",
            "Close": "close", "Volume": "Volume",
        }
        df.rename(columns=col_map, inplace=True)

        numeric_cols = ["open", "high", "low", "close", "Volume"]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        df = df[["date", "open", "high", "low", "close", "Volume"]].dropna()

        cache.set(cache_key, df)
        return df
    except Exception:
        return pd.DataFrame()


def _roc_to_ad(roc_year):
    return roc_year + 1911


def _clean_number(s):
    if isinstance(s, (int, float)):
        return float(s)
    return float(s.replace(",", "")) if s else 0.0


def _shares_to_lots(val):
    return round(val / 1000)


def _get_trading_dates(end_date, count):
    dates = []
    d = end_date
    while len(dates) < count:
        if d.weekday() < 5:
            dates.append(d)
        d -= timedelta(days=1)
    return dates


def get_institutional_investors(stock_id, days=10):
    if not re.match(r"^\d{4,6}$", stock_id):
        return pd.DataFrame()

    cache_key = f"inst_{stock_id}_{days}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    today = datetime.now()
    trading_dates = _get_trading_dates(today, days * 2)
    all_records = []

    for d in trading_dates:
        date_str = d.strftime("%Y%m%d")
        try:
            resp = requests.get(
                f"{TWSE_BASE}/fund/T86",
                params={"response": "json", "date": date_str, "selectType": "ALL"},
                timeout=15,
            )
            j = resp.json()
            if j.get("stat") != "OK" or not j.get("data"):
                continue

            for entry in j["data"]:
                if entry[0] == stock_id:
                    all_records.append({
                        "date": d.strftime("%Y-%m-%d"),
                        "foreign_buy": _shares_to_lots(_clean_number(entry[2])),
                        "foreign_sell": _shares_to_lots(_clean_number(entry[3])),
                        "foreign_net": _shares_to_lots(_clean_number(entry[4])),
                        "sit_buy": _shares_to_lots(_clean_number(entry[8])),
                        "sit_sell": _shares_to_lots(_clean_number(entry[9])),
                        "sit_net": _shares_to_lots(_clean_number(entry[10])),
                        "dealer_net": _shares_to_lots(_clean_number(entry[11])),
                        "dealer_self_buy": _shares_to_lots(_clean_number(entry[12])),
                        "dealer_self_sell": _shares_to_lots(_clean_number(entry[13])),
                        "dealer_self_net": _shares_to_lots(_clean_number(entry[14])),
                        "dealer_hedge_buy": _shares_to_lots(_clean_number(entry[15])),
                        "dealer_hedge_sell": _shares_to_lots(_clean_number(entry[16])),
                        "dealer_hedge_net": _shares_to_lots(_clean_number(entry[17])),
                        "total_net": _shares_to_lots(_clean_number(entry[18])),
                    })
                    break

            if len(all_records) >= days:
                break
        except Exception:
            continue

    df = pd.DataFrame(all_records)
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)

    cache.set(cache_key, df)
    return df


def get_margin_short_sale(stock_id, days=5):
    if not re.match(r"^\d{4,6}$", stock_id):
        return pd.DataFrame()

    cache_key = f"margin_{stock_id}_{days}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    today = datetime.now()
    trading_dates = _get_trading_dates(today, days * 2)
    all_records = []

    for d in trading_dates:
        date_str = d.strftime("%Y%m%d")
        try:
            resp = requests.get(
                f"{TWSE_BASE}/exchangeReport/TWT93U",
                params={"response": "json", "date": date_str},
                timeout=15,
            )
            j = resp.json()
            if j.get("stat") != "OK" or not j.get("data"):
                continue

            for entry in j["data"]:
                if entry[0] == stock_id:
                    all_records.append({
                        "date": d.strftime("%Y-%m-%d"),
                        "margin_prev_balance": _shares_to_lots(_clean_number(entry[2])),
                        "margin_sell": _shares_to_lots(_clean_number(entry[3])),
                        "margin_buy": _shares_to_lots(_clean_number(entry[4])),
                        "margin_cash": _shares_to_lots(_clean_number(entry[5])),
                        "margin_balance": _shares_to_lots(_clean_number(entry[6])),
                        "short_prev_balance": _shares_to_lots(_clean_number(entry[8])),
                        "short_sale": _shares_to_lots(_clean_number(entry[9])),
                        "short_cover": _shares_to_lots(_clean_number(entry[10])),
                        "short_adjust": _shares_to_lots(_clean_number(entry[11])),
                        "short_balance": _shares_to_lots(_clean_number(entry[12])),
                    })
                    break

            if len(all_records) >= days:
                break
        except Exception:
            continue

    df = pd.DataFrame(all_records)
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)

    cache.set(cache_key, df)
    return df


def get_cn_northbound_flow(stock_id, days=60):
    cache_key = f"cn_nb_{stock_id}_{days}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        import akshare as ak
        df = ak.stock_hsgt_individual_em(symbol=stock_id)
    except Exception:
        return pd.DataFrame()

    if df.empty:
        return df

    df = df.rename(columns={
        "持股日期": "date",
        "当日收盘价": "close",
        "当日涨跌幅": "pct_change",
        "持股数量": "hold_shares",
        "持股市值": "hold_value",
        "持股数量占A股百分比": "hold_pct",
        "今日增持股数": "change_shares",
        "今日增持资金": "change_funds",
        "今日持股市值变化": "change_value",
    })
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    df = df.tail(days).reset_index(drop=True)

    cache.set(cache_key, df)
    return df


def get_cn_margin(stock_id):
    cache_key = f"cn_margin_{stock_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    import akshare as ak

    market, clean_id = detect_market(stock_id)
    today = datetime.now()

    dates = [today, _get_trading_dates(today, 3)[0]]
    records = []

    for d in dates:
        date_str = d.strftime("%Y%m%d")
        try:
            if market == "SH":
                df = ak.stock_margin_detail_sse(date=date_str)
                stock_df = df[df["标的证券代码"] == clean_id]
            elif market == "SZ":
                df = ak.stock_margin_detail_szse(date=date_str)
                stock_df = df[df["证券代码"] == clean_id]
            else:
                continue

            if not stock_df.empty:
                rec = stock_df.iloc[0].to_dict()
                rec["date"] = pd.to_datetime(date_str)
                records.append(rec)
        except Exception:
            continue

    if not records:
        return pd.DataFrame()

    df = pd.DataFrame(records)
    df = df.sort_values("date").reset_index(drop=True)

    cache.set(cache_key, df)
    return df
