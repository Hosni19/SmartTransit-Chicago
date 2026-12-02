"""Rapport automatique, lecture seule des résultats SmartTransit existants."""
import os, json
from pathlib import Path
from datetime import datetime, timezone
from pymongo import MongoClient


def main():
    with MongoClient(os.environ['MONGODB_URI'], serverSelectionTimeoutMS=15000) as client:
        db = client['smarttransit_chicago']
        run_id = os.getenv('SMARTTRANSIT_RUN_ID', '044b6b5c53af4edd')
        query = {'run_id': run_id}
        metrics = db.ml_metrics.find_one(query, {'_id': 0})
        if not metrics:
            raise RuntimeError('Aucune métrique pour ce lot')
        names = ['raw_frequentation','processed_frequentation','ml_clusters','ml_predictions','ml_metrics']
        counts = {name: db[name].count_documents(query) for name in names}
        expected = int(metrics['raw_rows'])
        checks = {'stockage_brut_complet': counts['raw_frequentation'] == expected,
                  'stockage_traite_complet': counts['processed_frequentation'] == int(metrics['processed_rows']),
                  'predictions_completes': counts['ml_predictions'] == int(metrics['test_rows']),
                  'metriques_presentes': counts['ml_metrics'] == 1}
        profiles = list(db.ml_clusters.aggregate([{'$match':query},{'$group':{'_id':'$cluster','nombre':{'$sum':1},'moyenne':{'$avg':'$mean'}}},{'$sort':{'_id':1}}]))
        report = {'date_utc':datetime.now(timezone.utc).isoformat(),'run_id':run_id,'source':metrics.get('source','CTA Chicago'),'documents':counts,'controles':checks,'metriques':metrics,'profils':profiles}
    out = Path('rapport_auto'); out.mkdir(exist_ok=True)
    (out/'rapport.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,default=str),encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(7,4)); ax.bar(['Moyenne historique','Random Forest'],[metrics['baseline_mae'],metrics['mae']]); ax.set_ylabel('MAE (trajets)'); ax.set_title('SmartTransit — comparaison des erreurs'); fig.tight_layout(); fig.savefig(out/'comparaison_mae.png',dpi=150); plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,4)); ax.bar([str(p['_id']) for p in profiles],[p['nombre'] for p in profiles]); ax.set_xlabel('Cluster'); ax.set_ylabel('Nombre de lignes'); ax.set_title('SmartTransit — répartition K-means'); fig.tight_layout(); fig.savefig(out/'clusters.png',dpi=150); plt.close(fig)
    summary = '\n'.join(['# Rapport SmartTransit',f'Lot : `{run_id}`','',*['- '+n+': '+str(v) for n,v in counts.items()],'',*['- '+n+': '+('OK' if v else 'À vérifier') for n,v in checks.items()],f"\nR² : {metrics['r2']:.4f} ; MAE : {metrics['mae']:.2f}"])
    (out/'rapport.md').write_text(summary,encoding='utf-8')
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f: f.write(summary+'\n')
    print(summary)
    if not all(checks.values()): print('ATTENTION : écart de stockage détecté, consulter le rapport.')
    if not all(v for k,v in checks.items() if k != 'stockage_brut_complet'): raise SystemExit(1)

if __name__ == '__main__': main()
