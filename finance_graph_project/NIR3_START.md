# Начало работы с НИР-3

Рабочая версия продолжает приложение НИР-2. Реализованы динамические графы, графовый портфель и хронологическое сравнение EW/MV/Graph. Исходные документы не изменены. Синтетические проверки не подтверждают научную гипотезу; эмпирический этап относится к четвёртому семестру.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

Нажмите «Загрузить демонстрационные данные», откройте «Динамические графы» и «Сравнение портфелей». На второй вкладке нажмите «Выполнить хронологическое сравнение». Веса последнего окна и результаты будущих удержаний показаны отдельно. Английский язык выбирается в боковой панели.

Точные команды, формулы, структура и ограничения: [README.md](README.md). Журнал изменений и проверок: [NIR3_PROGRESS.md](NIR3_PROGRESS.md). Русский отчёт: [docs/NIR3_REPORT_RU.md](docs/NIR3_REPORT_RU.md); методика: [docs/EXPERIMENT_PROTOCOL_RU.md](docs/EXPERIMENT_PROTOCOL_RU.md); PDF находятся в output/reports.

```powershell
.\.venv\Scripts\python.exe -m pytest -q --junitxml=artifacts/test-results.xml
.\.venv\Scripts\python.exe -m tools.run_evaluation --output artifacts/demo
```
