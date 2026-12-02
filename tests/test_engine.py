import pytest
from triggerai.intelligence import Intelligence
from triggerai.policy import plan,validate
from triggerai.store import Store,Conflict
from triggerai.schemas import Event
@pytest.fixture(scope='module')
def model():return Intelligence()
@pytest.fixture
def store(tmp_path):return Store(tmp_path/'test.db')
def event(i='1',**kwargs):
    return Event(source='test',event_id=i,entity='demo',message='deployment completed',failed_logins=2,latency_ms=60,error_rate=.02,event_count=4,**kwargs).model_dump()
def ingest(store,model,e):return store.ingest(e,'producer',model,plan)
def test_dedupe(store,model):
    e=event();a=ingest(store,model,e);b=ingest(store,model,e)
    assert a['run_id']==b['run_id'] and b['duplicate']
    with pytest.raises(Conflict):ingest(store,model,dict(e,message='changed'))
def test_execution(store,model):
    a=ingest(store,model,event());rid=a['run_id']
    if a['status']=='review':assert store.review(rid,'reviewer',True)
    for _ in range(4):store.tick()
    r=store.detail(rid);assert r['status']=='succeeded' and len(r['receipts'])==len(r['plan']['actions'])
    assert store.tick() is None
def test_review(store,model):
    e=dict(event(),message='failed login attempts unexpected MFA',failed_logins=60)
    a=ingest(store,model,e);rid=a['run_id']
    assert a['status']=='review' and store.tick() is None
    assert not store.review(rid,'producer',True)
    assert store.review(rid,'reviewer',True) and not store.review(rid,'reviewer',True)
def test_retry_replay(store,model):
    a=ingest(store,model,event());rid=a['run_id']
    if a['status']=='review':store.review(rid,'reviewer',True)
    import time
    now=time.time()
    store.tick(now=now);before=store.detail(rid)['step']
    for i in range(3):store.tick(fail=True,now=now+100*(i+1))
    assert store.detail(rid)['status']=='dead_letter'
    assert store.replay(rid) and store.detail(rid)['step']==before
    for _ in range(4):store.tick()
    r=store.detail(rid);assert r['status']=='succeeded' and len(r['receipts'])==len(r['plan']['actions'])
def test_correlation(store,model):
    for i in range(3):a=ingest(store,model,event(str(i)))
    assert a['decision']['related_events_5m']==3 and a['status']=='review'
def test_policy():assert not validate({'actions':['execute_shell']})
def test_anomaly(model):assert model.classify(dict(event(),failed_logins=100,latency_ms=1000,error_rate=.95,event_count=100))['anomalous']
