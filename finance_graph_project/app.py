"""Streamlit app for financial graph analysis and portfolio optimization."""

from datetime import date, timedelta

import plotly.express as px
import streamlit as st

from src.correlation import compute_correlation, correlation_heatmap, top_correlations
from src.data_cleaning import DataValidationError
from src.dynamic_graph import demo_data
from src.dynamic_ui import render_dynamic, tr
from src.data_loader import (
    TickerLoadError,
    load_stock_data,
    parse_tickers,
    summarize_prices,
)
from src.graph_viz import (
    build_correlation_graph,
    correlation_network_figure,
    graph_metrics,
)
from src.i18n import (
    LANGUAGE_LABELS,
    init_language,
    strategy_label,
    t,
    get_lang,
)
from src.portfolio import (
    PortfolioOptimizationError,
    discrete_allocation,
    efficient_frontier_figure,
    optimize_portfolio,
    weights_bar_chart,
)
from src.research_ui import render_research

DEFAULT_TICKERS = "AAPL, MSFT, GOOGL, AMZN, META, NVDA, JPM, V, UNH, XOM"
US_PRESET_TICKERS = DEFAULT_TICKERS
RU_PRESET_TICKERS = "SBER.ME, GAZP.ME, LKOH.ME, ROSN.ME"

TICKER_PRESETS = {
    "us": US_PRESET_TICKERS,
    "ru": RU_PRESET_TICKERS,
}

PRESET_LABEL_KEYS = {
    "us": "preset_us",
    "ru": "preset_ru",
    "custom": "preset_custom",
}


def uses_russian_tickers(tickers: list[str]) -> bool:
    """Return True if any ticker uses the Moscow Exchange .ME suffix."""
    return any(ticker.endswith(".ME") for ticker in tickers)


def _init_ticker_state() -> None:
    """Initialize ticker input and preset selection in session state."""
    if "tickers_raw" not in st.session_state:
        st.session_state["tickers_raw"] = US_PRESET_TICKERS
    if "ticker_preset" not in st.session_state:
        st.session_state["ticker_preset"] = "us"


