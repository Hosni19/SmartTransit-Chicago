"""SmartTransit — pipeline batch reproductible. Aucun secret dans le code."""
import io, json, hashlib, re, unicodedata
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import make_pipeline
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score, silhouette_score
import plotly.express as px

STAR_ID = 'tco-billettique-star-frequentation-agregee-td'
STAR_HOSTS = ['https://data.explore.star.fr','https://keolis-rennes.aws-ec2-eu-1.opendatasoft.com','https://data.rennesmetropole.fr']
CTA_URL = 'https://data.cityofchicago.org/resource/jyb9-n7fm.csv'

def norm(s):
    return re.sub(r'[^a-z0-9]','',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower())

def read_csv(content):
    return pd.read_csv(io.BytesIO(content),sep=None,engine='python',dtype=str,encoding='utf-8-sig')

def canonical(df, source):
    cols={norm(c):c for c in df.columns}
    def pick(*names,required=True):
        for n in names:
            if norm(n) in cols: return df[cols[norm(n)]]
        if required: raise ValueError(f'Champ absent {names}; colonnes : {list(df.columns)}')
        return pd.Series('Inconnu',index=df.index)
    if source=='CTA Chicago':
        date=pd.to_datetime(pick('date'),errors='coerce',format='mixed')
        line=pick('route'); lid=line; typ=pd.Series('Bus',index=df.index); val=pick('rides')
    else:
        if 'annee' in cols or 'anneedujourexploitation' in cols:
            year=pick('annee','année du jour exploitation'); month=pick('mois','numeromois','mois du jour exploitation')
            day=pick('jour','jourmois','jour du mois','jour du jour exploitation','jour exploitation','jour du jour d exploitation')
            mapping={norm(m):i+1 for i,m in enumerate('janvier février mars avril mai juin juillet août septembre octobre novembre décembre'.split())}
            month=pd.to_numeric(month,errors='coerce').fillna(month.map(lambda x:mapping.get(norm(x))))
            date=pd.to_datetime(dict(year=pd.to_numeric(year,errors='coerce'),month=month,day=pd.to_numeric(day,errors='coerce')),errors='coerce')
        else:
            date=pd.to_datetime(pick('date','datejour','dateexploitation','jour exploitation','jour','jourdate'),errors='coerce',format='mixed',dayfirst=True)
        lid=pick('idligne','identifiantligne','ligneid','lineo','ligne (id)','identifiant de ligne'); line=pick('nomcourtligne','nom court de la ligne','ligne (nom court)','ligne'); typ=pick('typeligne','type de ligne',required=False); val=pick('frequentation','fréquentation')
    return pd.DataFrame({'date':date.dt.strftime('%Y-%m-%d'),'line_id':lid.astype('string').str.strip(),'line':line,'type':typ,'ridership':pd.to_numeric(val.astype(str).str.replace(r'\s','',regex=True).str.replace(',','.',regex=False),errors='coerce')})

def validate(raw, source):
    x=canonical(raw,source)
    valid=x.dropna(subset=['date','line_id','ridership'])
    if len(valid)<100 or len(valid)<.8*len(raw) or valid.date.nunique()<10 or valid.line_id.nunique()<3:
        raise ValueError('Données insuffisantes ou schéma inattendu')
    return raw

