"""Internationalization support for the Streamlit app."""

from __future__ import annotations

import streamlit as st

DEFAULT_LANG = "ru"

LANGUAGE_LABELS = {
    "en": "English",
    "ru": "Русский",
}

TRANSLATIONS: dict[str, dict[str, str]] = {
    "page_title": {
        "en": "Finance Graph Analyzer",
        "ru": "Анализатор финансовых графов",
    },
    "language_label": {"en": "Language", "ru": "Язык"},
    "app_title": {
        "en": "📈 Finance Graph Analyzer",
        "ru": "📈 Анализатор финансовых графов",
    },
    "app_description": {
        "en": "Analyze stock correlations as an interactive network graph "
        "and optimize portfolios with **PyPortfolioOpt**.",
        "ru": "Анализируйте корреляции акций в виде интерактивного графа сети "
        "и оптимизируйте портфели с помощью **PyPortfolioOpt**.",
    },
    "configuration": {"en": "Configuration", "ru": "Настройки"},
    "stock_tickers": {
        "en": "Stock Tickers (comma-separated)",
        "ru": "Тикеры акций (через запятую)",
    },
    "ticker_preset_label": {"en": "Market Preset", "ru": "Пресет рынка"},
    "preset_us": {"en": "US Market", "ru": "Рынок США"},
    "preset_ru": {
        "en": "Russian Market (experimental)",
        "ru": "Российский рынок (экспериментально)",
    },
    "preset_custom": {"en": "Custom", "ru": "Свой список"},
    "me_exchange_note": {
        "en": ".ME = Moscow Exchange · experimental Yahoo Finance support",
        "ru": ".ME = Московская биржа · экспериментальная поддержка Yahoo Finance",
    },
    "ru_market_unavailable": {
        "en": "Russian market data may be unavailable from Yahoo Finance.",
        "ru": "Данные российского рынка могут быть недоступны через Yahoo Finance.",
    },
    "start_date": {"en": "Start Date", "ru": "Дата начала"},
    "end_date": {"en": "End Date", "ru": "Дата окончания"},
    "graph_settings": {"en": "Graph Settings", "ru": "Настройки графа"},
    "corr_threshold": {
        "en": "Correlation Threshold (|ρ|)",
        "ru": "Порог корреляции (|ρ|)",
    },
    "portfolio_settings": {"en": "Portfolio Settings", "ru": "Настройки портфеля"},
    "optimization_strategy": {
        "en": "Optimization Strategy",
        "ru": "Стратегия оптимизации",
    },
    "strategy_max_sharpe": {
        "en": "Maximum Sharpe Ratio",
        "ru": "Максимальный коэффициент Sharpe",
    },
    "strategy_min_volatility": {
        "en": "Minimum Volatility",
        "ru": "Минимальная волатильность",
    },
    "strategy_efficient_risk": {
        "en": "Efficient Risk (15% vol target)",
        "ru": "Эффективный риск (цель 15% вол.)",
    },
    "risk_free_rate": {
        "en": "Risk-Free Rate (annual)",
        "ru": "Безрисковая ставка (годовая)",
    },
    "portfolio_value": {
        "en": "Portfolio Value ($)",
        "ru": "Стоимость портфеля ($)",
    },
    "load_analyze": {"en": "Load & Analyze", "ru": "Загрузить и анализировать"},
    "downloading": {"en": "Downloading market data…", "ru": "Загрузка рыночных данных…"},
    "loaded_success": {
        "en": "Loaded {tickers} tickers, {days} trading days.",
        "ru": "Загружено {tickers} тикеров, {days} торговых дней.",
    },
    "load_failed": {
        "en": "Failed to load data: {error}",
        "ru": "Не удалось загрузить данные: {error}",
    },
    "tickers_partial_fail": {
        "en": "Could not load: {failed}. Analysis continues with the remaining tickers.",
        "ru": "Не удалось загрузить: {failed}. Анализ продолжается с оставшимися тикерами.",
    },
    "configure_info": {
        "en": "Configure tickers and date range in the sidebar, then click **{button}**.",
        "ru": "Настройте тикеры и диапазон дат на боковой панели, затем нажмите **{button}**.",
    },
    "getting_started_title": {"en": "Getting Started", "ru": "Начало работы"},
    "getting_started_step1": {
        "en": "Enter stock tickers (e.g. `AAPL, MSFT, GOOGL`)",
        "ru": "Введите тикеры акций (например, `AAPL, MSFT, GOOGL`)",
    },
    "getting_started_step2": {
        "en": "Select a date range",
        "ru": "Выберите диапазон дат",
    },
    "getting_started_step3": {
        "en": "Adjust the correlation threshold for the network graph",
        "ru": "Настройте порог корреляции для сетевого графа",
    },
    "getting_started_step4": {
        "en": "Choose a portfolio optimization strategy",
        "ru": "Выберите стратегию оптимизации портфеля",
    },
    "getting_started_step5": {
        "en": "Click **{button}**",
        "ru": "Нажмите **{button}**",
    },
    "tab_overview": {"en": "Overview", "ru": "Обзор"},
    "tab_correlation": {"en": "Correlation", "ru": "Корреляция"},
    "tab_network": {"en": "Network Graph", "ru": "Сетевой граф"},
    "tab_portfolio": {"en": "Portfolio Optimization", "ru": "Оптимизация портфеля"},
    "price_history": {"en": "Price History", "ru": "История цен"},
    "adjusted_close": {
        "en": "Adjusted Close Prices",
        "ru": "Скорректированные цены закрытия",
    },
    "price_label": {"en": "Price ($)", "ru": "Цена ($)"},
    "ticker": {"en": "Ticker", "ru": "Тикер"},
    "summary_statistics": {"en": "Summary Statistics", "ru": "Сводная статистика"},
    "cumulative_returns": {"en": "Cumulative Returns", "ru": "Накопленная доходность"},
    "cumulative_returns_pct": {
        "en": "Cumulative Returns (%)",
        "ru": "Накопленная доходность (%)",
    },
    "return_pct": {"en": "Return (%)", "ru": "Доходность (%)"},
    "correlation_analysis": {"en": "Correlation Analysis", "ru": "Анализ корреляций"},
    "strongest_correlations": {
        "en": "**Strongest Correlations**",
        "ru": "**Наиболее сильные корреляции**",
    },
    "full_correlation_matrix": {
        "en": "**Full Correlation Matrix**",
        "ru": "**Полная матрица корреляций**",
    },
    "dynamic_network": {
        "en": "Dynamic Correlation Network",
        "ru": "Динамическая сеть корреляций",
    },
    "nodes": {"en": "Nodes", "ru": "Узлы"},
    "edges": {"en": "Edges", "ru": "Рёбра"},
    "density": {"en": "Density", "ru": "Плотность"},
    "avg_degree": {"en": "Avg Degree", "ru": "Средняя степень"},
    "network_caption": {
        "en": "Green edges = positive correlation · Red edges = negative correlation · "
        "Edge width scales with |ρ|. Adjust the threshold in the sidebar to "
        "add or remove connections dynamically.",
        "ru": "Зелёные рёбра = положительная корреляция · Красные рёбра = отрицательная корреляция · "
        "Ширина ребра зависит от |ρ|. Настройте порог на боковой панели, чтобы "
        "динамически добавлять или удалять связи.",
    },
    "portfolio_optimization": {
        "en": "Portfolio Optimization",
        "ru": "Оптимизация портфеля",
    },
    "optimization_failed": {
        "en": "Optimization failed: {error}",
        "ru": "Оптимизация не удалась: {error}",
    },
    "optimization_hint": {
        "en": "Try loading a longer date range, removing tickers with sparse "
        "history, or using fewer symbols.",
        "ru": "Попробуйте загрузить более длинный период, удалить тикеры с редкой "
        "историей или использовать меньше символов.",
    },
    "expected_return": {"en": "Expected Return", "ru": "Ожидаемая доходность"},
    "annual_volatility": {"en": "Annual Volatility", "ru": "Годовая волатильность"},
    "sharpe_ratio": {"en": "Sharpe Ratio", "ru": "Коэффициент Sharpe"},
    "frontier_unavailable": {
        "en": "Efficient frontier unavailable: {error}",
        "ru": "Эффективная граница недоступна: {error}",
    },
    "discrete_allocation": {
        "en": "Discrete Allocation",
        "ru": "Дискретное распределение",
    },
    "return_correlation_matrix": {
        "en": "Return Correlation Matrix",
        "ru": "Матрица корреляции доходности",
    },
    "correlation": {"en": "Correlation", "ru": "Корреляция"},
    "ticker_a": {"en": "Ticker A", "ru": "Тикер A"},
    "ticker_b": {"en": "Ticker B", "ru": "Тикер B"},
    "no_edges_threshold": {
        "en": "No edges above threshold ({threshold:.2f})",
        "ru": "Нет рёбер выше порога ({threshold:.2f})",
    },
    "connections": {"en": "Connections", "ru": "Связи"},
    "corr_short": {"en": "Corr", "ru": "Корр."},
    "degree": {"en": "Degree", "ru": "Степень"},
    "network_title": {
        "en": "Correlation Network (|ρ| ≥ {threshold:.2f}) — {nodes} nodes, {edges} edges",
        "ru": "Сеть корреляций (|ρ| ≥ {threshold:.2f}) — {nodes} узлов, {edges} рёбер",
    },
    "efficient_frontier": {"en": "Efficient Frontier", "ru": "Эффективная граница"},
    "max_sharpe": {"en": "Max Sharpe", "ru": "Макс. Sharpe"},
    "min_vol": {"en": "Min Vol", "ru": "Мин. вол."},
    "min_volatility": {"en": "Min Volatility", "ru": "Мин. волатильность"},
    "expected_annual_return": {
        "en": "Expected Annual Return",
        "ru": "Ожидаемая годовая доходность",
    },
    "optimal_weights": {
        "en": "Optimal Portfolio Weights",
        "ru": "Оптимальные веса портфеля",
    },
    "weight": {"en": "Weight", "ru": "Вес"},
    "cash_leftover": {"en": "Cash (leftover)", "ru": "Остаток наличными"},
    "shares": {"en": "Shares", "ru": "Кол-во"},
    "price": {"en": "Price", "ru": "Цена"},
    "value": {"en": "Value", "ru": "Стоимость"},
    "weight_pct": {"en": "Weight %", "ru": "Доля %"},
    "stat_start": {"en": "Start", "ru": "Начало"},
    "stat_end": {"en": "End", "ru": "Конец"},
    "stat_min": {"en": "Min", "ru": "Мин"},
    "stat_max": {"en": "Max", "ru": "Макс"},
    "stat_mean": {"en": "Mean", "ru": "Среднее"},
    "stat_std_dev": {"en": "Std Dev", "ru": "Ст. откл."},
    "stat_total_return": {"en": "Total Return %", "ru": "Общая доходность %"},
}

STRATEGY_LABEL_KEYS = {
    "max_sharpe": "strategy_max_sharpe",
    "min_volatility": "strategy_min_volatility",
    "efficient_risk": "strategy_efficient_risk",
}


def init_language() -> None:
    """Ensure a default language is stored in session state."""
    if "language" not in st.session_state:
        st.session_state["language"] = DEFAULT_LANG


def get_lang() -> str:
    """Return the active language code."""
    return st.session_state.get("language", DEFAULT_LANG)


def t(key: str, **kwargs: object) -> str:
    """Translate a message key for the active language."""
    messages = TRANSLATIONS.get(key, {})
    lang = get_lang()
    text = messages.get(lang) or messages.get(DEFAULT_LANG, key)
    return text.format(**kwargs) if kwargs else text


def strategy_label(strategy: str) -> str:
    """Return the localized label for a portfolio strategy."""
    return t(STRATEGY_LABEL_KEYS.get(strategy, strategy))
