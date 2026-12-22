import networkx as nx
import numpy as np
import pandas as pd
import pytest

from src.dynamic_graph import demo_data, edge_table, history_table, node_table, rolling_graphs
from src.data_cleaning import clean_prices


def regime_data():
    rng = np.random.default_rng(42)
    a = rng.normal(size=120)
    b = rng.normal(size=120)
    return pd.DataFrame({'A':a, 'B':np.r_[a[:40], -a[40:80], b[80:]],
                         'C':b, 'D':np.ones(120)}, index=pd.bdate_range('2025-01-01', periods=120))


def test_known_regime_changes():
    s = rolling_graphs(regime_data(), 40, 40, .9)
    assert len(s) == 3
    assert s[0].graph['A']['B']['correlation'] == pytest.approx(1)
    assert s[1].graph['A']['B']['correlation'] == pytest.approx(-1)
    assert s[1].sign_changed == {('A','B')}
    assert s[2].removed == {('A','B')}
    assert s[2].added == {('B','C')}
    assert not s[0].added
    assert all(list(x.graph) == ['A','B','C','D'] for x in s)
    assert all(x.undefined_pairs == 3 for x in s)


def test_window_only_uses_past_observations():
    df = regime_data()
    modified = df.copy()
    modified.iloc[40:] *= -17
    a = rolling_graphs(df,40,40)[0]
    b = rolling_graphs(modified,40,40)[0]
    pd.testing.assert_frame_equal(a.correlation,b.correlation)
    assert a.start == df.index[0] and a.end == df.index[39]


def test_final_observation_included():
    df = regime_data().iloc[:93]
    s = rolling_graphs(df, 40, 15)
    assert [x.end for x in s] == [df.index[i] for i in [39,54,69,84,92]]
    assert s[-1].start == df.index[53]


def test_metrics_and_communities():
    s = rolling_graphs(regime_data(),40,40,.9)[0]
    row = history_table([s]).iloc[0]
    assert row.edges == 1 and row.density == pytest.approx(1/6)
    assert row.avg_degree == .5 and row.components == 3
    table = node_table(s).set_index('asset')
    assert table.loc['A','centrality'] == pytest.approx(1/3)
    assert table.loc['A','community'] == table.loc['B','community']
    assert table.loc['D','degree'] == 0
    assert len(edge_table(s)) == 1


def test_no_edges_and_zero_variance():
    df = regime_data()[['A','D']]
    s = rolling_graphs(df,40,40,0)[0]
    assert not s.graph.edges and s.undefined_pairs == 1
    assert node_table(s).community.nunique() == 2
    assert edge_table(s).empty
    assert list(edge_table(s).columns) == ['asset_a','asset_b','correlation']


@pytest.mark.parametrize('kwargs', [{'window':2}, {'window':121}, {'step':0}, {'threshold':1.01}])
def test_invalid_parameters(kwargs):
    with pytest.raises(ValueError):
        rolling_graphs(regime_data(), **kwargs)


def test_invalid_data():
    df = regime_data()
    with pytest.raises(ValueError): rolling_graphs(df.iloc[::-1])
    with pytest.raises(ValueError): rolling_graphs(df[['A']])
    df.iloc[0,0] = np.inf
    with pytest.raises(ValueError): rolling_graphs(df)


def test_demo_reproducibility():
    p,r = demo_data()
    p2,r2 = demo_data()
    pd.testing.assert_frame_equal(r,r2)
    pd.testing.assert_frame_equal(p,p2)
    np.testing.assert_allclose(p.pct_change().dropna(), r, atol=1e-12)
    s = rolling_graphs(r,60,5,.5)
    assert len(s) == 41
    assert ('DEMO_A','DEMO_B') in s[0].graph.edges
    assert ('DEMO_B','DEMO_C') in s[-1].graph.edges
    assert ('DEMO_A','DEMO_B') not in s[-1].graph.edges


def test_price_cleaning_never_backfills_future():
    d = pd.bdate_range('2025-01-01', periods=40)
    p = pd.DataFrame({'A':np.arange(100.,140.), 'B':np.arange(200.,240.)}, index=d)
    p.loc[d[0],'B'] = np.nan
    out = clean_prices(p)
    assert out.index[0] == d[1]
