"""Measured synthetic evaluation; independent test phrases and random seed."""
import json,time
import numpy as np
from sklearn.metrics import classification_report,precision_recall_fscore_support
from triggerai.intelligence import Intelligence,training_data
def benchmark():
    model=Intelligence()
    cases=[('identity','account authentication failure'),('identity','unexpected MFA requests'),('deployment','github release build'),('deployment','application rollout completed'),('inventory','warehouse stock mismatch'),('inventory','supplier replenishment delay'),('availability','API service timeout'),('availability','endpoint latency outage')]
    x=[s for _,s in cases]; y=[label for label,_ in cases]
    start=time.perf_counter(); predicted=model.classifier.predict(x);elapsed=(time.perf_counter()-start)*1000
    normal=training_data(123)[:150];rng=np.random.default_rng(123)
    anomalies=np.column_stack([rng.integers(15,70,50),rng.uniform(400,1000,50),rng.uniform(.3,.9,50),rng.integers(25,80,50)])
    truth=np.array([0]*len(normal)+[1]*len(anomalies)); pred=(model.anomaly.predict(np.vstack([normal,anomalies]))==-1).astype(int)
    p,r,f,_=precision_recall_fscore_support(truth,pred,average='binary',zero_division=0)
    return {'classification_cases':len(cases),'classifier_only_report':classification_report(y,predicted,output_dict=True,zero_division=0),'classification_batch_ms':elapsed,'anomaly_cases':len(truth),'anomaly_precision':float(p),'anomaly_recall':float(r),'anomaly_f1':float(f),'false_alarm_rate':float(pred[:len(normal)].mean()),'limitations':'Synthetic distributions and tiny text corpus; not production or full workflow performance.'}
if __name__=='__main__':print(json.dumps(benchmark(),indent=2))
