"""Streamlit presentation of rolling network analysis (Russian and English)."""
import networkx as nx
import plotly.express as px
import streamlit as st

from src.dynamic_graph import edge_table, history_table, node_table, rolling_graphs
from src.graph_viz import correlation_network_figure
from src.i18n import get_lang


def tr(en, ru):
    return ru if get_lang() == 'ru' else en


def render_dynamic(returns, threshold):
    st.subheader(tr('Dynamic graphs over time', 'Динамические графы во времени'))
    st.caption(tr('Pearson correlations of daily returns in moving windows. Edges: |ρ| ≥ threshold; green = positive, red = negative.',
                  'Корреляции Пирсона дневных доходностей в скользящих окнах. Рёбра: |ρ| ≥ порога; зелёные — положительные, красные — отрицательные.'))
    if len(returns) < 20:
        st.warning(tr('At least 20 aligned returns are required.', 'Необходимо не менее 20 наблюдений доходности.'))
        return
    c1, c2 = st.columns(2)
    with c1:
        window = st.number_input(tr('Window (observations)', 'Размер окна (наблюдений)'), min_value=20,
                                 max_value=min(252, len(returns)), value=min(60, len(returns)), step=1)
    with c2:
        step = st.number_input(tr('Step (observations)', 'Шаг окна (наблюдений)'), min_value=1, max_value=60, value=5)
    try:
        snapshots = rolling_graphs(returns, int(window), int(step), threshold)
    except ValueError as exc:
        st.error(str(exc))
        return
    dates = [s.end.strftime('%Y-%m-%d') for s in snapshots]
    if len(dates) == 1:
        selected = dates[0]
        st.info(tr('Only one window fits the selected data.', 'В выбранном диапазоне помещается только одно окно.'))
    else:
        selected = st.select_slider(tr('Window end date', 'Дата окончания окна'), options=dates, value=dates[-1])
    s = snapshots[dates.index(selected)]
    hist = history_table(snapshots)
    row = hist.iloc[dates.index(selected)]
    st.write(f"**{tr('Window', 'Период окна')}:** {s.start:%Y-%m-%d} — {s.end:%Y-%m-%d} · {tr('Observations','Наблюдений')}: {window}")
    cols = st.columns(4)
    for col, label, value in zip(cols, [tr('Edges','Рёбра'), tr('Density','Плотность'), tr('Components','Компоненты'), tr('Average degree','Средняя степень')],
                                  [int(row.edges), f'{row.density:.3f}', int(row.components), f'{row.avg_degree:.2f}']):
        col.metric(label, value)
    positions = nx.circular_layout(s.graph)  # fixed order and scale across all dates
    st.plotly_chart(correlation_network_figure(s.graph, s.correlation, threshold, positions=positions), width="stretch", key='rolling_network')
    st.caption(tr('Node positions are fixed to make windows comparable. Undefined correlations are excluded from edges; community analysis uses absolute correlations.',
                  'Позиции узлов фиксированы для сравнения окон. Неопределённые корреляции исключаются; сообщества выделяются по модулю корреляции.'))
    if s.undefined_pairs:
        st.warning(f"{tr('Undefined pairs','Неопределённые пары')}: {s.undefined_pairs}")
    st.subheader(tr('Network dynamics', 'Динамика характеристик сети'))
    st.plotly_chart(px.line(hist, x='end', y='density', markers=True, labels={'end':tr('Date','Дата'), 'density':tr('Density','Плотность')}).update_yaxes(range=[0,1.05]), width="stretch", key='rolling_density')
    labels = {'edges':tr('Edges','Рёбра'), 'added':tr('Added','Добавлено'), 'removed':tr('Removed','Удалено'), 'sign_changed':tr('Sign changes','Смена знака')}
    st.plotly_chart(px.line(hist.rename(columns=labels), x='end', y=list(labels.values()), labels={'end':tr('Date','Дата'), 'value':tr('Count','Количество'), 'variable':tr('Metric','Показатель')}), width="stretch", key='rolling_changes')
    st.subheader(tr('Changes vs previous snapshot','Изменения относительно предыдущего окна'))
    if dates.index(selected) == 0:
        st.caption(tr('First snapshot: no previous window.', 'Первое окно: сравнение отсутствует.'))
    else:
        for name, pairs in [(tr('Added edges','Добавленные рёбра'),s.added), (tr('Removed edges','Удалённые рёбра'),s.removed), (tr('Sign changes','Смена знака'),s.sign_changed)]:
            st.write(f"**{name} ({len(pairs)}):** " + (', '.join(f'{a} — {b}' for a,b in sorted(pairs)) or '—'))
    st.subheader(tr('Node metrics','Характеристики узлов'))
    nodes = node_table(s).rename(columns={'asset':tr('Asset','Актив'),'degree':tr('Degree','Степень'),'centrality':tr('Degree centrality','Центральность по степени'),'strength':tr('Weighted degree','Взвешенная степень'),'community':tr('Community','Сообщество')})
    st.dataframe(nodes.round(4), hide_index=True, width="stretch")
    st.caption(tr('Community numbers refer only to the selected window, not persistent group identities.', 'Номера сообществ относятся только к выбранному окну и не отслеживают идентичность групп во времени.'))
    st.subheader(tr('Current edges','Рёбра текущего окна'))
    st.dataframe(edge_table(s).rename(columns={'asset_a':tr('Asset A','Актив A'),'asset_b':tr('Asset B','Актив B'),'correlation':tr('Correlation','Корреляция')}).round(4), hide_index=True, width="stretch")
    st.download_button(tr('Export window metrics (CSV)','Скачать показатели окон (CSV)'), hist.to_csv(index=False).encode('utf-8-sig'), file_name='rolling_network_metrics.csv', mime='text/csv')
    st.download_button(tr('Export selected nodes (CSV)', 'Скачать узлы окна (CSV)'),
                       node_table(s).to_csv(index=False).encode('utf-8-sig'),
                       file_name=f'nodes_{selected}.csv', mime='text/csv')
    st.download_button(tr('Export selected edges (CSV)', 'Скачать рёбра окна (CSV)'),
                       edge_table(s).to_csv(index=False).encode('utf-8-sig'),
                       file_name=f'edges_{selected}.csv', mime='text/csv')
