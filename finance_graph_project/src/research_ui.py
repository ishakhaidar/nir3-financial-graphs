"""Bilingual comparison UI; expensive evaluation runs only on explicit request."""
import hashlib
import io
import json
from zipfile import ZipFile

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from src.backtest import METHODS, walk_forward
from src.dynamic_ui import tr
from src.graph_portfolio import GraphOptimizationError, fit_graph_portfolio


def method_labels():
    return dict(zip(METHODS, [tr('Equal weight', 'Равные веса'),
                             tr('Markowitz minimum variance', 'Марковиц: минимум дисперсии'),
                             tr('Graph-aware minimum variance', 'Минимум дисперсии с графом')]))


def export_bundle(result, source, digest):
    buffer = io.BytesIO()
    with ZipFile(buffer, 'w') as archive:
        for name in ('daily', 'weights', 'rebalances', 'metrics'):
            frame = getattr(result, name)
            archive.writestr(name + '.csv', frame.to_csv(index=name == 'metrics').encode('utf-8-sig'))
        archive.writestr('config.json', json.dumps(dict(result.config, data_source=source,
                            panel_sha256=digest, scientific_evidence=False), ensure_ascii=False, indent=2))
    return buffer.getvalue()


def render_research(returns, source, threshold, risk_free_rate):
    st.subheader(tr('Graph portfolio and chronological comparison', 'Графовый портфель и хронологическое сравнение'))
    st.info(tr('NIR-3 evaluation capability. Full empirical experiments are planned for semester 4.',
               'Средство проверки НИР-3. Полные эмпирические эксперименты запланированы на 4-й семестр.'))
    st.caption(tr('Fixed common universe; annualized Ledoit–Wolf covariance; long-only, fully invested portfolios. No expected-return fitting in this comparison.',
                  'Общий фиксированный набор активов; годовая ковариация Ledoit–Wolf; веса неотрицательны, сумма равна 1. Прогноз доходности в этом сравнении не используется.'))
    if len(returns) < 22:
        st.warning(tr('Need at least 22 aligned observations.', 'Нужно не менее 22 согласованных наблюдений.'))
        return
    c1, c2, c3 = st.columns(3)
    window = c1.number_input(tr('Training window', 'Обучающее окно'), min_value=20,
                             max_value=min(504, len(returns) - 2), value=min(60, len(returns) - 2), key='research_window')
    penalty = c2.number_input(tr('Graph penalty λ', 'Графовый штраф λ'), min_value=0., max_value=100., value=1., step=.1, key='graph_penalty')
    graph_threshold = c3.slider(tr('Optimization graph threshold |ρ|', 'Порог графа оптимизации |ρ|'), 0., 1., float(threshold), .05, key='research_threshold')
    labels = method_labels()
    try:
        train = returns.iloc[-int(window):]
        fits = {m: fit_graph_portfolio(train, m, penalty, graph_threshold) for m in METHODS}
    except (ValueError, GraphOptimizationError) as exc:
        st.error(tr('Cannot fit comparison: ', 'Не удалось рассчитать сравнение: ') + str(exc))
        return
    st.markdown(tr('**Latest training window: in-sample risk estimates**', '**Последнее обучающее окно: оценки риска внутри выборки**'))
    st.caption(f'{train.index[0]:%Y-%m-%d} — {train.index[-1]:%Y-%m-%d}')
    weights = pd.DataFrame({labels[m]: f.weights for m, f in fits.items()})
    st.plotly_chart(px.bar(weights, barmode='group', labels={'value':tr('Weight', 'Вес'),
                      'variable':tr('Method', 'Метод'), 'index':tr('Asset', 'Актив')}).update_layout(
                          height=420, legend=dict(orientation='h', y=1.2, font=dict(size=10)),
                          margin=dict(l=20, r=20, t=90, b=40)), width='stretch', key='comparison_weights')
    st.dataframe(weights.T.style.format('{:.2%}'), width='stretch')
    for col, (method, fit) in zip(st.columns(3), fits.items()):
        col.metric(labels[method], f'{np.sqrt(fit.variance):.2%}', help=tr('Estimated annual volatility', 'Оценка годовой волатильности'))
    graph_fit = fits['graph']
    st.caption(tr(f'Graph: {graph_fit.snapshot.graph.number_of_edges()} edges, {len(graph_fit.exposure)} communities. A single community makes the penalty constant.',
                  f'Граф: {graph_fit.snapshot.graph.number_of_edges()} рёбер, {len(graph_fit.exposure)} сообществ. При одном сообществе штраф постоянен.'))
    with st.expander(tr('Objective and interpretation', 'Целевая функция и интерпретация')):
        st.latex(r'\min_{w\geq0,\;\mathbf{1}^{T}w=1}\quad w^{T}\widehat\Sigma w+\lambda s\,w^{T}Qw')
        st.write(tr('B[c,i]=1/√|c| for assets in community c; Q=(n/K)BᵀB; s=tr(Σ)/n. Communities use absolute correlations, including negative links. This is a proposed method, with no established superiority.',
                    'B[c,i]=1/√|c| для активов сообщества c; Q=(n/K)BᵀB; s=tr(Σ)/n. Сообщества используют модуль корреляции, включая отрицательные связи. Это предлагаемый метод; его превосходство не установлено.'))
    st.download_button(tr('Export latest weights (CSV)', 'Скачать текущие веса (CSV)'), weights.to_csv().encode('utf-8-sig'), 'comparison_weights.csv', 'text/csv')
    st.subheader(tr('Walk-forward evaluation', 'Хронологический бэктест'))
    c1, c2, c3 = st.columns(3)
    rebalance = c1.number_input(tr('Rebalance every (observations)', 'Ребалансировка каждые (наблюдений)'), 1, 252, 20, key='rebalance')
    cost = c2.number_input(tr('Cost per traded notional (bps)', 'Издержки от оборота (б.п.)'), 0., 1000., 10., 1., key='cost_bps')
    lag = c3.number_input(tr('Execution lag (closes)', 'Задержка исполнения (закрытий)'), 1, 5, 1, key='execution_lag')
    st.caption(tr('Signal at close t → execution at close t+lag → returns afterwards. Initial cash allocation is charged; subsequent turnover uses drifted weights. No final liquidation. Sharpe uses the sidebar annual risk-free rate.',
                  'Сигнал на закрытии t → исполнение на закрытии t+lag → последующие доходности. Начальная покупка облагается издержками; далее оборот считается от дрейфующих весов. Финальная ликвидация не моделируется. Для Sharpe используется годовая ставка из боковой панели.'))
    digest = hashlib.sha256(returns.to_csv().encode()).hexdigest()
    signature = (digest, source, int(window), int(rebalance), penalty, graph_threshold, cost, int(lag), risk_free_rate)
    if st.button(tr('Run chronological comparison', 'Выполнить хронологическое сравнение'), type='primary', key='run_backtest'):
        try:
            with st.spinner(tr('Evaluating past windows…', 'Расчёт последовательности окон…')):
                result = walk_forward(returns, int(window), int(rebalance), penalty, graph_threshold,
                                      cost, int(lag), risk_free_rate=risk_free_rate)
            st.session_state['research_result'] = (signature, result)
        except ValueError as exc:
            st.session_state.pop('research_result', None)
            st.error(tr('Evaluation failed: ', 'Ошибка расчёта: ') + str(exc))
    stored = st.session_state.get('research_result')
    if not stored:
        return
    old_signature, result = stored
    if old_signature != signature:
        st.warning(tr('Settings or data changed. Run the comparison again.', 'Данные или параметры изменились. Повторите расчёт сравнения.'))
        return
    st.warning(tr('Synthetic smoke test only.' if source == 'demo' else 'Exploratory run; not a controlled scientific experiment.',
                  'Только техническая проверка на синтетических данных.' if source == 'demo' else 'Пробный расчёт; не контролируемый научный эксперимент.'))
    plotted = result.daily.assign(method=result.daily.method.map(labels))
    st.plotly_chart(px.line(plotted, x='date', y='wealth', color='method',
                    labels={'date':tr('Date', 'Дата'), 'wealth':tr('Net NAV (initial = 1)', 'Капитал после издержек (начальный = 1)'),
                            'method':tr('Method', 'Метод')}), width='stretch', key='backtest_wealth')
    localized = {'observations':tr('Observations', 'Наблюдений'), 'total_return':tr('Total return', 'Полная доходность'),
                 'annual_return':tr('Annual return', 'Годовая доходность'), 'annual_volatility':tr('Annual volatility', 'Годовая волатильность'),
                 'sharpe':tr('Sharpe', 'Шарп'), 'max_drawdown':tr('Max drawdown', 'Макс. просадка'),
                 'total_turnover':tr('Total turnover', 'Суммарный оборот'), 'mean_turnover':tr('Mean turnover', 'Средний оборот'),
                 'total_cost':tr('Costs / initial NAV', 'Издержки / начальный капитал')}
    display_metrics = result.metrics.rename(index=labels, columns=localized).round(5)
    display_metrics.index.name = tr('Method', 'Метод')
    st.dataframe(display_metrics, width='stretch')
    st.caption(tr('Annualization = 252 observations/year. CAGR is geometric; Sharpe uses arithmetic daily excess returns. Undefined Sharpe is shown as missing. Short periods do not support inference.',
                  'Годовой масштаб = 252 наблюдения. Доходность годовая геометрическая; Sharpe рассчитан по средним дневным превышениям ставки. Неопределённый Sharpe показан пропуском. Короткий период не позволяет делать научные выводы.'))
    st.download_button(tr('Export evaluation (ZIP: CSV + config)', 'Скачать бэктест (ZIP: CSV + параметры)'),
                       export_bundle(result, source, digest), 'walk_forward.zip', 'application/zip')