st.set_page_config(
    page_title="Finance Graph Analyzer",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_language()
_init_ticker_state()


def render_ticker_input() -> str:
    """Render preset selector and ticker text area."""
    preset_labels = {key: t(label) for key, label in PRESET_LABEL_KEYS.items()}
    preset = st.sidebar.selectbox(
        t("ticker_preset_label"),
        options=list(PRESET_LABEL_KEYS.keys()),
        format_func=preset_labels.get,
        index=list(PRESET_LABEL_KEYS).index(st.session_state['ticker_preset']),
        key='ticker_preset_' + get_lang(),
    )
    st.session_state['ticker_preset'] = preset

    if preset in TICKER_PRESETS and st.session_state.get('_previous_preset') != preset:
        st.session_state["tickers_raw"] = TICKER_PRESETS[preset]
    st.session_state['_previous_preset'] = preset

    st.sidebar.caption(t("me_exchange_note"))
    return st.sidebar.text_area(
        t("stock_tickers"),
        height=100,
        key="tickers_raw",
    )


def render_language_selector() -> None:
    """Render the sidebar language selector."""
    st.sidebar.selectbox(
        t("language_label"),
        options=list(LANGUAGE_LABELS.keys()),
        format_func=lambda code: LANGUAGE_LABELS[code],
        key="language",
    )


def render_sidebar() -> dict:
    """Render sidebar controls and return user settings."""
    render_language_selector()
    st.sidebar.header(t("configuration"))

    tickers_raw = render_ticker_input()

    col1, col2 = st.sidebar.columns(2)
    with col1:
        start_date = st.date_input(
            t("start_date"),
            value=date.today() - timedelta(days=365 * 3),
        )
    with col2:
        end_date = st.date_input(t("end_date"), value=date.today())

    st.sidebar.subheader(t("graph_settings"))
    corr_threshold = st.sidebar.slider(
        t("corr_threshold"),
        min_value=0.0,
        max_value=1.0,
        value=0.5,
        step=0.05,
    )

    st.sidebar.subheader(t("portfolio_settings"))
    strategy_labels = {key: strategy_label(key) for key in ['max_sharpe', 'min_volatility', 'efficient_risk']}
    strategy = st.sidebar.selectbox(
        t("optimization_strategy"),
        options=["max_sharpe", "min_volatility", "efficient_risk"],
        format_func=strategy_labels.get,
    )
    risk_free_rate = st.sidebar.number_input(
        t("risk_free_rate"),
        min_value=0.0,
        max_value=0.15,
        value=0.04,
        step=0.005,
        format="%.3f",
    )
    portfolio_value = st.sidebar.number_input(
        t("portfolio_value"),
        min_value=1000,
        max_value=10_000_000,
        value=100_000,
        step=5000,
    )

    load_btn = st.sidebar.button(
        t("load_analyze"),
        type="primary",
        width="stretch",
    )

    demo_btn = st.sidebar.button(tr("Load synthetic demo", "Загрузить демонстрационные данные"))
    return {
        "demo_btn": demo_btn,
        "tickers_raw": tickers_raw,
        "start_date": start_date,
        "end_date": end_date,
        "corr_threshold": corr_threshold,
        "strategy": strategy,
        "risk_free_rate": risk_free_rate,
        "portfolio_value": portfolio_value,
        "load_btn": load_btn,
    }


def render_getting_started() -> None:
    """Render onboarding instructions in the active language."""
    button = t("load_analyze")
    st.markdown(
        f"""
        ### {t("getting_started_title")}
        1. {t("getting_started_step1")}
        2. {t("getting_started_step2")}
        3. {t("getting_started_step3")}
        4. {t("getting_started_step4")}
        5. {t("getting_started_step5", button=button)}
        """
    )


def main() -> None:
    st.title(t("app_title"))
    st.markdown(t("app_description"))

    settings = render_sidebar()

    if settings["demo_btn"]:
        prices, returns = demo_data()
        st.session_state["prices"] = prices
        st.session_state["returns"] = returns
        st.session_state["tickers"] = list(prices.columns)
        st.session_state["data_source"] = "demo"

    if settings["load_btn"]:
        tickers = parse_tickers(settings["tickers_raw"])
        ru_context = (
            st.session_state.get("ticker_preset") == "ru"
            or uses_russian_tickers(tickers)
        )
        try:
            with st.spinner(t("downloading")):
                prices, returns, failed_tickers = load_stock_data(
                    tickers,
                    settings["start_date"],
                    settings["end_date"],
                )
            prices = prices.loc[:, returns.columns]
            st.session_state["data_source"] = "market"
            st.session_state["prices"] = prices
            st.session_state["returns"] = returns
            st.session_state["tickers"] = list(prices.columns)
            if failed_tickers:
                if uses_russian_tickers(failed_tickers):
                    st.warning(t("ru_market_unavailable"))
                st.warning(t("tickers_partial_fail", failed=", ".join(failed_tickers)))
            st.success(
                t(
                    "loaded_success",
                    tickers=len(prices.columns),
                    days=len(prices),
                )
            )
        except (ValueError, DataValidationError, TickerLoadError) as exc:
            for key in ("prices", "returns", "tickers", "data_source"):
                st.session_state.pop(key, None)
            failed_tickers = getattr(exc, "failed_tickers", [])
            if ru_context:
                st.warning(t("ru_market_unavailable"))
                if failed_tickers:
                    st.warning(
                        t("tickers_partial_fail", failed=", ".join(failed_tickers))
                    )
            else:
                st.error(t("load_failed", error=exc))

    if "prices" not in st.session_state:
        st.info(t("configure_info", button=t("load_analyze")))
        render_getting_started()
        return

    prices = st.session_state["prices"]
    returns = st.session_state["returns"]
    corr = compute_correlation(returns)
    if st.session_state.get("data_source") == "demo":
        st.warning(tr("SYNTHETIC DEMO — not real market data or research evidence.", "СИНТЕТИЧЕСКИЕ ДАННЫЕ — не рыночные данные и не результаты исследования."))
    st.caption(f"{prices.index[0]:%Y-%m-%d} — {prices.index[-1]:%Y-%m-%d} | " + ", ".join(prices.columns))

    tab_overview, tab_corr, tab_graph, tab_dynamic, tab_research, tab_portfolio = st.tabs(
        [
            t("tab_overview"),
            t("tab_correlation"),
            t("tab_network"),
            tr("Dynamic graphs", "Динамические графы"),
            tr("Portfolio comparison", "Сравнение портфелей"),
            t("tab_portfolio"),
        ]
    )

    with tab_overview:
        st.subheader(t("price_history"))
        st.plotly_chart(
            px.line(
                prices,
                title=t("adjusted_close"),
                labels={"value": t("price_label"), "variable": t("ticker")},
            ).update_layout(height=450, legend=dict(orientation="h", y=-0.15)),
            width="stretch",
        )

        col_a, col_b = st.columns(2)
        with col_a:
            st.subheader(t("summary_statistics"))
            st.dataframe(summarize_prices(prices), width="stretch")
        with col_b:
            st.subheader(t("cumulative_returns"))
            cum_returns = (1 + returns).cumprod() - 1
            st.plotly_chart(
                px.line(
                    cum_returns * 100,
                    title=t("cumulative_returns_pct"),
                    labels={"value": t("return_pct"), "variable": t("ticker")},
                ).update_layout(height=350),
                width="stretch",
            )

    with tab_corr:
        st.subheader(t("correlation_analysis"))
        col1, col2 = st.columns([3, 2])
        with col1:
            st.plotly_chart(correlation_heatmap(corr), width="stretch")
        with col2:
            st.markdown(t("strongest_correlations"))
            st.dataframe(top_correlations(corr, n=15), width="stretch", hide_index=True)

        st.markdown(t("full_correlation_matrix"))
        st.dataframe(corr.style.background_gradient(cmap="RdBu_r", vmin=-1, vmax=1))

    with tab_graph:
        st.subheader(tr("Static correlation network", "Статический граф корреляций"))
        threshold = settings["corr_threshold"]
        G = build_correlation_graph(corr, threshold)

        metrics = graph_metrics(G)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric(t("nodes"), metrics["nodes"])
        m2.metric(t("edges"), metrics["edges"])
        m3.metric(t("density"), metrics["density"])
        m4.metric(t("avg_degree"), metrics["avg_degree"])

        st.plotly_chart(
            correlation_network_figure(G, corr, threshold),
            width="stretch",
        )

        st.caption(t("network_caption"))

    with tab_dynamic:
        render_dynamic(returns, settings["corr_threshold"])

    with tab_research:
        render_research(returns, st.session_state.get('data_source', 'unknown'),
                        settings['corr_threshold'], settings['risk_free_rate'])

    with tab_portfolio:
        st.subheader(t("portfolio_optimization"))

        try:
            weights, metrics = optimize_portfolio(
                prices,
                returns,
                settings["strategy"],
                settings["risk_free_rate"],
            )
        except PortfolioOptimizationError as exc:
            st.error(t("optimization_failed", error=exc))
            st.info(t("optimization_hint"))
            return

        c1, c2, c3 = st.columns(3)
        c1.metric(t("expected_return"), f"{metrics['expected_annual_return']:.2%}")
        c2.metric(t("annual_volatility"), f"{metrics['annual_volatility']:.2%}")
        c3.metric(t("sharpe_ratio"), f"{metrics['sharpe_ratio']:.3f}")

        col_left, col_right = st.columns(2)
        with col_left:
            st.plotly_chart(weights_bar_chart(weights), width="stretch")
        with col_right:
            try:
                st.plotly_chart(
                    efficient_frontier_figure(
                        prices, returns, settings["risk_free_rate"]
                    ),
                    width="stretch",
                )
            except PortfolioOptimizationError as exc:
                st.warning(t("frontier_unavailable", error=exc))

        st.subheader(t("discrete_allocation"))
        alloc_df = discrete_allocation(weights, prices, settings["portfolio_value"])
        st.dataframe(alloc_df, width="stretch", hide_index=True)


if __name__ == "__main__":
    main()
