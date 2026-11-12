
import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data.enums import DataFeed

load_dotenv()

client = StockHistoricalDataClient(
    os.getenv("ALPACA_API_KEY"),
    os.getenv("ALPACA_SECRET_KEY"),
)

start = datetime(2016, 1, 1, tzinfo=timezone.utc)
end = datetime(2020, 1, 1, tzinfo=timezone.utc)

for feed in (DataFeed.IEX, DataFeed.SIP):
    print(f"\n===== {feed} =====")

    try:
        request = StockBarsRequest(
            symbol_or_symbols=["SPY", "XLK", "XLF"],
            timeframe=TimeFrame.Day,
            start=start,
            end=end,
            feed=feed,
            adjustment="all",
        )

        data = client.get_stock_bars(request).df

        if data.empty:
            print("No data returned.")
            continue

        for symbol in ("SPY", "XLK", "XLF"):
            try:
                df = data.xs(symbol, level="symbol")
                print(
                    f"{symbol}: {len(df)} bars | "
                    f"{df.index.min().date()} to "
                    f"{df.index.max().date()}"
                )
            except KeyError:
                print(f"{symbol}: No data")

    except Exception as error:
        print(f"Error: {error}")
