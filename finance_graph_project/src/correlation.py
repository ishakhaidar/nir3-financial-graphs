"""Correlation analysis utilities."""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.data_cleaning import clean_returns
from src.i18n import t


def compute_correlation(returns: pd.DataFrame) -> pd.DataFrame:
    """Compute Pearson correlation matrix of returns."""
    clean = clean_returns(returns)
    corr = clean.corr()
    corr = corr.replace([np.inf, -np.inf], np.nan).fillna(0.0)
    for ticker in corr.columns:
        corr.loc[ticker, ticker] = 1.0
    return corr


def correlation_heatmap(corr: pd.DataFrame) -> go.Figure:
    """Build an interactive correlation heatmap."""
    fig = px.imshow(
        corr,
        text_auto=".2f",
        color_continuous_scale="RdBu_r",
        zmin=-1,
        zmax=1,
        aspect="auto",
        title=t("return_correlation_matrix"),
    )
    fig.update_layout(
        xaxis_title="",
        yaxis_title="",
        coloraxis_colorbar=dict(title=t("correlation")),
        height=500,
    )
    return fig


def top_correlations(corr: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Return the top N absolute pairwise correlations (excluding diagonal)."""
    pairs = []
    tickers = corr.columns.tolist()
    for i, a in enumerate(tickers):
        for j in range(i + 1, len(tickers)):
            b = tickers[j]
            pairs.append(
                {
                    "Ticker A": a,
                    "Ticker B": b,
                    "Correlation": corr.loc[a, b],
                    "Abs Correlation": abs(corr.loc[a, b]),
                }
            )
    df = pd.DataFrame(pairs, columns=['Ticker A', 'Ticker B', 'Correlation', 'Abs Correlation']).sort_values("Abs Correlation", ascending=False).head(n)
    df = df.drop(columns="Abs Correlation").reset_index(drop=True)
    return df.rename(
        columns={
            "Ticker A": t("ticker_a"),
            "Ticker B": t("ticker_b"),
            "Correlation": t("correlation"),
        }
    )