def extract(source='AUTO', path=None, year=2024):
    # Jamais de génération synthétique. Chaque source est nommée explicitement.
    if path:
        if source not in ('STAR Rennes','CTA Chicago'): raise ValueError('Pour un CSV local, indiquer explicitement STAR Rennes ou CTA Chicago')
        b=Path(path).read_bytes(); raw=validate(read_csv(b),source)
        return raw,source,{'url':str(path),'sha256':hashlib.sha256(b).hexdigest(),'origin':'CSV fourni par utilisateur, provenance à confirmer'}
    errors=[]
    if source in ('AUTO','STAR Rennes'):
        for host in STAR_HOSTS:
            url=f'{host}/api/explore/v2.1/catalog/datasets/{STAR_ID}/exports/csv'
            try:
                r=requests.get(url,params={'use_labels':'false','delimiter':';'},timeout=(10,60)); r.raise_for_status()
                raw=validate(read_csv(r.content),'STAR Rennes')
                return raw,'STAR Rennes',{'url':r.url,'sha256':hashlib.sha256(r.content).hexdigest(),'origin':'export officiel STAR'}
            except Exception as e:
                errors.append(f'{host}: {type(e).__name__}: {str(e)[:180]}'); print('STAR indisponible :',errors[-1])
    if source in ('AUTO','CTA Chicago'):
        # Export par mois, ensemble complet des lignes du mois. Pas de pagination instable.
        try:
            parts=[]; hashes=[]; urls=[]
            for month in range(1,13):
                lo=pd.Timestamp(year,month,1); hi=lo+pd.offsets.MonthBegin(1)
                params={'$where':f"date >= '{lo:%Y-%m-%d}T00:00:00' AND date < '{hi:%Y-%m-%d}T00:00:00'",'$limit':50000,'$order':'date,route'}
                r=requests.get(CTA_URL,params=params,timeout=(10,90)); r.raise_for_status(); d=read_csv(r.content)
                if len(d)==0 or len(d)>=50000: raise ValueError(f'Export mensuel vide ou tronqué : {month}')
                parts.append(d); hashes.append(hashlib.sha256(r.content).hexdigest()); urls.append(r.url); print(f'CTA {year}-{month:02}: {len(d):,} lignes')
            raw=validate(pd.concat(parts,ignore_index=True),'CTA Chicago')
            return raw,'CTA Chicago',{'url':CTA_URL,'request_urls':urls,'sha256_months':hashes,'origin':'City of Chicago / CTA','year':year}
        except Exception as e:
            errors.append(f'CTA: {type(e).__name__}: {str(e)[:200]}')
    raise RuntimeError('Aucune source réelle accessible. Aucun résultat fictif produit. '+ ' | '.join(errors))

def clean_pandas(frame):
    x=frame.dropna(subset=['date','line_id','ridership']).copy(); x=x[x.line_id.str.strip().ne('') & np.isfinite(x.ridership) & (x.ridership>=0)]
    x=x.drop_duplicates(); x['line']=x.line.fillna('Inconnu'); x['type']=x.type.fillna('Inconnu')
    return x.groupby(['date','line_id'],as_index=False).agg(line=('line','min'),type=('type','min'),ridership=('ridership','sum')).sort_values(['date','line_id']).reset_index(drop=True)

def clean_spark(frame):
    from pyspark.sql import SparkSession, functions as F, types as T
    spark=SparkSession.builder.master('local[2]').appName('SmartTransit').config('spark.ui.enabled','false').getOrCreate()
    schema=T.StructType([T.StructField(n,T.DoubleType() if n=='ridership' else T.StringType(),True) for n in frame.columns])
    rows=[tuple(None if pd.isna(v) else float(v) if n=='ridership' else str(v) for n,v in zip(frame.columns,row)) for row in frame.itertuples(index=False,name=None)]
    sdf=spark.createDataFrame(rows,schema)
    cleaned=(sdf.dropna(subset=['date','line_id','ridership']).filter((F.trim('line_id')!='') & ~F.isnan('ridership') & (F.col('ridership')>=0) & (F.col('ridership')!=float('inf'))).dropDuplicates().fillna({'line':'Inconnu','type':'Inconnu'}).groupBy('date','line_id').agg(F.min('line').alias('line'),F.min('type').alias('type'),F.sum('ridership').alias('ridership')).orderBy('date','line_id'))
    result=cleaned.toPandas(); spark.stop(); return result

def records(df):
    return json.loads(df.to_json(orient='records',date_format='iso'))

