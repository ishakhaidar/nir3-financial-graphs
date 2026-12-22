"""Stock data loading via yfinance."""

from datetime import date
from contextlib import contextmanager
from pathlib import Path
import tempfile

import certifi
from curl_cffi import requests

import pandas as pd
import yfinance as yf

from src.data_cleaning import DataValidationError, clean_prices, compute_returns
from src.i18n import t as translate


class TickerLoadError(ValueError):
    """Raised when no ticker data could be loaded."""

    def __init__(self, message: str, failed_tickers: list[str] | None = None) -> None:
        super().__init__(message)
        self.failed_tickers = failed_tickers or []


@contextmanager
def market_session():
    """Keep TLS validation enabled when the Windows venv path is Cyrillic.

    libcurl on Windows encodes CAINFO using the system code page. A temporary
    ASCII-path copy of the unchanged CA bundle avoids UnicodeEncodeError.
    """
    ca = Path(certifi.where())
    if str(ca).isascii():
        with requests.Session(impersonate='chrome', verify=str(ca)) as session:
            yield session
    else:
        with tempfile.TemporaryDirectory(prefix='finance_graph_tls_') as folder:
            target = Path(folder) / 'cacert.pem'
            if not str(target).isascii():
                raise TickerLoadError('TLS library needs an ASCII temporary directory on this Windows installation.')
            target.write_bytes(ca.read_bytes())
            with requests.Session(impersonate='chrome', verify=str(target)) as session:
                yield session


def parse_tickers(raw: str) -> list[str]:
    """Parse comma-separated ticker string into a clean list."""
    return list(dict.fromkeys(item.strip().upper() for item in raw.split(",") if item.strip()))


def _download_single_ticker(
    ticker: str,
    start: date,
    end: date,
) -> pd.Series | None:
    """Download adjusted close prices for a single ticker."""
    with market_session() as session:
        data = yf.download(
            ticker,
            start=start.isoformat(),
            end=end.isoformat(),
            auto_adjust=True,
            progress=False,
            timeout=15,
            session=session,
        )

    if data.empty or "Close" not in data.columns:
        return None

    close = data["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]

    close = close.dropna()
    if close.empty:
        return None

    close.name = ticker
    return close


def load_stock_data(
    tickers: list[str],
    start: date,
    end: date,
) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """
    Download adjusted close prices and daily returns for the given tickers.

    Returns
    -------
    prices : DataFrame
        Adjusted close prices (columns = tickers, index = dates).
    returns : DataFrame
        Daily percentage returns.
    failed_tickers : list[str]
        Tickers that could not be loaded or were removed during cleaning.
    """
    if not tickers:
        raise TickerLoadError("At least one ticker is required.")
    if start >= end:
        raise TickerLoadError('Start date must be before end date (end is exclusive).')
    tickers = list(dict.fromkeys(tickers))

    failed_tickers: list[str] = []
    price_series: dict[str, pd.Series] = {}

    for ticker in tickers:
        try:
            series = _download_single_ticker(ticker, start, end)
        except Exception:
            series = None
        if series is None:
            failed_tickers.append(ticker)
        else:
            price_series[ticker] = series

    if not price_series:
        raise TickerLoadError(
            f"No valid data for tickers: {', '.join(failed_tickers)}",
            failed_tickers=failed_tickers,
        )

    raw_prices = pd.DataFrame(price_series).sort_index()
    requested = list(price_series.keys())

    try:
        prices = clean_prices(raw_prices)
        returns = compute_returns(prices)
    except DataValidationError as exc:
        raise TickerLoadError(str(exc), failed_tickers=failed_tickers) from exc

    for ticker in requested:
        if ticker not in returns.columns and ticker not in failed_tickers:
            failed_tickers.append(ticker)

    return prices.loc[:, returns.columns], returns, failed_tickers


def summarize_prices(prices: pd.DataFrame) -> pd.DataFrame:
    """Return summary statistics for price series."""
    summary = pd.DataFrame(
        {
            "Start": prices.iloc[0],
            "End": prices.iloc[-1],
            "Min": prices.min(),
            "Max": prices.max(),
            "Mean": prices.mean(),
            "Std Dev": prices.std(),
            "Total Return %": ((prices.iloc[-1] / prices.iloc[0]) - 1) * 100,
        }
    ).T
    return summary.round(2).rename(
        index={
            "Start": translate("stat_start"),
            "End": translate("stat_end"),
            "Min": translate("stat_min"),
            "Max": translate("stat_max"),
            "Mean": translate("stat_mean"),
            "Std Dev": translate("stat_std_dev"),
            "Total Return %": translate("stat_total_return"),
        }
    )
