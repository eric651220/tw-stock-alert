import os
import requests
import psycopg
from datetime import date

DATABASE_URL = os.environ["DATABASE_URL"]

def roc_to_iso(roc_str: str) -> str:
    s = roc_str.replace("/", "").strip()
    year = int(s[:3]) + 1911
    return f"{year}-{s[3:5]}-{s[5:7]}"

def to_float(val: str) -> float | None:
    v = str(val).replace(",", "").strip()
    try:
        return float(v)
    except ValueError:
        return None

def to_int(val: str) -> int:
    v = str(val).replace(",", "").strip()
    try:
        return int(float(v))
    except ValueError:
        return 0

def fetch_twse():
    url = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
    rows = []
    for item in requests.get(url, timeout=20).json():
        c = to_float(item.get("ClosingPrice", ""))
        if c is None:
            continue
        rows.append((
            item["Code"].strip(), item["Name"].strip(), "TWSE",
            roc_to_iso(item.get("Date", "") or f"{date.today().year-1911}{date.today():%m%d}"),
            to_float(item.get("OpeningPrice", "")) or c,
            to_float(item.get("HighestPrice", "")) or c,
            to_float(item.get("LowestPrice", "")) or c,
            c, to_int(item.get("TradeVolume", "0"))
        ))
    return rows

def fetch_tpex():
    url = "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_quotes"
    rows = []
    for item in requests.get(url, timeout=20).json():
        c = to_float(item.get("Close", ""))
        if c is None:
            continue
        rows.append((
            item["SecuritiesCompanyCode"].strip(), item["CompanyName"].strip(), "TPEX",
            roc_to_iso(item["Date"]),
            to_float(item.get("Open", "")) or c,
            to_float(item.get("High", "")) or c,
            to_float(item.get("Low", "")) or c,
            c, to_int(item.get("TradingShares", "0"))
        ))
    return rows

def main():
    all_rows = fetch_twse() + fetch_tpex()
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.executemany("""
                INSERT INTO stocks (symbol, name, market)
                VALUES (%s, %s, %s)
                ON CONFLICT (symbol) DO UPDATE SET name = EXCLUDED.name, updated_at = NOW();
            """, [(r[0], r[1], r[2]) for r in all_rows])

            cur.executemany("""
                INSERT INTO daily_kbars (symbol, trade_date, open_price, high_price, low_price, close_price, volume)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (symbol, trade_date) DO UPDATE SET
                    open_price = EXCLUDED.open_price, high_price = EXCLUDED.high_price,
                    low_price = EXCLUDED.low_price, close_price = EXCLUDED.close_price,
                    volume = EXCLUDED.volume;
            """, [(r[0], r[3], r[4], r[5], r[6], r[7], r[8]) for r in all_rows])
        conn.commit()
    print(f"Synced {len(all_rows)} stocks.")

if __name__ == "__main__":
    main()
