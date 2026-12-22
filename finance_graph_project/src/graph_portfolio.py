"""Past-window, long-only minimum variance with a PSD community penalty.

No UI, price cleaning, universe selection or future observations enter this module.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf

from src.dynamic_graph import Snapshot, node_table, rolling_graphs


class GraphOptimizationError(ValueError):
    """Invalid research input or unsuccessful numerical optimization."""


def validate_panel(returns: pd.DataFrame, min_rows: int = 3) -> None:
    if not isinstance(returns, pd.DataFrame) or len(returns) < min_rows:
        raise GraphOptimizationError(f'Need at least {min_rows} return observations.')
    if returns.shape[1] < 2 or not returns.columns.is_unique:
        raise GraphOptimizationError('Need at least two unique assets.')
    if not all(isinstance(a, str) and a for a in returns.columns):
        raise GraphOptimizationError('Asset labels must be nonempty strings.')
    dates = returns.index
    if (not isinstance(dates, pd.DatetimeIndex) or dates.hasnans
            or not dates.is_unique or not dates.is_monotonic_increasing):
        raise GraphOptimizationError('Dates must be unique, sorted timestamps.')
    try:
        values = returns.to_numpy(dtype=float)
    except (ValueError, TypeError) as exc:
        raise GraphOptimizationError('Returns must be numeric.') from exc
    if not np.isfinite(values).all() or (values <= -1).any():
        raise GraphOptimizationError('Returns must be finite and greater than -100%; no imputation is performed.')


def integer_parameter(value, name, minimum=1):
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)) or value < minimum:
        raise GraphOptimizationError(f'{name} must be an integer >= {minimum}.')


def community_exposure(snapshot: Snapshot, assets: list[str]) -> pd.DataFrame:
    """B[c,i]=1/sqrt(size(c)); columns explicitly aligned by asset label.

    Absolute-weight modularity communities, including singleton isolated nodes.
    Labels are local to the training window. B is invariant to community relabeling
    in the objective; negative links are treated as strength, not as hedges here.
    """
    if len(set(assets)) != len(assets) or set(snapshot.graph) != set(assets):
        raise GraphOptimizationError('Graph nodes and portfolio assets must match exactly.')
    membership = node_table(snapshot).set_index('asset')['community'].reindex(assets)
    groups = sorted(membership.unique())
    matrix = np.array([(membership.to_numpy() == group).astype(float) for group in groups])
    matrix /= np.sqrt(matrix.sum(axis=1))[:, None]
    return pd.DataFrame(matrix, index=pd.Index(groups, name='community'), columns=assets)


@dataclass
class GraphPortfolioResult:
    weights: pd.Series
    covariance: pd.DataFrame
    snapshot: Snapshot
    exposure: pd.DataFrame
    variance: float
    graph_penalty: float
    objective: float
    scale: float
    solver_message: str


def fit_graph_portfolio(returns: pd.DataFrame, method: str = 'graph',
                        penalty: float = 1.0, threshold: float = .5,
                        annualization: int = 252) -> GraphPortfolioResult:
    """Fit EW, matching Markowitz min-variance or graph-aware weights.

    min w'Cov w + penalty * s * w'Q w, w>=0, sum(w)=1.
    s=trace(Cov)/n (floor 1e-12), Q=(n/K) B'B, hence trace(Q)/n=1.
    All compared fits use the same annualized Ledoit-Wolf estimate. Numerical
    objective is divided by s. Lambda=0 takes the identical baseline solver path.
    A solver failure raises; it never silently changes the requested strategy.
    """
    validate_panel(returns)
    integer_parameter(annualization, 'annualization')
    if method not in {'equal_weight', 'min_variance', 'graph'}:
        raise GraphOptimizationError('Unknown comparison method.')
    if not np.isfinite(penalty) or penalty < 0:
        raise GraphOptimizationError('Penalty must be finite and nonnegative.')
    if not np.isfinite(threshold) or not 0 <= threshold <= 1:
        raise GraphOptimizationError('Threshold must be in [0, 1].')
    snapshot = rolling_graphs(returns, window=len(returns), threshold=threshold)[0]
    assets = list(returns.columns)
    cov = LedoitWolf().fit(returns.to_numpy(dtype=float)).covariance_ * annualization
    cov = (cov + cov.T) / 2
    n = len(assets)
    exposure = community_exposure(snapshot, assets)
    q = n / len(exposure) * (exposure.to_numpy().T @ exposure.to_numpy())
    scale = max(float(np.trace(cov) / n), 1e-12)
    effective_penalty = penalty if method == 'graph' else 0.
    hessian = cov / scale + effective_penalty * q
    initial = np.full(n, 1 / n)
    message = 'Equal weights; no solver required.'
    if method == 'equal_weight':
        weights = initial
    else:
        result = minimize(lambda w: float(w @ hessian @ w), initial,
                          jac=lambda w: 2 * hessian @ w, method='SLSQP',
                          bounds=[(0., 1.)] * n,
                          constraints=[{'type': 'eq', 'fun': lambda w: w.sum() - 1,
                                        'jac': lambda w: np.ones(n)}],
                          options={'ftol': 1e-12, 'maxiter': 1000})
        if (not result.success or not np.isfinite(result.x).all()
                or abs(result.x.sum() - 1) > 1e-7 or result.x.min() < -1e-8):
            raise GraphOptimizationError(f'Constrained solver failed: {result.message}')
        weights = np.clip(result.x, 0, 1)
        weights /= weights.sum()
        message = str(result.message)
    variance = float(weights @ cov @ weights)
    graph_penalty = float(weights @ q @ weights)
    return GraphPortfolioResult(pd.Series(weights, index=assets, name=method),
                                pd.DataFrame(cov, index=assets, columns=assets), snapshot,
                                exposure, variance, graph_penalty,
                                variance + effective_penalty * scale * graph_penalty,
                                scale, message)
