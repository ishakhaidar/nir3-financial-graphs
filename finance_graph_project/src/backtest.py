"""Chronological close-to-close walk-forward evaluation with explicit lag.

Fixed complete asset universe is supplied by the caller. No dropna, global
variance filtering, hyperparameter selection, or implicit fallback is allowed.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.graph_portfolio import (GraphOptimizationError, fit_graph_portfolio,
                                 integer_parameter, validate_panel)

METHODS = ('equal_weight', 'min_variance', 'graph')


@dataclass
class BacktestResult:
    daily: pd.DataFrame
    weights: pd.DataFrame
    rebalances: pd.DataFrame
    metrics: pd.DataFrame
    config: dict


def performance_metrics(daily: pd.DataFrame, rebalances: pd.DataFrame,
                        annualization=252, risk_free_rate=.0) -> pd.DataFrame:
    rows = []
    rf_daily = (1 + risk_free_rate) ** (1 / annualization) - 1
    for method, group in daily.groupby('method', sort=False):
        net = group.net_return.to_numpy()
        wealth = np.cumprod(1 + net)
        peaks = np.maximum.accumulate(np.r_[1., wealth])[1:]
        vol = np.std(net, ddof=1) * np.sqrt(annualization) if len(net) > 1 else np.nan
        sharpe = ((np.mean(net) - rf_daily) * annualization / vol
                  if np.isfinite(vol) and vol > 1e-12 else np.nan)
        trades = rebalances[rebalances.method == method]
        rows.append(dict(method=method, observations=len(net), total_return=wealth[-1] - 1,
                         annual_return=wealth[-1] ** (annualization / len(net)) - 1,
                         annual_volatility=vol, sharpe=sharpe,
                         max_drawdown=float(np.min(wealth / peaks - 1)),
                         total_turnover=trades.turnover.sum(),
                         mean_turnover=trades.turnover.mean(),
                         total_cost=group.cost.sum()))
    return pd.DataFrame(rows).set_index('method')


def walk_forward(returns: pd.DataFrame, window: int = 60, rebalance: int = 20,
                 penalty: float = 1., threshold: float = .5, cost_bps: float = 10.,
                 execution_lag: int = 1, annualization: int = 252,
                 risk_free_rate: float = .0) -> BacktestResult:
    """Train through t, execute at close t+lag, earn returns strictly afterwards.

    Default lag=1 deliberately avoids assuming fills at the signal's closing price.
    At execution, cost fraction = bps/10000 * sum(abs(target-drifted_weights)).
    Initial allocation is from cash (turnover=1). Costs reduce NAV; the next
    recorded return is (1-cost)*(1+gross)-1. Between rebalances shares are held,
    weights drift with relative returns. No final liquidation charge. Fractional
    shares, no taxes, slippage/impact only via the proportional cost assumption.
    """
    integer_parameter(window, 'window', 3)
    integer_parameter(rebalance, 'rebalance')
    integer_parameter(execution_lag, 'execution_lag')
    integer_parameter(annualization, 'annualization')
    validate_panel(returns, window + execution_lag + 1)
    if not np.isfinite(cost_bps) or not 0 <= cost_bps < 5000:
        raise GraphOptimizationError('Cost must be finite and in [0, 5000) bps.')
    if not np.isfinite(risk_free_rate) or risk_free_rate <= -1:
        raise GraphOptimizationError('Annual risk-free rate must be finite and > -1.')
    # Validate settings even for equal-weight; fail the comparison atomically.
    if not np.isfinite(penalty) or penalty < 0 or not np.isfinite(threshold) or not 0 <= threshold <= 1:
        raise GraphOptimizationError('Invalid graph penalty or threshold.')
    daily_rows, weight_rows, trade_rows = [], [], []
    assets = list(returns.columns)
    for method in METHODS:
        drift = np.zeros(len(assets))
        wealth = 1.
        for execution in range(window - 1 + execution_lag, len(returns) - 1, rebalance):
            train_stop = execution - execution_lag + 1  # exclusive
            train = returns.iloc[train_stop - window:train_stop]
            fit = fit_graph_portfolio(train, method, penalty, threshold, annualization)
            target = fit.weights.to_numpy()
            turnover = float(np.abs(target - drift).sum())
            cost = cost_bps / 10000 * turnover
            trade_rows.append(dict(method=method, train_start=train.index[0],
                                   signal_date=train.index[-1], execution_date=returns.index[execution],
                                   first_return_date=returns.index[execution + 1],
                                   turnover=turnover, cost_fraction=cost, cost_nav=wealth * cost,
                                   edges=fit.snapshot.graph.number_of_edges(),
                                   communities=len(fit.exposure), solver=fit.solver_message))
            weight_rows.append(dict(method=method, signal_date=train.index[-1],
                                    execution_date=returns.index[execution], **fit.weights.to_dict()))
            drift = target.copy()
            for position in range(execution + 1, min(execution + rebalance + 1, len(returns))):
                asset_returns = returns.iloc[position].to_numpy(dtype=float)
                gross = float(drift @ asset_returns)
                charged_cost = cost if position == execution + 1 else 0.
                cost_nav = wealth * charged_cost
                net = (1 - charged_cost) * (1 + gross) - 1
                wealth *= 1 + net
                daily_rows.append(dict(date=returns.index[position], method=method,
                                       gross_return=gross, net_return=net, cost=cost_nav, wealth=wealth))
                drift = drift * (1 + asset_returns) / (1 + gross)
    daily = pd.DataFrame(daily_rows)
    trades = pd.DataFrame(trade_rows)
    config = dict(window=window, rebalance=rebalance, penalty=penalty, threshold=threshold,
                  cost_bps=cost_bps, execution_lag=execution_lag, annualization=annualization,
                  risk_free_rate=risk_free_rate, assets=assets, covariance='LedoitWolf',
                  initial_nav=1., final_liquidation=False)
    return BacktestResult(daily, pd.DataFrame(weight_rows), trades,
                          performance_metrics(daily, trades, annualization, risk_free_rate), config)
