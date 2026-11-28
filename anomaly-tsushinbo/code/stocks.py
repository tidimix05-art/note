"""個別株アノマリー検証: どの銘柄でアノマリーが効きやすいか
入力: GitHub JunyiYe/rg-resmoe data/raw_jp/*.T.csv（日足・調整後終値, 2015-12〜2025-11）
      銘柄名: GitHub syukan3/stock_market db/data_j.csv
比較対象: 日経平均（analyze.py と同じ系列）
"""
import pandas as pd, numpy as np, glob, json, os

names = pd.read_csv('stk/n_syukan3.csv', dtype=str).set_index('コード')['銘柄名'].to_dict()

def ld(f):
    d = pd.read_csv(f); dc = [c for c in d.columns if 'date' in c.lower()][0]
    cc = [c for c in d.columns if c.lower() in ('close', 'price')][0]
    s = pd.Series(pd.to_numeric(d[cc], errors='coerce').values, index=pd.to_datetime(d[dc], errors='coerce')).dropna().sort_index()
    return s[~s.index.duplicated()]
a = ld('data2/rq1234_nikkei225.csv'); b = ld('data2/harshul_nikkei.csv')
nk = pd.concat([a, b[b.index > a.index[-1]]]).sort_index()

# 個別株に当てはめるアノマリー（年1回のもの）
AN = [
    ('掉尾の一振', lambda y: (f'{y}-11-25', f'{y}-12-31'), range(2016, 2025)),
    ('ハロウィーン効果', lambda y: (f'{y}-10-25', f'{y+1}-04-30'), range(2015, 2024)),
    ('1月効果', lambda y: (f'{y}-01-01', f'{y}-01-31'), range(2016, 2026)),
    ('3月 権利取り', lambda y: (f'{y}-02-20', f'{y}-03-27'), range(2016, 2026)),
    ('9月 権利取り', lambda y: (f'{y}-08-20', f'{y}-09-26'), range(2016, 2026)),
]
SPLIT = 2020  # この年までを前半（銘柄選び）、以降を後半（答え合わせ）

def win(s, a, b):
    w = s[a:b]
    return np.nan if len(w) < 5 else w.iloc[-1] / w.iloc[0] - 1

nkr = {nm: {y: win(nk, *f(y)) for y in ys} for nm, f, ys in AN}
rows = []
for f in sorted(glob.glob('stk/jy/data/raw_jp/*.T.csv')):
    code = os.path.basename(f).split('.')[0]
    nm = names.get(code)
    if nm is None or any(k in nm for k in ['上場投信', 'ＥＴＦ', 'ETF', '投資法人', 'ＥＴＮ', '上場Ｔ', '上場インデックス', 'ＮＥＸＴ', 'ＭＡＸＩＳ', 'ｉシェアーズ', '受益証券']):
        continue
    d = pd.read_csv(f)
    if 'Adj Close' not in d.columns: continue
    d['Date'] = pd.to_datetime(d['Date']); d = d.set_index('Date').sort_index()
    if d.index[0] > pd.Timestamp('2016-01-31') or d.index[-1] < pd.Timestamp('2025-10-31'): continue
    tv = (d['Close'] * d['Volume'])['2025-01-01':].median()
    if not (tv >= 3e8): continue  # 売買代金の中央値が1日3億円以上（売買しやすい銘柄に限る）
    px = d['Adj Close'].dropna()
    for anm, fn, ys in AN:
        r = {y: win(px, *fn(y)) for y in ys}
        ex = {y: r[y] - nkr[anm][y] for y in ys if not np.isnan(r[y]) and not np.isnan(nkr[anm][y])}
        if len(ex) < len(ys) - 1: continue
        e = np.array(list(ex.values())); rr = np.array([r[y] for y in ex])
        early = [v for y, v in ex.items() if y <= SPLIT]; late = [v for y, v in ex.items() if y > SPLIT]
        rows.append(dict(anomaly=anm, code=code, name=nm, n=len(e), win=round((rr > 0).mean() * 100),
                         beat=round((e > 0).mean() * 100), avg=round(rr.mean() * 100, 2), excess=round(e.mean() * 100, 2),
                         early=round(np.mean(early) * 100, 2), late=round(np.mean(late) * 100, 2),
                         tv=round(tv / 1e8, 1)))
df = pd.DataFrame(rows)
print('stocks:', df.code.nunique())

# 答え合わせ: 前半で上位50銘柄を選び、後半の成績を全銘柄平均と比べる
persist = []
top = []
for anm, _, _ in AN:
    g = df[df.anomaly == anm]
    t50 = g.nlargest(50, 'early')
    b50 = g.nsmallest(50, 'early')
    persist.append(dict(anomaly=anm, universe=len(g), top_late=round(t50.late.mean(), 2), all_late=round(g.late.mean(), 2),
                        bottom_late=round(b50.late.mean(), 2), top_hit=round((t50.late > 0).mean() * 100),
                        corr=round(g[['early', 'late']].corr().iloc[0, 1], 2)))
    # 表示用: 全期間の超過で上位、ただし前半・後半ともプラスの銘柄に印
    t = g[(g.beat >= 70)].copy()
    t['steady'] = np.where((t.early > 0) & (t.late > 0), '前半・後半とも勝ち', 'どちらか負け')
    t = t.sort_values(['excess'], ascending=False).head(20)
    top += t.to_dict('records')
for p in persist: print(p)

code = open(__file__, encoding='utf-8').read()
meta = [dict(label='stocks.py', value=code, type='code', lang='python'),
        dict(label='入力', value='個別株日足（調整後終値）: GitHub JunyiYe/rg-resmoe data/raw_jp（2015-12〜2025-11）／銘柄名: syukan3/stock_market db/data_j.csv／比較: 日経平均')]
os.makedirs('out', exist_ok=True)
json.dump(dict(rows=top, meta=meta), open('out/stocks.json', 'w'), ensure_ascii=False, default=float)
json.dump(dict(rows=persist, meta=meta), open('out/persist.json', 'w'), ensure_ascii=False, default=float)
print(len(top))
