import os
import time
import requests
from datetime import datetime
# ============================================================
# MEMECOIN SIGNAL BOT
# Version 1.0 – Signalüberwachung, KEIN automatischer Handel
# ============================================================
# -------------------------
# EINSTELLUNGEN
# -------------------------
CHECK_INTERVAL = 60  # Sekunden
# Mindest-Liquidität in USD
MIN_LIQUIDITY = 50_000
# Mindest-Handelsvolumen der letzten 24 Stunden
MIN_VOLUME_24H = 100_000
# Coins/Paare, die überwacht werden sollen.
# Die Liste kann später automatisch erweitert werden.
WATCHLIST = [
    "SOL",
    "BONK",
    "WIF",
    "POPCAT",
    "FLOKI",
    "SHIB",
    "PEPE",
    "DOGE",
]
# -------------------------
# TELEGRAM
# -------------------------
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
def send_telegram(message):
    """Sendet eine Nachricht an Telegram."""
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("\n[TELEGRAM NICHT KONFIGURIERT]")
        print(message)
        return
    url = (
        f"https://api.telegram.org/bot"
        f"{TELEGRAM_TOKEN}/sendMessage"
    )
    data = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
    }
    try:
        response = requests.post(
            url,
            data=data,
            timeout=10
        )
        if response.status_code != 200:
            print("Telegram-Fehler:", response.text)
    except Exception as error:
        print("Telegram-Verbindung fehlgeschlagen:", error)
# -------------------------
# DATEN VON DEXSCREENER
# -------------------------
def get_token_data(symbol):
    """
    Sucht Token/Trading-Paare über DexScreener.
    """
    url = "https://api.dexscreener.com/latest/dex/search"
    try:
        response = requests.get(
            url,
            params={"q": symbol},
            timeout=15
        )
        if response.status_code != 200:
            return []
        data = response.json()
        return data.get("pairs", [])
    except Exception as error:
        print("API-Fehler:", error)
        return []
# -------------------------
# BESTES PAAR FINDEN
# -------------------------
def find_best_pair(symbol):
    pairs = get_token_data(symbol)
    if not pairs:
        return None
    valid_pairs = []
    for pair in pairs:
        liquidity = pair.get("liquidity", {})
        volume = pair.get("volume", {})
        liquidity_usd = liquidity.get("usd", 0) or 0
        volume_24h = volume.get("h24", 0) or 0
        try:
            liquidity_usd = float(liquidity_usd)
            volume_24h = float(volume_24h)
        except:
            continue
        if liquidity_usd < MIN_LIQUIDITY:
            continue
        if volume_24h < MIN_VOLUME_24H:
            continue
        pair["_liquidity_usd"] = liquidity_usd
        pair["_volume_24h"] = volume_24h
        valid_pairs.append(pair)
    if not valid_pairs:
        return None
    # Paar mit dem höchsten 24h-Volumen auswählen
    valid_pairs.sort(
        key=lambda x: x["_volume_24h"],
        reverse=True
    )
    return valid_pairs[0]
# -------------------------
# SIGNAL-BERECHNUNG
# -------------------------
def calculate_signal(pair):
    price_change = pair.get("priceChange", {})
    change_5m = price_change.get("m5", 0) or 0
    change_1h = price_change.get("h1", 0) or 0
    change_6h = price_change.get("h6", 0) or 0
    change_24h = price_change.get("h24", 0) or 0
    try:
        change_5m = float(change_5m)
        change_1h = float(change_1h)
        change_6h = float(change_6h)
        change_24h = float(change_24h)
    except:
        return 0, "NEUTRAL"
    score = 0
    # kurzfristiges Momentum
    if change_5m >= 2:
        score += 1
    if change_5m >= 5:
        score += 1
    # 1-Stunden-Momentum
    if change_1h >= 3:
        score += 1
    if change_1h >= 8:
        score += 1
    # 6-Stunden-Trend
    if change_6h >= 5:
        score += 1
    # 24-Stunden-Trend
    if change_24h >= 10:
        score += 1
    # Negatives Momentum
    if change_1h <= -5:
        score -= 2
    if change_24h <= -15:
        score -= 2
    # Signal bestimmen
    if score >= 5:
        signal = "🚀 STARKES BUY-SIGNAL"
    elif score >= 3:
        signal = "🟢 BUY-SIGNAL"
    elif score <= -2:
        signal = "🔴 VERMEIDEN / SELL"
    else:
        signal = "⚪ NEUTRAL"
    return score, signal
# -------------------------
# SIGNAL NACHRICHT
# -------------------------
def create_message(pair, score, signal):
    base_token = pair.get("baseToken", {})
    quote_token = pair.get("quoteToken", {})
    name = base_token.get("name", "Unknown")
    symbol = base_token.get("symbol", "???")
    price = pair.get("priceUsd", "N/A")
    liquidity = pair.get("_liquidity_usd", 0)
    volume = pair.get("_volume_24h", 0)
    changes = pair.get("priceChange", {})
    change_5m = changes.get("m5", 0)
    change_1h = changes.get("h1", 0)
    change_6h = changes.get("h6", 0)
    change_24h = changes.get("h24", 0)
    dex = pair.get("dexId", "Unknown")
    chain = pair.get("chainId", "Unknown")
    pair_url = pair.get("url", "")
    message = f"""
🚨 MEMECOIN SIGNAL
{name} ({symbol})
Signal:
{signal}
Score:
{score}/6
━━━━━━━━━━━━━━
💰 Preis:
${price}
📈 Veränderung:
5 Min:  {change_5m}%
1 Std:  {change_1h}%
6 Std:  {change_6h}%
24 Std: {change_24h}%
━━━━━━━━━━━━━━
💧 Liquidität:
${liquidity:,.0f}
📊 24h Volumen:
${volume:,.0f}
⛓️ Chain:
{chain}
🔄 DEX:
{dex}
🔗 Paar:
{pair_url}
⚠️ Nur Signal – kein automatischer Trade.
"""
    return message
# -------------------------
# BOT START
# -------------------------
def run_bot():
    print("=" * 50)
    print("🚀 MEMECOIN SIGNAL BOT")
    print("=" * 50)
    print("Bot gestartet.")
    print("Überwachte Coins:", ", ".join(WATCHLIST))
    print()
    already_sent = {}
    while True:
        try:
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] "
                "Suche nach Signalen..."
            )
            for symbol in WATCHLIST:
                pair = find_best_pair(symbol)
                if not pair:
                    print(f"{symbol}: keine passenden Daten")
                    continue
                score, signal = calculate_signal(pair)
                print(
                    f"{symbol}: "
                    f"{signal} "
                    f"(Score {score})"
                )
                # Nur starke Signale melden
                if score >= 3:
                    pair_address = pair.get(
                        "pairAddress",
                        symbol
                    )
                    # Verhindert Spam desselben Signals
                    if already_sent.get(pair_address) != signal:
                        message = create_message(
                            pair,
                            score,
                            signal
                        )
                        send_telegram(message)
                        already_sent[pair_address] = signal
            print(
                f"Warte {CHECK_INTERVAL} Sekunden...\n"
            )
            time.sleep(CHECK_INTERVAL)
        except KeyboardInterrupt:
            print("\nBot beendet.")
            break
        except Exception as error:
            print(
                "Unerwarteter Fehler:",
                error
            )
            time.sleep(10)
# -------------------------
# PROGRAMMSTART
# -------------------------
if __name__ == "__main__":
    run_bot()