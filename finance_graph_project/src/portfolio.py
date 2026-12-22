"""Portfolio optimization using PyPortfolioOpt (legacy analytical screen)."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from pypfopt import EfficientFrontier, expected_returns, risk_models
from pypfopt.discrete_allocation import DiscreteAllocation, get_latest_prices
from pypfopt.risk_models import CovarianceShrinkage

from src.data_cleaning import DataValidationError, clean_prices, compute_returns, validate_covariance
from src.i18n import t


class PortfolioOptimizationError(Exception):
    """Raised when portfolio optimization cannot be completed."""


def _prepare_data(
    prices: pd.DataFrame,
    returns: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean prices and returns, ensuring they stay aligned."""
    try:
        clean_px = clean_prices(prices)
        clean_ret = compute_returns(clean_px)
        clean_px = clean_px.loc[:, clean_ret.columns]
        return clean_px, clean_ret
    except DataValidationError as exc:
        raise PortfolioOptimizationError(str(exc)) from exc


def _build_mu_and_cov(prices: pd.DataFrame) -> tuple[pd.Series, pd.DataFrame]:
    """Compute expected returns and a stable covariance matrix from prices."""
    try:
        mu = expected_returns.mean_historical_return(prices)
    except Exception as exc:
        raise PortfolioOptimizationError(
            f"Failed to estimate expected returns: {exc}"
        ) from exc

    if mu.isna().any() or not np.isfinite(mu.values).all():
        raise PortfolioOptimizationError(
            "Expected returns contain NaN or Inf. Data may be too sparse or invalid."
        )

    try:
        cov = CovarianceShrinkage(prices).ledoit_wolf()
    except Exception:
        cov = risk_models.sample_cov(prices.pct_change(fill_method=None).dropna(), returns_data=True, frequency=252)

    cov = validate_covariance(cov)
    return mu, cov


def optimize_portfolio(
    prices: pd.DataFrame,
    returns: pd.DataFrame,
    strategy: str,
    risk_free_rate: float = 0.02,
) -> tuple[pd.Series, dict]:
    """
    Run portfolio optimization.

    Parameters
    ----------
    strategy : str
        One of 'max_sharpe', 'min_volatility', 'efficient_risk'.

    Returns
    -------
    weights : Series
        Optimal portfolio weights.
    metrics : dict
        Performance metrics for the optimal portfolio.
    """
    clean_prices, _ = _prepare_data(prices, returns)
    mu, S = _build_mu_and_cov(clean_prices)

    try:
        ef = EfficientFrontier(mu, S)

        if strategy == "max_sharpe":
            ef.max_sharpe(risk_free_rate=risk_free_rate)
        elif strategy == "min_volatility":
            ef.min_volatility()
        elif strategy == "efficient_risk":
            ef.efficient_risk(target_volatility=0.15)
        else:
            raise PortfolioOptimizationError(f"Unknown strategy: {strategy}")

        cleaned = dict(zip(mu.index, ef.weights))
        perf = ef.portfolio_performance(risk_free_rate=risk_free_rate, verbose=False)
    except PortfolioOptimizationError:
        raise
    except Exception as exc:
        raise PortfolioOptimizationError(
            f"Optimization solver failed: {exc}"
        ) from exc

    metrics = {
        "expected_annual_return": float(perf[0]),
        "annual_volatility": float(perf[1]),
        "sharpe_ratio": float(perf[2]),
    }
    return pd.Series(cleaned), metrics


