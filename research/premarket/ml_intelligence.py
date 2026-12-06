"""CPU ranking diagnostic. Never emits tickers, buy plans, or approval."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from scanner import INPUT, MARKETS, integer, load_archives

HORIZONS=(1,3,5,10,20)
FEATURES=('rs5','ret20','ma5_to_ma20','close_to_ma20','range5_to_range20',
          'low5_to_previous5','market_turn_share','turn_to_prior20',
          'close_in_bar','close_above_paid','vwap_move3','qty_to_prior20','close_to_high20')
KEY=['market','code']


def original_volume(source, price):
    wanted=price.set_index(['day','market','code'])['turn'].to_dict()
    totals={}
    with ZipFile(source) as z:
        for n in z.namelist():
            m=INPUT.fullmatch(n)
            if not m:
                continue
            for r in json.loads(z.read(n))['OutBlock_1']:
                key=(m[2],MARKETS[m[1]],r['ISU_CD'])
                if key not in wanted:
                    continue
                try:
                    v=integer(r['ACC_TRDVOL'])
                    if v>0 and integer(r['ACC_TRDVAL'])==wanted[key]:
                        totals[key]=v
                except (TypeError,ValueError,KeyError):
                    continue
    return [totals.get((d,m,k),np.nan) for d,m,k in price[['day','market','code']].itertuples(index=False,name=None)]


def build(price, days):
    """Features are trailing only; separate deferred labels remain nullable."""
    if list(days)!=sorted(set(days)):
        raise ValueError('INVALID_TRADING_CALENDAR')
    x=price.copy().sort_values(KEY+['day']).reset_index(drop=True)
    x['ix']=x.day.map({d:i for i,d in enumerate(days)})
    if x.ix.isna().any() or x.duplicated(KEY+['day']).any():
        raise ValueError('INVALID_PRICE_KEYS')
    g=x.groupby(KEY,sort=False)
    prev=g.c.shift(1)
    broken=((g.ix.diff()!=1)|(g.shares.diff()!=0)|((100*(x.c/prev-1)-x.change).abs()>=.08))
    x['chain']=broken.groupby([x.market,x.code],sort=False).cumsum()
    x['paid']=x.turn/x.qty
    x['paid']=x.paid.where(x.paid.between(x.l,x.h))
    def roll(col,n,op,lag=0):
        return g[col].transform(lambda s:getattr(s.shift(lag).rolling(n,min_periods=n),op)())
    eligible=x.chain.eq(g.chain.shift(24)) & roll('turn',20,'median',1).ge(2e9)
    r5=x.c/g.c.shift(5)-1
    r5=r5.where(x.chain.eq(g.chain.shift(5)))
    x['rs5']=r5-r5.groupby([x.day,x.market]).transform('median')
    x['ret20']=x.c/g.c.shift(20)-1
    ma20=roll('c',20,'mean')
    x['ma5_to_ma20']=roll('c',5,'mean')/ma20-1
    x['close_to_ma20']=x.c/ma20-1
    hi5,lo5=roll('h',5,'max'),roll('l',5,'min')
    hi20,lo20=roll('h',20,'max'),roll('l',20,'min')
    x['range5_to_range20']=(hi5-lo5)/(hi20-lo20).replace(0,np.nan)
    x['low5_to_previous5']=lo5/roll('l',5,'min',5)-1
    x['market_turn_share']=x.turn/x.groupby(['day','market']).turn.transform('sum')
    x['turn_to_prior20']=x.turn/roll('turn',20,'median',1)
    x['close_in_bar']=(x.c-x.l)/(x.h-x.l).replace(0,np.nan)
    x['close_above_paid']=x.c/x.paid-1
    x['vwap_move3']=x.paid/g.paid.shift(3)-1
    x['qty_to_prior20']=x.qty/roll('qty',20,'median',1)
    x['close_to_high20']=x.c/hi20-1
    for h in HORIZONS:
        end=g.day.shift(-h)
        ok=x.chain.eq(g.chain.shift(-h)) & g.ix.shift(-h).sub(x.ix).eq(h)
        x[f'label_end_{h}']=end.where(ok)
        x[f'label_return_{h}']=(g.c.shift(-h)/x.c-1).where(ok)
    peak=pd.concat([g.c.shift(-j) for j in range(1,6)],axis=1).max(axis=1,skipna=False)
    x['label_rapid5']=(peak*10>=x.c*11).astype(float).where(x.label_end_5.notna())
    x=x.loc[eligible].copy()
    x[list(FEATURES)]=x[list(FEATURES)].where(np.isfinite(x[list(FEATURES)]))
    return x[['day','market','code',*FEATURES,*(j for j in x if j.startswith('label_'))]]


def time_split(x, eval_start, eval_end):
    usable=x.label_end_5.notna()
    train=x.loc[usable & x.day.lt(eval_start) & x.label_end_5.lt(eval_start)].copy()
    hold=x.loc[usable & x.day.between(eval_start,eval_end)].copy()
    if train.empty or hold.empty or not train.label_end_5.max()<hold.day.min():
        raise ValueError('INSUFFICIENT_SEPARATED_DATES')
    return train,hold


def evaluate(table, start='20261120', end='20261126'):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import make_pipeline

    train,hold=time_split(table,start,end)
    model=make_pipeline(SimpleImputer(strategy='median',add_indicator=True),RandomForestClassifier(
        n_estimators=48,max_depth=6,min_samples_leaf=40,max_features='sqrt',random_state=23,n_jobs=2))
    model.fit(train[list(FEATURES)],train.label_rapid5)
    hold['model']=model.predict_proba(hold[list(FEATURES)])[:,list(model.classes_).index(1.0)]
    def shortlist(col):
        picks=hold.sort_values(['day',col,'market','code'],ascending=[True,False,True,True]).groupby('day').head(5)
        return {'observations':len(picks),'rapid5':int(picks.label_rapid5.sum())}
    return {'mode':'PRICE_ONLY_RESEARCH_NO_TRADE_APPROVAL','train_rows':len(train),
            'train_dates':int(train.day.nunique()),'train_last_label':train.label_end_5.max(),
            'test_rows':len(hold),'test_dates':sorted(hold.day.unique().tolist()),
            'test_base_rate':float(hold.label_rapid5.mean()),
            'rf_top5':shortlist('model'),'rs5_top5':shortlist('rs5'),
            'features':list(FEATURES),'label_rows':{h:int(table[f'label_end_{h}'].notna().sum()) for h in HORIZONS},
            'not_yet_joined':['point_in_time_sector','point_in_time_dart','exact_native_selection','entry_geometry']}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',nargs=2,required=True)
    a=p.parse_args(); source=(Path(a.archive[0]),a.archive[1])
    df,days,_,_=load_archives([source])
    df['qty']=original_volume(source[0],df)
    print(json.dumps(evaluate(build(df,days)),ensure_ascii=False,sort_keys=True))