def write_cloud(db, name, df, run_id, mode):
    from pymongo import ReplaceOne
    col=db[name]; batch=[]
    for i,doc in enumerate(records(df)):
        doc.update(run_id=run_id,source_mode=mode)
        doc['_id']=hashlib.sha256(f'{run_id}:{name}:{i}'.encode()).hexdigest()
        batch.append(ReplaceOne({'_id':doc['_id']},doc,upsert=True))
        if len(batch)==1000: col.bulk_write(batch,ordered=False); batch=[]
    if batch: col.bulk_write(batch,ordered=False)
    col.create_index('run_id'); return col.count_documents({'run_id':run_id})

def read_cloud(db,name,run_id):
    return pd.DataFrame(list(db[name].find({'run_id':run_id},{'_id':0,'run_id':0,'source_mode':0})))

def machine_learning(data):
    x=data.copy(); x['date']=pd.to_datetime(x.date); x['weekday']=x.date.dt.dayofweek; x['month']=x.date.dt.month; x['weekend']=(x.weekday>=5).astype(int)
    profiles=x.groupby('line_id').ridership.agg(mean='mean',std='std').fillna(0)
    profiles['weekend_ratio']=x[x.weekend==1].groupby('line_id').ridership.mean().div(x[x.weekend==0].groupby('line_id').ridership.mean()).replace([np.inf,-np.inf],np.nan).fillna(0)
    profiles=profiles.fillna(0); k=min(3,len(profiles)); assert k>=2,'Au moins deux lignes nécessaires'
    scaled=StandardScaler().fit_transform(profiles); model=KMeans(n_clusters=k,n_init=10,random_state=42); profiles['cluster']=model.fit_predict(scaled)
    labels=profiles.cluster.nunique(); sil=float(silhouette_score(scaled,profiles.cluster)) if 1<labels<len(profiles) else None
    days=sorted(x.date.unique()); assert len(days)>=10,'Au moins 10 dates nécessaires'
    cutoff=pd.Timestamp(days[int(len(days)*.8)]); train=x[x.date<cutoff]; test=x[x.date>=cutoff].copy()
    features=['line_id','type','weekday','month','weekend']; prep=ColumnTransformer([('cat',OneHotEncoder(handle_unknown='ignore'),['line_id','type'])],remainder='passthrough')
    rf=make_pipeline(prep,RandomForestRegressor(n_estimators=60,min_samples_leaf=3,random_state=42,n_jobs=-1)); rf.fit(train[features],train.ridership); test['prediction']=rf.predict(test[features])
    baseline=test.line_id.map(train.groupby('line_id').ridership.mean()).fillna(train.ridership.mean())
    metrics={'cutoff':str(cutoff.date()),'train_rows':len(train),'test_rows':len(test),'mae':float(mean_absolute_error(test.ridership,test.prediction)),'rmse':float(np.sqrt(mean_squared_error(test.ridership,test.prediction))),'r2':float(r2_score(test.ridership,test.prediction)),'baseline_mae':float(mean_absolute_error(test.ridership,baseline)),'silhouette':sil,'clusters':int(labels)}
    test['date']=test.date.dt.strftime('%Y-%m-%d'); return profiles.reset_index(),test[['date','line_id','line','ridership','prediction']],metrics

def charts(data,clusters,predictions,mode,out='outputs'):
    out=Path(out); out.mkdir(exist_ok=True,parents=True); tag=' — '+mode
    daily=data.groupby('date',as_index=False).ridership.sum().sort_values('date'); top=data.groupby('line',as_index=False).ridership.sum().nlargest(12,'ridership'); p=predictions.groupby('date',as_index=False)[['ridership','prediction']].sum()
    figs=[px.line(daily,x='date',y='ridership',title='Fréquentation quotidienne'+tag),px.bar(top,x='line',y='ridership',title='12 lignes les plus fréquentées'+tag),px.scatter(clusters.assign(cluster=clusters.cluster.astype(str)),x='mean',y='std',color='cluster',hover_name='line_id',title='Profils de lignes — K-means'+tag),px.line(p,x='date',y=['ridership','prediction'],title='Observé / prédit — période de test'+tag)]
    for i,f in enumerate(figs,1): f.write_html(out/f'graphique_{i}.html',include_plotlyjs=True)
    return figs
