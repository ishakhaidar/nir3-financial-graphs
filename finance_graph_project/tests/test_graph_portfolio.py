from types import SimpleNamespace

import networkx as nx
import numpy as np
import pandas as pd
import pytest

from src.dynamic_graph import demo_data, rolling_graphs
from src.graph_portfolio import (GraphOptimizationError, community_exposure,
                                 fit_graph_portfolio)


@pytest.mark.parametrize('method', ['equal_weight', 'min_variance', 'graph'])
@pytest.mark.parametrize('threshold', [0., .5, 1.])
def test_portfolio_constraints(method, threshold):
    returns = demo_data()[1].iloc[:60]
    fit = fit_graph_portfolio(returns, method, threshold=threshold)
    assert fit.weights.sum() == pytest.approx(1, abs=1e-10)
    assert (fit.weights >= 0).all() and np.isfinite(fit.weights).all()
    assert fit.variance >= 0 and np.linalg.eigvalsh(fit.covariance).min() >= -1e-10
    b = fit.exposure.to_numpy()
    q = len(fit.weights) / len(b) * b.T @ b
    assert np.trace(q) / len(fit.weights) == pytest.approx(1)
    assert np.linalg.eigvalsh(q).min() >= -1e-10


def test_zero_penalty_matches_baseline_exactly():
    returns = demo_data()[1]
    a = fit_graph_portfolio(returns, 'graph', penalty=0)
    b = fit_graph_portfolio(returns, 'min_variance')
    pd.testing.assert_series_equal(a.weights, b.weights, check_names=False)
    assert a.objective == b.objective


def test_graph_really_affects_weights_and_objective():
    returns = demo_data()[1].iloc[:80]
    baseline = fit_graph_portfolio(returns, 'min_variance')
    graph = fit_graph_portfolio(returns, 'graph', penalty=10)
    assert np.max(np.abs(graph.weights - baseline.weights)) > .01
    assert graph.graph_penalty < baseline.graph_penalty
    changed = fit_graph_portfolio(returns, 'graph', penalty=10, threshold=1)
    assert not np.allclose(graph.weights, changed.weights)
    assert graph.objective == pytest.approx(graph.variance + 10 * graph.scale * graph.graph_penalty)


def test_label_alignment_and_permutation():
    returns = demo_data()[1].iloc[:80]
    original = fit_graph_portfolio(returns, penalty=2)
    reordered = fit_graph_portfolio(returns[returns.columns[::-1]], penalty=2)
    np.testing.assert_allclose(original.weights, reordered.weights.reindex(original.weights.index), atol=1e-6)
    b = community_exposure(original.snapshot, list(returns.columns[::-1]))
    pd.testing.assert_frame_equal(b[returns.columns], original.exposure)
    with pytest.raises(GraphOptimizationError):
        community_exposure(original.snapshot, ['not_a_node', *returns.columns[1:]])


def test_constant_assets_and_one_community():
    returns = demo_data()[1].iloc[:30] * 0
    fit = fit_graph_portfolio(returns)
    np.testing.assert_allclose(fit.weights, .2)
    assert len(fit.exposure) == 5
    base = demo_data()[1].iloc[:60, 0]
    returns = pd.DataFrame({name: base for name in ['A', 'B', 'C']})
    # All pairwise correlations equal one: one community, constant penalty.
    a = fit_graph_portfolio(returns, threshold=0, penalty=10)
    b = fit_graph_portfolio(returns, method='min_variance', threshold=0)
    assert len(a.exposure) == 1
    np.testing.assert_allclose(a.weights, b.weights, atol=1e-6)


@pytest.mark.parametrize('kwargs', [{'penalty':-1}, {'penalty':np.nan}, {'threshold':np.inf},
                                  {'threshold':1.1}, {'method':'unknown'}, {'annualization':0},
                                  {'annualization':True}])
def test_invalid_settings(kwargs):
    with pytest.raises(ValueError):
        fit_graph_portfolio(demo_data()[1], **kwargs)


@pytest.mark.parametrize('bad', ['nan', 'inf', 'duplicate_dates', 'unsorted', 'duplicate_assets', 'one_asset', 'loss'])
def test_invalid_panels(bad):
    returns = demo_data()[1].iloc[:60].copy()
    if bad == 'nan': returns.iloc[0, 0] = np.nan
    if bad == 'inf': returns.iloc[0, 0] = np.inf
    if bad == 'loss': returns.iloc[0, 0] = -1
    if bad == 'duplicate_dates': returns.index = [returns.index[0]] * len(returns)
    if bad == 'unsorted': returns = returns.iloc[::-1]
    if bad == 'duplicate_assets': returns.columns = ['A'] * returns.shape[1]
    if bad == 'one_asset': returns = returns.iloc[:, :1]
    with pytest.raises(ValueError): fit_graph_portfolio(returns)


def test_solver_failure_is_explicit(monkeypatch):
    monkeypatch.setattr('src.graph_portfolio.minimize', lambda *a, **k:
                        SimpleNamespace(success=False, x=np.full(5, .2), message='forced failure'))
    with pytest.raises(GraphOptimizationError, match='forced failure'):
        fit_graph_portfolio(demo_data()[1])
