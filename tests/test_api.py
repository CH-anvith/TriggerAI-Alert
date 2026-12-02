import hashlib,hmac,json
from fastapi.testclient import TestClient
from api.main import app
def test_auth_and_signature(tmp_path,monkeypatch):
    monkeypatch.setenv('TRIGGERAI_DB',str(tmp_path/'api.db'))
    c=TestClient(app)
    assert c.get('/api/stats').status_code==401
    event={'source':'test','event_id':'one','entity':'device','message':'deployment completed'}
    body=json.dumps(event).encode()
    assert c.post('/webhooks/generic',content=body).status_code==401
    sig='sha256='+hmac.new(b'demo-webhook',body,hashlib.sha256).hexdigest()
    a=c.post('/webhooks/generic',content=body,headers={'X-Signature':sig});assert a.status_code==202
    b=c.post('/webhooks/generic',content=body,headers={'X-Signature':sig});assert b.json()['duplicate']
    assert c.post('/api/runs/'+a.json()['run_id']+'/review',json={'approve':True},headers={'Authorization':'Bearer demo-producer'}).status_code==403
