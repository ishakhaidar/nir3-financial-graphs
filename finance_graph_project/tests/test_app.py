"""Streamlit integration checks: real script, session state and widget actions."""
import io
import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from streamlit.testing.v1 import AppTest


@pytest.mark.parametrize('language', ['ru', 'en'])
def test_demo_bilingual_backtest_and_stale_settings(language):
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / 'app.py', default_timeout=45)
    app.session_state['language'] = language
    app.run()
    assert not app.exception
    demo = 'Загрузить демонстрационные данные' if language == 'ru' else 'Load synthetic demo'
    next(b for b in app.button if b.label == demo).click().run()
    assert not app.exception
    assert len(app.tabs) == 6
    assert app.session_state['data_source'] == 'demo'
    app.button(key='run_backtest').click().run()
    assert not app.exception
    signature, result = app.session_state['research_result']
    assert len(result.metrics) == 3
    assert len(result.daily) == 597
    from src.research_ui import export_bundle
    bundle = export_bundle(result, 'demo', signature[0])
    with ZipFile(io.BytesIO(bundle)) as archive:
        assert set(archive.namelist()) == {'daily.csv','weights.csv','rebalances.csv','metrics.csv','config.json'}
        assert json.loads(archive.read('config.json'))['scientific_evidence'] is False
    app.number_input(key='graph_penalty').set_value(2.).run()
    assert not app.exception
    assert any('изменились' in w.value or 'changed' in w.value for w in app.warning)


def test_ticker_edits_persist_and_switch_language():
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / 'app.py', default_timeout=45).run()
    app.text_area(key='tickers_raw').set_value('AAPL, MSFT').run()
    assert app.session_state['tickers_raw'] == 'AAPL, MSFT'
    app.selectbox(key='language').set_value('en').run()
    assert app.session_state['tickers_raw'] == 'AAPL, MSFT'
    assert not app.exception
