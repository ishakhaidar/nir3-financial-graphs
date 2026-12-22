"""Rolling Pearson correlation networks, independent of the UI and market API."""
from dataclasses import dataclass

import networkx as nx
import numpy as np
import pandas as pd


@dataclass
class Snapshot:
    start: pd.Timestamp
    end: pd.Timestamp
    correlation: pd.DataFrame
    graph: nx.Graph
    added: set[tuple[str, str]]
    removed: set[tuple[str, str]]
    sign_changed: set[tuple[str, str]]
    undefined_pairs: int


def rolling_graphs(returns: pd.DataFrame, window: int = 60,
                   step: int = 5, threshold: float = 0.5) -> list[Snapshot]:
    """Use exactly `window` aligned observations ending on each snapshot date.

    Include the last available observation even if the final step is shorter.
    Undefined correlations (constant series) never create edges. Nodes remain
    fixed across snapshots. Threshold refers to absolute Pearson correlation.
    """
    if isinstance(window, bool) or not isinstance(window, int) or window < 3:
        raise ValueError('window must be an integer >= 3')
    if isinstance(step, bool) or not isinstance(step, int) or step < 1:
        raise ValueError('step must be a positive integer')
    if not 0 <= threshold <= 1:
        raise ValueError('threshold must be in [0, 1]')
    if returns.shape[1] < 2 or not returns.columns.is_unique:
        raise ValueError('at least two uniquely named assets are required')
    if not all(isinstance(asset, str) and asset for asset in returns.columns):
        raise ValueError('asset names must be nonempty strings')
    if not isinstance(returns.index, pd.DatetimeIndex) or returns.index.hasnans or not returns.index.is_unique or not returns.index.is_monotonic_increasing:
        raise ValueError('dates must be unique and sorted')
    if len(returns) < window:
        raise ValueError('not enough observations for the selected window')
    if not np.isfinite(returns.to_numpy(dtype=float)).all():
        raise ValueError('returns must contain only finite values')
    ends = list(range(window, len(returns) + 1, step))
    if ends[-1] != len(returns):
        ends.append(len(returns))
    assets = list(returns.columns)
    snapshots = []
    previous: dict[tuple[str, str], float] | None = None
    for end in ends:
        sample = returns.iloc[end-window:end]
        corr = sample.corr(method='pearson').clip(-1, 1)
        graph = nx.Graph()
        graph.add_nodes_from(assets)
        current = {}
        undefined = 0
        for i, a in enumerate(assets):
            for b in assets[i+1:]:
                rho = float(corr.loc[a, b])
                if not np.isfinite(rho):
                    undefined += 1
                elif abs(rho) >= threshold:
                    graph.add_edge(a, b, weight=abs(rho), correlation=rho)
                    current[(a, b)] = rho
        if previous is None:
            added, removed, changed = set(), set(), set()
        else:
            added = current.keys() - previous.keys()
            removed = previous.keys() - current.keys()
            changed = {pair for pair in current.keys() & previous.keys()
                       if np.sign(current[pair]) * np.sign(previous[pair]) < 0}
        snapshots.append(Snapshot(sample.index[0], sample.index[-1], corr, graph,
                                  added, removed, changed, undefined))
        previous = current
    return snapshots


def history_table(snapshots: list[Snapshot]) -> pd.DataFrame:
    rows = []
    for s in snapshots:
        g = s.graph
        rows.append(dict(start=s.start, end=s.end, nodes=g.number_of_nodes(),
                         edges=g.number_of_edges(), density=nx.density(g),
                         avg_degree=2*g.number_of_edges()/g.number_of_nodes(),
                         components=nx.number_connected_components(g),
                         added=len(s.added), removed=len(s.removed),
                         sign_changed=len(s.sign_changed), undefined_pairs=s.undefined_pairs))
    return pd.DataFrame(rows)


def node_table(snapshot: Snapshot) -> pd.DataFrame:
    """Degree centrality and weighted strength; communities use |rho|."""
    g = snapshot.graph
    centrality = nx.degree_centrality(g)
    # Zero-weight links at threshold=0 are not informative for modularity.
    positive_weights = g.copy()
    positive_weights.remove_edges_from([(a, b) for a, b, d in g.edges(data=True) if d['weight'] <= 0])
    if positive_weights.number_of_edges():
        groups = list(nx.community.greedy_modularity_communities(positive_weights, weight='weight'))
    else:
        groups = [{n} for n in g.nodes]
    groups.sort(key=lambda group: min(group))
    membership = {n: i+1 for i, group in enumerate(groups) for n in group}
    return pd.DataFrame([dict(asset=n, degree=g.degree(n), centrality=centrality[n],
                              strength=g.degree(n, weight='weight'), community=membership[n])
                         for n in g.nodes]).sort_values(['centrality','asset'], ascending=[False, True])


def edge_table(snapshot: Snapshot) -> pd.DataFrame:
    rows = [dict(asset_a=a, asset_b=b, correlation=d['correlation'])
            for a,b,d in snapshot.graph.edges(data=True)]
    return pd.DataFrame(rows, columns=['asset_a','asset_b','correlation'])


def demo_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Deterministic synthetic data for offline demonstration, not market evidence."""
    rng = np.random.default_rng(2027)
    count = 260
    a, b, noise, c = rng.normal(0, .009, (4, count))
    series = np.where(np.arange(count) < count//2, a, b)
    values = np.column_stack([a, .9*series+.15*noise, b, c, -.8*a+.2*noise]) + .0007
    dates = pd.bdate_range('2025-01-02', periods=count+1)
    assets = ['DEMO_A','DEMO_B','DEMO_C','DEMO_D','DEMO_E']
    returns = pd.DataFrame(values, index=dates[1:], columns=assets)
    prices = pd.concat([pd.DataFrame([[100.]*len(assets)], index=dates[:1], columns=assets),
                        100*(1+returns).cumprod()])
    return prices, returns
