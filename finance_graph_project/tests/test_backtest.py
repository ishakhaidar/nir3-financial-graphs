import numpy as np
import pandas as pd
import pytest

from src.backtest import performance_metrics, walk_forward
from src.dynamic_graph import demo_data


def test_chronology_common_dates_and_weights():
    returns = demo_data()[1].iloc[:112]
    result = walk_forward(returns, window=40, rebalance=17, execution_lag=2)
    trades = result.rebalances
    assert (trades.signal_date < trades.execution_date).all()
    assert (trades.execution_date < trades.first_return_date).all()
    assert all(result.daily.groupby('method').size() == 70)
    assert result.daily.date.min() == returns.index[42]
    for _, group in result.daily.groupby('method'):
        assert group.date.is_unique
        assert group.date.tolist() == list(returns.index[42:])
    weights = result.weights[returns.columns]
    np.testing.assert_allclose(weights.sum(axis=1), 1)
    assert (weights >= 0).all().all()


def test_future_mutation_does_not_change_previous_fits_or_nav():
    returns = demo_data()[1].iloc[:150]
    changed = returns.copy()
    changed.iloc[100:] = changed.iloc[100:] * -3 + .005
    a = walk_forward(returns, 40, 15)
    b = walk_forward(changed, 40, 15)
    cutoff = returns.index[100]
    pd.testing.assert_frame_equal(a.weights[a.weights.signal_date < cutoff], b.weights[b.weights.signal_date < cutoff])
    pd.testing.assert_frame_equal(a.daily[a.daily.date < cutoff], b.daily[b.daily.date < cutoff])
    # Appending future dates must not move existing rebalance dates/holdings.
    prefix = walk_forward(returns.iloc[:100], 40, 15)
    pd.testing.assert_frame_equal(prefix.weights, a.weights[a.weights.execution_date < returns.index[99]].reset_index(drop=True))


def test_zero_penalty_entire_net_path_matches():
    result = walk_forward(demo_data()[1].iloc[:100], window=30, penalty=0)
    a = result.daily.query("method == 'min_variance'").drop(columns='method').reset_index(drop=True)
    b = result.daily.query("method == 'graph'").drop(columns='method').reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b)


def test_exact_drift_turnover_cost_and_nav():
    # Training data is irrelevant for equal weights; first held return is row 4.
    returns = pd.DataFrame({'A':[0,0,0,0,.1,0,0,0], 'B':[0,0,0,0,0,0,0,0]},
                           index=pd.bdate_range('2025-01-01', periods=8), dtype=float)
    result = walk_forward(returns, window=3, rebalance=2, cost_bps=100)
    ew = result.daily.query("method == 'equal_weight'")
    trades = result.rebalances.query("method == 'equal_weight'")
    assert trades.turnover.iloc[0] == pytest.approx(1)
    assert ew.net_return.iloc[0] == pytest.approx(.99 * 1.05 - 1)
    # After +10% in A, weights are .55/1.05 and .5/1.05; no daily reset.
    second_turnover = abs(.5 - .55/1.05) + abs(.5 - .5/1.05)
    assert trades.turnover.iloc[1] == pytest.approx(second_turnover)
    assert ew.wealth.iloc[-1] == pytest.approx(.99 * 1.05 * (1 - .01 * second_turnover))
    assert result.metrics.loc['equal_weight', 'total_cost'] == pytest.approx(.01 + .99*1.05*.01*second_turnover)


def test_costs_reduce_wealth_without_affecting_targets():
    returns = demo_data()[1].iloc[:120]
    a = walk_forward(returns, cost_bps=0)
    b = walk_forward(returns, cost_bps=50)
    pd.testing.assert_frame_equal(a.weights, b.weights)
    assert (a.daily.groupby('method').wealth.last() > b.daily.groupby('method').wealth.last()).all()


def test_metrics_include_initial_nav_drawdown_and_undefined_sharpe():
    dates = pd.bdate_range('2025-01-01', periods=2)
    daily = pd.DataFrame(dict(date=dates, method='x', net_return=[-.1, .1], cost=0))
    trades = pd.DataFrame(dict(method=['x'], turnover=[1.]))
    row = performance_metrics(daily, trades).loc['x']
    assert row.max_drawdown == pytest.approx(-.1)
    assert row.total_return == pytest.approx(-.01)
    assert row.annual_return == pytest.approx(.99**126 - 1)
    daily['net_return'] = 0.
    assert np.isnan(performance_metrics(daily, trades).loc['x', 'sharpe'])


@pytest.mark.parametrize('kwargs', [{'window':2}, {'window':300}, {'rebalance':0}, {'rebalance':1.5},
                                  {'cost_bps':-1}, {'cost_bps':np.nan}, {'cost_bps':5000},
                                  {'execution_lag':0}, {'risk_free_rate':-1}, {'threshold':np.nan}])
def test_invalid_settings(kwargs):
    with pytest.raises(ValueError): walk_forward(demo_data()[1], **kwargs)


def test_minimal_evaluation_and_long_rebalance():
    returns = demo_data()[1].iloc[:62]
    result = walk_forward(returns, window=60, rebalance=1000)
    assert len(result.daily) == 3
    assert len(result.rebalances) == 3
    assert result.metrics.sharpe.isna().all()
