import os
import time
import json
import requests
import psycopg
from datetime import datetime
from zoneinfo import ZoneInfo

DATABASE_URL = os.environ["DATABASE_URL"]
LINE_TOKEN = os.environ["LINE_CHANNEL_ACCESS_TOKEN"]
LINE_USER_ID = os.environ["LINE_USER_ID"]
TZ = ZoneInfo("Asia/Taipei")

def is_trading_time() -> bool:
    now = datetime.now(TZ)
    if now.weekday() >= 5:
        return False
    hhmm = now.hour * 100 + now.minute
    return 900 <= hhmm <= 1335

def push_line(text: str):
    requests.post(
        "https://api.line.me/v2/bot/message/push",
        headers={"Authorization": f"Bearer {LINE_TOKEN}", "Content-Type": "application/json"},
        json={"to": LINE_USER_ID, "messages": [{"type": "text", "text": text}]},
        timeout=10,
    )

def fetch_mis_prices(targets: list[tuple[str, str]]) -> dict[str, float]:
    if not targets:
        return {}
    ex_ch = "|".join(f"{'tse' if m == 'TWSE' else 'otc'}_{sym}.tw" for sym, m in targets)
    res = requests.get(
        f"https://mis.twse.com.tw/stock/api/getStockInfo.jsp?ex_ch={ex_ch}&json=1&delay=0",
        headers={"User-Agent": "Mozilla/5.0", "Referer": "https://mis.twse.com.tw/"},
        timeout=10,
    ).json()
    prices = {}
    for item in res.get("msgArray", []):
        z = item.get("z", "-")
        if z and z != "-":
            prices[item["c"]] = float(z)
    return prices

def check_once():
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT r.id, r.symbol, s.name, s.market, r.rule_name, r.rule_type, r.params
                FROM alert_rules r
                JOIN stocks s ON r.symbol = s.symbol
                WHERE r.is_active = TRUE
                  AND (r.last_triggered_at IS NULL
                       OR r.last_triggered_at < NOW() - (r.cooldown_minutes * INTERVAL '1 minute'));
            """)
            rules = cur.fetchall()
            if not rules:
                return
            prices = fetch_mis_prices(list({(r[1], r[3]) for r in rules}))
            for rule_id, sym, name, _, rule_name, rule_type, params in rules:
                price = prices.get(sym)
                if price is None:
                    continue
                target = float(params.get("target", 0))
                hit = (rule_type == "PRICE_ABOVE" and price >= target) or \
                      (rule_type == "PRICE_BELOW" and price <= target)
                if hit:
                    msg = f"【台股警示】{sym} {name}\n規則：{rule_name}\n現價：{price}（目標：{target}）"
                    push_line(msg)
                    cur.execute("UPDATE alert_rules SET last_triggered_at = NOW() WHERE id = %s;", (rule_id,))
                    cur.execute("""
                        INSERT INTO notification_logs (rule_id, symbol, triggered_price, snapshot, message)
                        VALUES (%s, %s, %s, %s, %s);
                    """, (rule_id, sym, price, json.dumps({"target": target}), msg))
        conn.commit()

if __name__ == "__main__":
    while True:
        if is_trading_time():
            try:
                check_once()
            except Exception as e:
                print(f"Error: {e}")
        time.sleep(10)
