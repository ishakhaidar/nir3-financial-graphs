"""Network graph visualization of stock correlations."""

import networkx as nx
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src.i18n import t


def build_correlation_graph(
    corr: pd.DataFrame,
    threshold: float,
) -> nx.Graph:
    """
    Build an undirected graph where edges connect pairs with |correlation| >= threshold.
    Edge weight = absolute correlation; sign stored as attribute.
    """
    G = nx.Graph()
    tickers = corr.columns.tolist()
    G.add_nodes_from(tickers)

    for i, a in enumerate(tickers):
        for j in range(i + 1, len(tickers)):
            b = tickers[j]
            value = corr.loc[a, b]
            if abs(value) >= threshold:
                G.add_edge(a, b, weight=abs(value), correlation=value)

    return G


def _spring_layout_positions(G: nx.Graph, seed: int = 42) -> dict:
    """Compute 2-D node positions using a spring layout."""
    if G.number_of_nodes() == 0:
        return {}
    return nx.spring_layout(G, seed=seed, k=1.5 / max(np.sqrt(G.number_of_nodes()), 1))


def correlation_network_figure(
    G: nx.Graph,
    corr: pd.DataFrame,
    threshold: float,
    positions: dict | None = None,
) -> go.Figure:
    """Render the correlation network as an interactive Plotly figure."""
    if G.number_of_nodes() == 0:
        fig = go.Figure()
        fig.update_layout(
            title=t("no_edges_threshold", threshold=threshold),
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
            height=600,
        )
        return fig

    pos = positions if positions is not None else _spring_layout_positions(G)
    tickers = list(G.nodes())

    node_x = [pos[n][0] for n in tickers]
    node_y = [pos[n][1] for n in tickers]
    node_text = [
        f"<b>{n}</b><br>{t('connections')}: {G.degree(n)}"
        for n in tickers
    ]

    edge_traces = []
    for u, v, data in G.edges(data=True):
        x0, y0 = pos[u]
        x1, y1 = pos[v]
        corr_val = data.get("correlation", 0.0)
        color = "rgba(46, 134, 71, 0.7)" if corr_val >= 0 else "rgba(198, 40, 40, 0.7)"
        edge_traces.append(
            go.Scatter(
                x=[x0, x1, None],
                y=[y0, y1, None],
                mode="lines",
                line=dict(width=1 + 4 * data.get("weight", 0.5), color=color),
                hoverinfo="text",
                hovertext=f"{u} – {v}<br>{t('corr_short')}: {corr_val:.3f}",
                showlegend=False,
            )
        )

    node_trace = go.Scatter(
        x=node_x,
        y=node_y,
        mode="markers+text",
        text=tickers,
        textposition="top center",
        textfont=dict(color='#172033', size=13),
        hovertext=node_text,
        hoverinfo="text",
        marker=dict(
            size=18 + 4 * np.array([G.degree(n) for n in tickers]),
            color=[G.degree(n) for n in tickers],
            colorscale="Viridis",
            showscale=True,
            colorbar=dict(title=t("degree")),
            line=dict(width=1, color="white"),
        ),
        showlegend=False,
    )

    fig = go.Figure(data=edge_traces + [node_trace])
    fig.update_layout(
        title=t(
            "network_title",
            threshold=threshold,
            nodes=G.number_of_nodes(),
            edges=G.number_of_edges(),
        ),
        showlegend=False,
        hovermode="closest",
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        plot_bgcolor="white",
        height=460 if positions is not None else 600,
        margin=dict(l=20, r=20, t=60, b=20),
    )
    if positions is not None:
        fig.update_xaxes(range=[-1.3, 1.3], constrain="domain")
        fig.update_yaxes(range=[-1.3, 1.3], scaleanchor="x", scaleratio=1)
        fig.update_traces(selector=dict(mode="markers+text"), marker_cmin=0,
                          marker_cmax=max(len(tickers)-1, 1))
    return fig


def graph_metrics(G: nx.Graph) -> dict:
    """Compute basic network statistics."""
    if G.number_of_nodes() == 0:
        return {"nodes": 0, "edges": 0, "density": 0.0, "avg_degree": 0.0}

    degrees = [d for _, d in G.degree()]
    return {
        "nodes": G.number_of_nodes(),
        "edges": G.number_of_edges(),
        "density": round(nx.density(G), 4),
        "avg_degree": round(float(np.mean(degrees)), 2),
        "components": nx.number_connected_components(G),
    }
