"""Data cleaning and validation for financial time series."""

import numpy as np
import pandas as pd


class DataValidationError(ValueError):
    """Raised when financial data fails validation checks."""


def _replace_non_finite(df: pd.DataFrame) -> pd.DataFrame:
    """Replace ±Inf with NaN."""
    return df.replace([np.inf, -np.inf], np.nan)


def clean_prices(prices: pd.DataFrame, min_rows: int = 30) -> pd.DataFrame:
    """
    Clean price data: drop invalid tickers, fill small gaps, remove bad rows.

    Tickers with zero/negative prices or insufficient history are removed.
    """
    if prices.empty:
        raise DataValidationError("Price data is empty.")
    if not prices.columns.is_unique or not prices.index.is_unique or not prices.index.is_monotonic_increasing:
        raise DataValidationError('Price dates must be unique and sorted; assets must be unique.')

    cleaned = _replace_non_finite(prices.copy())
    cleaned = cleaned.dropna(how="all", axis=0).dropna(how="all", axis=1)

    valid_cols: list[str] = []
    for col in cleaned.columns:
        series = cleaned[col].dropna()
        if len(series) < min_rows:
            continue
        if (series <= 0).any():
            continue
        valid_cols.append(col)

    if not valid_cols:
        raise DataValidationError(
            "No tickers with sufficient positive price history. "
            "Check tickers and date range."
        )

    cleaned = cleaned[valid_cols]
    cleaned = cleaned.ffill(limit=5)
    cleaned = cleaned.dropna(how="any", axis=0)

    if len(cleaned) < min_rows:
        raise DataValidationError(
            f"Need at least {min_rows} aligned price observations after cleaning."
        )

    return cleaned


def compute_returns(prices: pd.DataFrame, min_rows: int = 30) -> pd.DataFrame:
    """Compute daily returns from cleaned prices and drop invalid rows."""
    returns = prices.pct_change(fill_method=None)
    return clean_returns(returns, min_rows=min_rows, min_assets=2)


def clean_returns(
    returns: pd.DataFrame,
    min_rows: int = 30,
    min_assets: int = 2,
) -> pd.DataFrame:
    """
    Clean return data for analysis and optimization.

    Removes columns with NaN/Inf, zero variance, or insufficient data,
    then drops rows that are not fully aligned across remaining assets.
    """
    if returns.empty:
        raise DataValidationError("Return data is empty.")

    cleaned = _replace_non_finite(returns.copy())

    valid_cols: list[str] = []
    for col in cleaned.columns:
        series = cleaned[col].dropna()
        if len(series) < min_rows:
            continue
        if series.std() == 0 or np.isclose(series.std(), 0):
            continue
        if series.abs().max() > 5.0:
            continue
        valid_cols.append(col)

    if len(valid_cols) < min_assets:
        raise DataValidationError(
            f"Need at least {min_assets} assets with {min_rows}+ valid return "
            "observations and non-zero variance."
        )

    cleaned = cleaned[valid_cols].dropna(how="any", axis=0)

    if len(cleaned) < min_rows:
        raise DataValidationError(
            f"Need at least {min_rows} aligned return observations after cleaning."
        )

    if not np.isfinite(cleaned.values).all():
        raise DataValidationError("Return data still contains non-finite values.")

    return cleaned


def validate_covariance(cov: pd.DataFrame) -> pd.DataFrame:
    """
    Ensure the covariance matrix is finite, symmetric, and positive semi-definite.

    A small ridge term is added to the diagonal if eigenvalues are negative.
    """
    if cov.empty:
        raise DataValidationError("Covariance matrix is empty.")

    if cov.isna().any().any() or not np.isfinite(cov.values).all():
        raise DataValidationError(
            "Covariance matrix contains NaN or Inf values. "
            "Try a longer date range or fewer tickers."
        )

    sym = (cov + cov.T) / 2
    eigenvalues = np.linalg.eigvalsh(sym.values)
    min_eig = eigenvalues.min()

    if min_eig < 0:
        ridge = (-min_eig + 1e-8) * np.eye(len(sym))
        sym = sym + ridge

    return sym
