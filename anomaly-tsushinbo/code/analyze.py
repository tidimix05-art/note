import pandas as pd, numpy as np, json
from scipy import stats

# --- データ統合 ---
# 期間: バブル崩壊後の大底（2003年4月28日 7,607円）を越えた2003年5月〜直近
def ld(f):
    d = pd.read_csv(f); dc = [c for c in d.columns if 'date' in c.lower()][0]
    cc = [c for c in d.columns if c.lower() in ('close', 'price')][0]
    s = pd.Series(pd.to_numeric(d[cc], errors='coerce').values, index=pd.to_datetime(d[dc], errors='coerce')).dropna().sort_index()
    return s[~s.index.duplicated()]
a = ld('data2/rq1234_nikkei225.csv')   # 1975-01〜2026-05
b = ld('data2/harshul_nikkei.csv')     # 2015-01〜2026-11（重なる2,784日で差0.5%超は0日）
px = pd.concat([a, b[b.index > a.index[-1]]]).sort_index()
px = px['2003-05-01':]
px = px[px > 0]
ret = np.log(px).diff().dropna()
main = px
YEARS = range(2003, 2026)

def window(s, start, end):
    w = s[start:end]
    return None if len(w) < 2 else w.iloc[-1] / w.iloc[0] - 1

def summarize(name, desc, rets, years, base_daily, ndays, logic):
    r = np.array(rets); yrs = list(years)
    win = (r > 0).mean()
    t, p = stats.ttest_1samp(r, 0)
    base = base_daily * ndays  # 同じ日数を無作為に持った場合の期待値
    half = len(r) // 2
    early, late = r[:half].mean(), r[half:].mean()
    decay = '弱まっている' if late < early * 0.5 else ('強まっている' if late > early * 1.5 else '横ばい')
    return dict(name=name, desc=desc, logic=logic, n=len(r), win=round(win*100, 1),
                avg=round(r.mean()*100, 2), base=round(base*100, 2),
                excess=round((r.mean()-base)*100, 2), p=round(p, 3),
                early=round(early*100, 2), late=round(late*100, 2), decay=decay,
                series=[dict(k=str(y), v=round(x*100, 2)) for y, x in zip(yrs, r)])

daily_mean = np.exp(ret.mean()) - 1
res = []

# 1 掉尾の一振: 11月末→大納会
r = [window(main, f'{y}-11-25', f'{y}-12-31') for y in YEARS]
res.append(summarize('掉尾の一振', '12月（11/25前後〜大納会）に上がりやすい', r, YEARS, daily_mean, 24, '年末の節税売り一巡・ボーナス資金・海外勢の休暇前買い戻し'))
# 2 ハロウィーン効果: 10月末→翌4月末
r = [window(main, f'{y}-10-25', f'{y+1}-04-30') for y in range(2003, 2025)]
res.append(summarize('ハロウィーン効果', '10月末に買い翌4月末に売ると強い', r, range(2003, 2025), daily_mean, 125, '冬場の資金流入・夏の閑散期を避ける'))
# 3 Sell in May: 5月〜10月（売られやすい＝マイナスなら成立）
r = [window(main, f'{y}-05-01', f'{y}-10-31') for y in range(2003, 2027)]
res.append(summarize('Sell in May（5〜10月）', '5月〜10月は弱い（マイナスなら成立）', r, range(2003, 2027), daily_mean, 125, 'ハロウィーン効果の裏返し。夏枯れ相場'))
# 4 1月効果
JY = range(2004, 2027)
r = [window(main, f'{y}-01-01', f'{y}-01-31') for y in JY]
res.append(summarize('1月効果', '1月に上がりやすい', r, JY, daily_mean, 20, '年初の新規資金・年末売りの反動'))
# 5 3月権利取り: 2月末→3月末
r = [window(main, f'{y}-02-20', f'{y}-03-27') for y in JY]
res.append(summarize('3月 権利取り', '期末配当・優待の権利取りで3月後半まで買われる', r, JY, daily_mean, 24, '配当・株主優待の権利獲得買い'))

# 6 月末月初効果 (月末最終日〜翌月3営業日)
months = main.groupby(main.index.to_period('M'))
tom = []; keys = []
idx = main.index
for per, g in months:
    last = g.index[-1]; i = idx.get_loc(last)
    if i < 1 or i + 3 >= len(idx): continue
    tom.append(main.iloc[i+3] / main.iloc[i-1] - 1); keys.append(str(per))
