"""Reproducible synthetic ML models; no external LLM calls."""
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
TRAIN = {
 'identity': ['failed login attempts', 'unexpected MFA authentication', 'suspicious account access', 'identity sign in failure', 'multiple password attempts', 'privileged account alert'],
 'deployment': ['deployment completed', 'github build failed', 'release pipeline error', 'software rollout success', 'continuous integration job', 'application version deployed'],
 'inventory': ['inventory stock shortage', 'warehouse supply alert', 'inventory replenishment delay', 'stock level decreased', 'product quantity mismatch', 'supplier inventory update'],
 'availability': ['service unavailable', 'API latency increased', 'server health failure', 'network service timeout', 'application error rate', 'endpoint outage']
}
def training_data(seed=42):
    rng=np.random.default_rng(seed)
    return np.column_stack([rng.poisson(2,500),rng.uniform(10,150,500),rng.beta(1,30,500),rng.poisson(4,500)])
class Intelligence:
    def __init__(self):
        x=[s for samples in TRAIN.values() for s in samples]
        y=[label for label,samples in TRAIN.items() for _ in samples]
        self.classifier=make_pipeline(TfidfVectorizer(ngram_range=(1,2)),LogisticRegression(random_state=42))
        self.classifier.fit(x,y)
        self.anomaly=IsolationForest(random_state=42,contamination=.04,n_estimators=80).fit(training_data())
    def classify(self,event):
        probabilities=self.classifier.predict_proba([event['message']])[0]
        i=int(np.argmax(probabilities)); confidence=float(probabilities[i])
        category=str(self.classifier.classes_[i]) if confidence>=.32 else 'unknown'
        vector=[[event['failed_logins'],event['latency_ms'],event['error_rate'],event['event_count']]]
        anomalous=bool(self.anomaly.predict(vector)[0]==-1)
        return {'category':category,'confidence':round(confidence,4),'anomalous':anomalous,'anomaly_score':round(float(-self.anomaly.decision_function(vector)[0]),4)}
