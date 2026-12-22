"""Small live API connectivity check, never an empirical experiment."""
from datetime import date
import json
from pathlib import Path
import traceback

import yfinance as yf
from src.data_loader import load_stock_data

out = Path('artifacts/market_probe')
out.mkdir(parents=True, exist_ok=True)
yf.set_tz_cache_location(str(out / 'cache'))
result = dict(tickers=['AAPL','MSFT'], start='2024-01-01', end_exclusive='2024-07-01',
              purpose='Connectivity and loader verification only; not research evidence')
try:
    prices, returns, failed = load_stock_data(result['tickers'], date(2024,1,1), date(2024,7,1))
    prices.to_csv(out / 'prices.csv')
    returns.to_csv(out / 'returns.csv')
    result.update(status='success', price_rows=len(prices), return_rows=len(returns),
                  failed_tickers=failed, retained=list(returns.columns))
except Exception as exc:
    result.update(status='blocked', error_type=type(exc).__name__, error=str(exc))
    (out / 'traceback.txt').write_text(traceback.format_exc(), encoding='utf-8')
(out / 'status.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps(result, indent=2))