tom = np.array(tom)
x = summarize('月末月初効果', '月末最終日〜翌月3営業日（4日間）', tom, keys, daily_mean, 4, '給与・年金・投信の定期買付が月初に集中')
# 年単位に集約して表示
ys = pd.Series(tom, index=pd.PeriodIndex(keys, freq='M')).groupby(lambda p: p.year).mean()
x['series'] = [dict(k=str(k), v=round(v*100, 2)) for k, v in ys.items() if True]
res.append(x)

# 7 SQ週 (第2金曜の週の月〜金)
sq = []; sqk = []
for per, g in months:
    fr = g[g.index.weekday == 4]
    if len(fr) < 2: continue
    d = fr.index[1]; i = idx.get_loc(d)
    if i < 5: continue
    sq.append(main.iloc[i] / main.iloc[i-5] - 1); sqk.append(str(per))
sq = np.array(sq)
x = summarize('SQ週', '第2金曜（SQ）までの1週間は値動きが荒れやすいと言われる（ここでは上がりやすいかを確認）', sq, sqk, daily_mean, 5, '先物・オプションの清算に向けたポジション調整')
ys = pd.Series(sq, index=pd.PeriodIndex(sqk, freq='M')).groupby(lambda p: p.year).mean()
x['series'] = [dict(k=str(k), v=round(v*100, 2)) for k, v in ys.items() if True]
res.append(x)

# 8 曜日効果
r2 = ret
wd = r2.groupby(r2.index.weekday).agg(['mean', lambda s: (s > 0).mean(), 'count'])
weekday = [dict(day='月火水木金'[i], avg=round(wd.loc[i, 'mean']*100, 3), win=round(wd.loc[i, '<lambda_0>']*100, 1)) for i in wd.index]

# --- 予兆スコア（条件付き勝率）: 直前20営業日の地合いで成立率が変わるか ---
def cond(name, entries):
    out = []
    for y, s, e in entries:
        w = main[:s]
        if len(w) < 21: continue
        mom = w.iloc[-1] / w.iloc[-21] - 1
        vol = np.log(w).diff().iloc[-20:].std() * np.sqrt(250)
        out.append((mom, vol, window(main, s, e)))
    df = pd.DataFrame(out, columns=['mom', 'vol', 'r'])
    vmed = df.vol.median()
    g = lambda m: dict(n=int(m.sum()), win=round((df.r[m] > 0).mean()*100) if m.sum() else None, avg=round(df.r[m].mean()*100, 2) if m.sum() else None)
    return dict(name=name, up=g(df.mom > 0), down=g(df.mom <= 0), lowvol=g(df.vol <= vmed), highvol=g(df.vol > vmed), vmed=round(vmed*100, 1))
pre = [
    cond('掉尾の一振', [(y, f'{y}-11-25', f'{y}-12-31') for y in YEARS]),
    cond('ハロウィーン効果', [(y, f'{y}-10-25', f'{y+1}-04-30') for y in range(2003, 2025)]),
    cond('1月効果', [(y, f'{y}-01-01', f'{y}-01-31') for y in JY]),
    cond('3月 権利取り', [(y, f'{y}-02-20', f'{y}-03-27') for y in JY]),
]

# 直近データでの現在地合い
last = px.iloc[-1]; lastd = px.index[-1]
mom_now = px.iloc[-1] / px.iloc[-21] - 1
vol_now = np.log(px).diff().iloc[-20:].std() * np.sqrt(250)
now = dict(date=str(lastd.date()), close=round(last), mom=round(mom_now*100, 1), vol=round(vol_now*100, 1))

# 直近3年（2023年以降）だけで見た平均と、全期間平均の比較
oos = []
for x in res:
    rec = [p['v'] for p in x['series'] if int(p['k'][:4]) >= 2023]
    oos.append(dict(item=x['name'], all=x['avg'], recent=round(float(np.mean(rec)), 2), nrec=len(rec)))

meta = dict(start=str(px.index[0].date()), end=str(lastd.date()), n=len(px))
json.dump(dict(meta=meta, res=res, weekday=weekday, pre=pre, now=now, oos=oos), open('result.json', 'w'), ensure_ascii=False, indent=1)
for x in res: print(x['name'], x['n'], x['win'], x['avg'], x['excess'], x['p'], x['early'], x['late'], x['decay'])
print(weekday); print(pre); print(now); print(oos)

