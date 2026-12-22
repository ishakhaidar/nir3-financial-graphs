from datetime import date

import numpy as np
import pandas as pd
import pytest

from src.correlation import compute_correlation, correlation_heatmap, top_correlations
from src.data_loader import TickerLoadError, load_stock_data, parse_tickers
from src.dynamic_graph import demo_data
from src.graph_viz import build_correlation_graph, correlation_network_figure
from src.portfolio import (_build_mu_and_cov, discrete_allocation, efficient_frontier_figure,
                           optimize_portfolio)
from src.data_loader import market_session


@pytest.mark.parametrize('strategy', ['min_volatility', 'max_sharpe', 'efficient_risk'])
def test_existing_optimizers(strategy):
    prices, returns = demo_data()
    weights, metrics = optimize_portfolio(prices, returns, strategy, .02)
    assert weights.sum() == pytest.approx(1, abs=1e-7)
    assert (weights >= -1e-7).all()
    assert all(np.isfinite(v) for v in metrics.values())
    assert not discrete_allocation(weights, prices, 100000).empty


def test_existing_figures_and_empty_allocation():
    prices, returns = demo_data()
    corr = compute_correlation(returns)
    assert len(correlation_heatmap(corr).data)
    assert len(top_correlations(corr)) == 10
    graph = build_correlation_graph(corr, .5)
    assert len(correlation_network_figure(graph, corr, .5).data)
    assert len(efficient_frontier_figure(prices, returns, n_points=5).data) == 3
    allocation = discrete_allocation(pd.Series({'A':1.}), pd.DataFrame({'A':[1000000.]}), 1000.)
    assert len(allocation) == 1


def test_covariance_fallback_uses_returns_data(monkeypatch):
    prices, _ = demo_data()
    def fail(*a, **k): raise RuntimeError('forced')
    monkeypatch.setattr('src.portfolio.CovarianceShrinkage', fail)
    _, covariance = _build_mu_and_cov(prices)
    pd.testing.assert_frame_equal(covariance, prices.pct_change(fill_method=None).dropna().cov()*252)


def test_loader_partial_failure_duplicate_and_date_validation(monkeypatch):
    prices, _ = demo_data()
    def download(ticker, *args):
        if ticker == 'BAD': raise RuntimeError('offline')
        return prices.iloc[:, 0].rename(ticker)
    monkeypatch.setattr('src.data_loader._download_single_ticker', download)
    assert parse_tickers(' a, B, a, , ') == ['A', 'B']
    p, r, failed = load_stock_data(['A', 'BAD', 'B', 'A'], date(2025,1,1), date(2026,1,1))
    assert list(p.columns) == list(r.columns) == ['A', 'B']
    assert failed == ['BAD']
    with pytest.raises(TickerLoadError): load_stock_data(['A'], date(2026,1,1), date(2025,1,1))


def test_cyrillic_ca_path_preserves_tls_and_cleans_tempfile(tmp_path, monkeypatch):
    from pathlib import Path
    original = tmp_path / 'сертификат.pem'
    original.write_bytes(b'original CA bytes')
    monkeypatch.setattr('src.data_loader.certifi.where', lambda: str(original))
    observed = {}
    class FakeSession:
        def __init__(self, **kwargs):
            observed.update(kwargs)
            assert kwargs['verify'].isascii()
            assert Path(kwargs['verify']).read_bytes() == original.read_bytes()
        def __enter__(self): return self
        def __exit__(self, *args): pass
    monkeypatch.setattr('src.data_loader.requests.Session', FakeSession)
    with market_session():
        assert Path(observed['verify']).exists()
    assert not Path(observed['verify']).exists()