def efficient_frontier_figure(
    prices: pd.DataFrame,
    returns: pd.DataFrame,
    risk_free_rate: float = 0.02,
    n_points: int = 40,
) -> go.Figure:
    """Plot the efficient frontier with max-Sharpe and min-volatility markers."""
    clean_prices, _ = _prepare_data(prices, returns)
    mu, S = _build_mu_and_cov(clean_prices)

    ef_max = EfficientFrontier(mu, S)
    ef_min = EfficientFrontier(mu, S)

    try:
        ef_max.max_sharpe(risk_free_rate=risk_free_rate)
        ef_min.min_volatility()
        max_ret, max_vol, _ = ef_max.portfolio_performance(risk_free_rate=risk_free_rate)
        min_ret, min_vol, _ = ef_min.portfolio_performance(risk_free_rate=risk_free_rate)
    except Exception as exc:
        raise PortfolioOptimizationError(
            f"Could not compute frontier endpoints: {exc}"
        ) from exc

    if min_vol <= 0 or max_vol <= min_vol:
        raise PortfolioOptimizationError(
            "Invalid volatility range for efficient frontier plot."
        )

    target_vols = np.linspace(min_vol * 1.01, max_vol * 0.99, n_points)
    frontier_rets: list[float] = []
    frontier_vols: list[float] = []

    for vol in target_vols:
        try:
            ef_tmp = EfficientFrontier(mu, S)
            ef_tmp.efficient_risk(target_volatility=float(vol))
            ret, vol_out, _ = ef_tmp.portfolio_performance(risk_free_rate=risk_free_rate)
            frontier_rets.append(ret)
            frontier_vols.append(vol_out)
        except Exception:
            continue

    if not frontier_vols:
        raise PortfolioOptimizationError(
            "Could not compute any efficient frontier points."
        )

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=frontier_vols,
            y=frontier_rets,
            mode="lines",
            name=t("efficient_frontier"),
            line=dict(color="#2563eb", width=2),
        )
    )

    fig.add_trace(
        go.Scatter(
            x=[max_vol],
            y=[max_ret],
            mode="markers+text",
            name=t("max_sharpe"),
            text=[t("max_sharpe")],
            textposition="top left",
            marker=dict(size=14, color="#16a34a", symbol="star"),
        )
    )

    fig.add_trace(
        go.Scatter(
            x=[min_vol],
            y=[min_ret],
            mode="markers+text",
            name=t("min_volatility"),
            text=[t("min_vol")],
            textposition="bottom center",
            marker=dict(size=14, color="#dc2626", symbol="diamond"),
        )
    )

    fig.update_layout(
        title=t("efficient_frontier"),
        xaxis_title=t("annual_volatility"),
        yaxis_title=t("expected_annual_return"),
        template="plotly_white",
        height=500,
        legend=dict(x=0.02, y=0.98),
    )
    return fig


def weights_bar_chart(weights: pd.Series) -> go.Figure:
    """Bar chart of portfolio weights."""
    active = weights[weights > 0.001].sort_values(ascending=True)
    fig = go.Figure(
        go.Bar(
            x=active.values,
            y=active.index,
            orientation="h",
            marker_color="#2563eb",
            text=[f"{w:.1%}" for w in active.values],
            textposition="outside",
            cliponaxis=False,
        )
    )
    fig.update_layout(
        title=t("optimal_weights"),
        xaxis_title=t("weight"),
        yaxis_title=t("ticker"),
        height=max(300, 40 * len(active)),
        template="plotly_white",
        xaxis_range=[0, float(active.max()) * 1.25] if not active.empty else [0, 1],
    )
    return fig


def discrete_allocation(
    weights: pd.Series,
    prices: pd.DataFrame,
    total_portfolio_value: float,
) -> pd.DataFrame:
    """Convert fractional weights to a discrete share allocation."""
    latest = get_latest_prices(prices)
    da = DiscreteAllocation(
        weights.to_dict(),
        latest,
        total_portfolio_value=total_portfolio_value,
    )
    active_prices = latest.reindex(weights[weights > 0].index)
    if active_prices.empty or active_prices.min() > total_portfolio_value:
        allocation, leftover = {}, total_portfolio_value
    else:
        allocation, leftover = da.greedy_portfolio()
    rows = [
        {"Ticker": t, "Shares": s, "Price": latest[t], "Value": s * latest[t]}
        for t, s in allocation.items()
    ]
    df = pd.DataFrame(rows, columns=['Ticker', 'Shares', 'Price', 'Value'])
    if not df.empty:
        df["Weight %"] = (df["Value"] / total_portfolio_value * 100).round(2)
    df.loc[len(df)] = {
        "Ticker": t("cash_leftover"),
        "Shares": np.nan,
        "Price": np.nan,
        "Value": leftover,
        "Weight %": round(leftover / total_portfolio_value * 100, 2),
    }
    return df.rename(
        columns={
            "Ticker": t("ticker"),
            "Shares": t("shares"),
            "Price": t("price"),
            "Value": t("value"),
            "Weight %": t("weight_pct"),
        }
    )