# --- ダッシュボード用ファイル出力 ---
code = open(__file__, encoding='utf-8').read()
src = [dict(label='analyze.py', value=code, type='code', lang='python'),
       dict(label='入力', value='日経平均日足（終値）: GitHub rq1234/UROP-tar-efficiency data/equity/nikkei225.csv（〜2026-05-28）＋ Harshul0025/nifty-direction data/nikkei.csv（2026-05-29〜2026-11-12）。期間は2003-05-01以降')]
def dump(name, rows): json.dump(dict(rows=rows, meta=src), open(f'out/{name}.json', 'w'), ensure_ascii=False, default=float)
import os; os.makedirs('out', exist_ok=True)
order = {'掉尾の一振':1,'ハロウィーン効果':2,'Sell in May（5〜10月）':3,'1月効果':4,'3月 権利取り':5,'月末月初効果':6,'SQ週':7}
inverse = {'Sell in May（5〜10月）'}
rows=[]
for x in res:
    sig = -1 if x['name'] in inverse else 1
    edge = sig * x['excess']
    verdict = '有効性あり（要注意）' if (edge > 0 and x['p'] < 0.1) else ('弱い兆候' if edge > 0.1 else '確認できず')
    rows.append({k: x[k] for k in ['name','desc','logic','n','win','avg','base','excess','p','early','late','decay']} | dict(verdict=verdict, order=order[x['name']]))
dump('anomalies', rows)
dump('yearly', [dict(name=x['name'], year=s['k'], ret=s['v']) for x in res for s in x['series']])
dump('weekday', weekday)
cr=[]
for c in pre:
    for key,lab in [('up','直前20日 上昇'),('down','直前20日 下落'),('lowvol',f"低ボラ（≤{c['vmed']}%）"),('highvol',f"高ボラ（>{c['vmed']}%）")]:
        cr.append(dict(name=c['name'], cond=lab, n=c[key]['n'], win=c[key]['win'], avg=c[key]['avg']))
dump('conditions', cr)
dump('now', [now | dict(vmed=pre[0]['vmed'])])
dump('oos', oos)
dump('meta', [meta])
print('written')

# --- 通信簿用の追加出力 ---
win_def = {'掉尾の一振': ('11-25', '12-31'), 'ハロウィーン効果': ('10-25', '04-30'), 'Sell in May（5〜10月）': ('05-01', '10-31'),
           '1月効果': ('01-01', '01-31'), '3月 権利取り': ('02-20', '03-27'), '月末月初効果': (None, None), 'SQ週': (None, None)}
rec = {o['item']: o for o in oos}
grows = []
for r in rows:
    sig = -1 if r['name'] in inverse else 1
    edge = sig * r['excess']; rcn = rec[r['name']]['recent']
    redge = sig * (rcn - r['base'])
    if edge > 0 and r['p'] < 0.05 and redge > 0: g = 5
    elif edge > 0 and r['p'] < 0.1: g = 4
    elif edge > 0.1: g = 3
    elif edge < -0.1 and r['p'] < 0.1: g = 1
    else: g = 2
    ws, we = win_def[r['name']]
    grows.append(r | dict(grade=g, recent=rcn, nrec=rec[r['name']]['nrec'], ws=ws or '', we=we or '', inverse=r['name'] in inverse))
dump('anomalies', grows)

# 年間の平均的な値動き（各年の年初=0%として、暦日ごとの平均）
paths = []
for y in range(2004, 2026):
    s = px[f'{y}-01-01':f'{y}-12-31']
    if len(s) < 200: continue
    s = s / s.iloc[0] - 1
    s.index = s.index.strftime('%m-%d')
    full = pd.Series(index=pd.date_range('2024-01-01', '2024-12-31').strftime('%m-%d'), dtype=float)
    full.update(s); paths.append(full.ffill().fillna(0))
P = pd.concat(paths, axis=1)
seas = [dict(md=k, avg=round(P.loc[k].mean() * 100, 2), up=round((P.loc[k] > 0).mean() * 100)) for k in P.index]
dump('seasonal', seas)

# 地合いの過去比較（直前20営業日の騰落・ボラの分位）
lp = np.log(px)
mom_hist = (px / px.shift(20) - 1).dropna()
vol_hist = (lp.diff().rolling(20).std() * np.sqrt(250)).dropna()
now2 = now | dict(vmed=pre[0]['vmed'], mom_pct=round((mom_hist < mom_hist.iloc[-1]).mean() * 100), vol_pct=round((vol_hist < vol_hist.iloc[-1]).mean() * 100),
                  ytd=round((px.iloc[-1] / px[str(lastd.year)].iloc[0] - 1) * 100, 1))
dump('now', [now2])
print('extra written', now2)
