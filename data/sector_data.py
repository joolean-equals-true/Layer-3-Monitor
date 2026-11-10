
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data.enums import DataFeed


load_dotenv()

API_KEY = os.getenv("ALPACA_API_KEY")
SECRET_KEY = os.getenv("ALPACA_SECRET_KEY")

SECTORS = {
    "XLK": "Information Technology",
    "XLF": "Financials",
    "XLV": "Health Care",
    "XLY": "Consumer Discretionary",
    "XLP": "Consumer Staples",
    "XLE": "Energy",
    "XLI": "Industrials",
    "XLB": "Materials",
    "XLU": "Utilities",
    "XLRE": "Real Estate",
    "XLC": "Communication Services",
}

BENCHMARK = "SPY"

SYMBOLS = list(SECTORS.keys()) + [BENCHMARK]


def get_sector_data():
    if not API_KEY or not SECRET_KEY:
        raise ValueError(
            "Missing Alpaca credentials in .env"
        )

    client = StockHistoricalDataClient(
        API_KEY,
        SECRET_KEY,
    )

    now_et = datetime.now(
        ZoneInfo("America/New_York")
    )

    # Alpaca's daily bars use the US trading date.
    # Before 5 PM ET, exclude today's bar.
    # After 5 PM ET, include today's completed bar.
    if now_et.hour >= 17:
        last_allowed_date = now_et.date()
    else:
        last_allowed_date = (
            now_et - timedelta(days=1)
        ).date()

    start = datetime.now(
        timezone.utc
    ) - timedelta(days=400)

    request = StockBarsRequest(
        symbol_or_symbols=SYMBOLS,
        timeframe=TimeFrame.Day,
        start=start,
        end=datetime.now(timezone.utc),
        feed=DataFeed.IEX,
        adjustment="split",
    )

    data = client.get_stock_bars(request).df

    if data.empty:
        return data

    dates = (
        data.index.get_level_values("timestamp")
        .tz_convert("America/New_York")
        .date
    )

    data = data.loc[
        dates <= last_allowed_date
    ]

    return data.sort_index()


def main():
    print("\n===== SECTOR MARKET DATA =====\n")

    data = get_sector_data()

    if data.empty:
        print("No market data returned.")
        return

    available = set(
        data.index.get_level_values("symbol")
    )

    for symbol in SYMBOLS:
        name = SECTORS.get(
            symbol,
            "S&P 500 Benchmark",
        )

        if symbol not in available:
            print(f"{symbol}: No data returned")
            continue

        stock = data.xs(
            symbol,
            level="symbol",
        )

        latest = stock.iloc[-1]

        print(
            f"{symbol:<5} "
            f"{name:<25} "
            f"Bars: {len(stock):<4} "
            f"Latest: {stock.index[-1].date()} "
            f"Close: ${latest['close']:.2f}"
        )

    print("\nSector data retrieval complete.")


if __name__ == "__main__":
    main()
