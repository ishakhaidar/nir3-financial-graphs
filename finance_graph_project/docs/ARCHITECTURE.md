# Архитектура Finance Graph Analyzer (НИР-3)

Система продолжает модульный прототип НИР-2. Это локальное приложение Streamlit с вычислениями в одном процессе Python. Базы данных, REST-сервера собственного API, брокера сообщений, фонового торгового сервиса и отдельного фронтенд-проекта в реализации нет. Данные хранятся в pandas и st.session_state; экспорт выполняется в CSV/JSON/ZIP.

## Компоненты и зависимости

```mermaid
flowchart TB
    User[Исследователь] --> App[app.py: параметры и шесть вкладок]
    Yahoo[Yahoo Finance] --> Loader[data_loader.py: yfinance и TLS-session]
    Loader --> Cleaning[data_cleaning.py: очистка цен и доходности]
    Cleaning --> App
    Demo[dynamic_graph.demo_data: синтетика, seed 2027] --> App
    App --> Corr[correlation.py: статическая корреляция]
    App --> DynamicUI[dynamic_ui.py]
    DynamicUI --> Rolling[dynamic_graph.py: rolling_graphs, node_table]
    Corr --> Viz[graph_viz.py: NetworkX и Plotly]
    DynamicUI --> Viz
    App --> ResearchUI[research_ui.py: сравнение и экспорт]
    ResearchUI --> Fit[graph_portfolio.py: fit_graph_portfolio]
    ResearchUI --> BT[backtest.py: walk_forward]
    BT --> Fit
    Fit --> Rolling
    Fit --> LW[sklearn LedoitWolf]
    Fit --> Solver[scipy SLSQP]
    App --> Legacy[portfolio.py: PyPortfolioOpt, прежние стратегии]
    ResearchUI --> Export[CSV / JSON / ZIP]
    App -. переводы .-> I18N[i18n.py: RU / EN]
```

Статический анализ использует весь загруженный интервал и не формирует ретроспективных торговых сигналов. Динамическая вкладка строит последовательность Snapshot. В сравнении fit_graph_portfolio получает только обучающее окно; walk_forward вызывает его заново на каждой ребалансировке для трёх методов. Таким образом, последовательность графов участвует в изменении весов, хотя идентичность сообществ между окнами не отслеживается.

## UML: фактические структуры результатов

```mermaid
classDiagram
    class Snapshot {
        +Timestamp start
        +Timestamp end
        +DataFrame correlation
        +Graph graph
        +set added
        +set removed
        +set sign_changed
        +int undefined_pairs
    }
    class GraphPortfolioResult {
        +Series weights
        +DataFrame covariance
        +Snapshot snapshot
        +DataFrame exposure
        +float variance
        +float graph_penalty
        +float objective
        +float scale
        +str solver_message
    }
    class BacktestResult {
        +DataFrame daily
        +DataFrame weights
        +DataFrame rebalances
        +DataFrame metrics
        +dict config
    }
    class GraphOptimizationError
    class ValueError
    GraphPortfolioResult --> "1" Snapshot : snapshot
    GraphOptimizationError --|> ValueError
```

Модульные функции не представлены как классы-сервисы. BacktestResult хранит сводные таблицы, а не коллекцию GraphPortfolioResult. Из результатов расчёта веса и диагностику извлекает функция walk_forward; отдельная зависимость между классами не заявляется.

## UML: последовательность одной ребалансировки

```mermaid
sequenceDiagram
    actor R as Исследователь
    participant UI as research_ui
    participant BT as backtest.walk_forward
    participant Fit as graph_portfolio.fit_graph_portfolio
    participant DG as dynamic_graph
    participant S as LedoitWolf / SLSQP
    R->>UI: Данные, W, H, λ, τ, издержки, lag
    UI->>BT: walk_forward(returns, параметры)
    loop Каждый метод и дата исполнения e
        BT->>BT: train = returns[e-lag-W+1 : e-lag+1]
        BT->>Fit: Только прошлое обучающее окно
        Fit->>DG: rolling_graphs(train, window=W), node_table
        DG-->>Fit: Граф и сообщества
        Fit->>S: Оценка Cov; решение с одинаковыми ограничениями
        S-->>Fit: Веса / явная ошибка
        Fit-->>BT: GraphPortfolioResult
        BT->>BT: Оборот от дрейфующих весов; издержки
        BT->>BT: Возвраты e+1 ... min(e+H, T-1); дрейф весов
    end
    BT-->>UI: BacktestResult
    UI-->>R: Кривые, показатели, CSV/ZIP
```

Нумерация индексов в диаграмме позиционная, начиная с нуля; правый предел Python-среза исключён. Внутренний порядок цикла - сначала метод, затем даты исполнения. Для равных весов численный решатель не вызывается, но общий формат диагностики и граф окна сохраняются.

## Алгоритм и обработка ошибок

```mermaid
flowchart TD
    A[Панель простых доходностей и параметры] --> V{Фиксированные активы, даты и числа корректны?}
    V -- нет --> E[Явная ошибка; сравнение не подменяется другим методом]
    V -- да --> W[Выделить прошлое окно]
    W --> C[Пирсон, порог по модулю, сообщества и Cov]
    C --> O[EW или ограниченная выпуклая квадратичная задача]
    O --> OK{Успех и допустимые веса?}
    OK -- нет --> E
    OK -- да --> X[Исполнение после lag и списание издержек]
    X --> H[Следующие доходности и дрейф весов]
    H --> N{Остались даты исполнения?}
    N -- да --> W
    N -- нет --> M[Показатели и экспорт параметров]
```

## Контракты данных

| Набор | Индекс / ключ | Содержимое и инварианты |
|---|---|---|
| prices | дата × актив | положительные скорректированные Close; текущая очистка может удалить активы |
| returns для исследования | DatetimeIndex × уникальные имена | простые доходности в долях, все конечны и > -1, минимум два актива, даты строго возрастают |
| Snapshot | start, end | корреляция W наблюдений; все узлы; рёбра weight=abs(ρ), correlation=ρ |
| daily | method, date | gross_return, net_return, cost в долях исходного NAV, wealth |
| weights | method, signal_date, execution_date | целевые веса; сумма 1; столбцы активов совпадают с панелью |
| rebalances | method, execution_date | начало обучения, сигнал, первое удержание, оборот, издержки, число рёбер/сообществ, статус решателя |
| metrics | method | общие даты, CAGR, волатильность, Sharpe, просадка, оборот, издержки |
| config | JSON | параметры, список активов, оценка ковариации, источник и контрольная сумма входа |

Таблица описывает файловые/оперативные структуры, а не физическую схему БД. В CLI сохраняется исходная returns.csv и версии библиотек. В UI ZIP содержит результаты и параметры; исходную панель следует архивировать отдельно для научной воспроизводимости.

## Варианты использования

Исследователь выбирает RU/EN, источник (рынок либо синтетическая демонстрация), инструменты и даты; просматривает цены, статические корреляции и граф; исследует окна и изменения связей; сравнивает портфели; запускает хронологическую проверку; экспортирует данные. Yahoo Finance является внешним источником, а не действующим пользователем приложения. Руководитель не имеет отдельной роли или учётной записи в коде.

Исходник UML use case находится в diagrams/use_cases.puml. Рендеры для отчёта хранятся в diagrams/*.png и *.svg. Схемы представляют проверенную реализацию; будущая MOEX-интеграция в них не включена.
