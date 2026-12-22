"""Export a reproducible technical demo or an explicitly supplied return panel.

Run from the repository root: python -m tools.run_evaluation --output artifacts/demo
"""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path

import pandas as pd

from src.backtest import walk_forward
from src.dynamic_graph import demo_data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--returns-csv', type=Path, help='First column: sorted dates; remaining columns: simple returns, not percent units.')
    parser.add_argument('--output', type=Path, default=Path('artifacts/demo'))
    parser.add_argument('--window', type=int, default=60)
    parser.add_argument('--rebalance', type=int, default=20)
    parser.add_argument('--penalty', type=float, default=1.)
    parser.add_argument('--threshold', type=float, default=.5)
    parser.add_argument('--cost-bps', type=float, default=10.)
    parser.add_argument('--execution-lag', type=int, default=1)
    args = parser.parse_args()
    returns = (pd.read_csv(args.returns_csv, index_col=0, parse_dates=True)
               if args.returns_csv else demo_data()[1])
    result = walk_forward(returns, args.window, args.rebalance, args.penalty,
                          args.threshold, args.cost_bps, args.execution_lag)
    args.output.mkdir(parents=True, exist_ok=True)
    csv = returns.to_csv().encode('utf-8-sig')
    (args.output / 'returns.csv').write_bytes(csv)
    for name in ('daily', 'weights', 'rebalances', 'metrics'):
        getattr(result, name).to_csv(args.output / (name + '.csv'), index=name == 'metrics', encoding='utf-8-sig')
    metadata = dict(result.config, data_source=str(args.returns_csv) if args.returns_csv else 'synthetic_demo',
                    scientific_evidence=False, input_sha256=hashlib.sha256(csv).hexdigest(),
                    versions={p: importlib.metadata.version(p) for p in
                              ['numpy','pandas','networkx','scipy','scikit-learn','streamlit']})
    (args.output / 'config.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Technical evaluation exported; this is not empirical hypothesis evidence.')


if __name__ == '__main__':
    main()
