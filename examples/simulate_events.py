"""Send fictional events to the running local demo."""
import json,urllib.request,uuid
if __name__=='__main__':
    for text in ['deployment completed','failed login attempts unexpected MFA','inventory stock shortage']:
        body=json.dumps({'source':'example','event_id':str(uuid.uuid4()),'entity':'demo-device','message':text}).encode()
        req=urllib.request.Request('http://127.0.0.1:8002/api/events',data=body,headers={'Authorization':'Bearer demo-producer','Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=10) as r:print(r.read().decode())
