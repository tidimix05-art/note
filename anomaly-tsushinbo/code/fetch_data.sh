#!/usr/bin/env bash
# 検証に使った元データを取得する（元データはこのリポジトリには含めていません）
# 実行場所: anomaly-tsushinbo/code/
set -euo pipefail

mkdir -p data2 stk

# 日経平均 日足（〜2026-05-28）
curl -sSL -o data2/rq1234_nikkei225.csv \
  https://raw.githubusercontent.com/rq1234/UROP-tar-efficiency/HEAD/data/equity/nikkei225.csv
# 日経平均 日足（2015-01〜2026-11、上の続きに使用）
curl -sSL -o data2/harshul_nikkei.csv \
  https://raw.githubusercontent.com/Harshul0025/nifty-direction/HEAD/data/nikkei.csv

# 銘柄名（コード→銘柄名）
curl -sSL -o stk/n_syukan3.csv \
  https://raw.githubusercontent.com/syukan3/stock_market/HEAD/db/data_j.csv

# 個別株 日足（約1,500銘柄・2015-12〜2025-11）
if [ ! -d stk/jy ]; then
  git clone -q --depth 1 --filter=blob:none --sparse https://github.com/JunyiYe/rg-resmoe.git stk/jy
  git -C stk/jy sparse-checkout set data/raw_jp
fi

echo "done. 次に: python3 analyze.py && python3 stocks.py"
