import os,hmac,hashlib,asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI,HTTPException,Header,Depends,Request
from fastapi.responses import FileResponse
from pydantic import ValidationError
from triggerai.schemas import Event,Review
from triggerai.intelligence import Intelligence
from triggerai.policy import plan
from triggerai.store import Store,Conflict
ROOT=Path(__file__).resolve().parents[1]
DEMO=os.getenv('TRIGGERAI_DEMO','true').lower()=='true'
keys={r:os.getenv('TRIGGERAI_'+r.upper()+'_KEY') or ('demo-'+r if DEMO else '') for r in ('producer','reviewer')}
secret=os.getenv('TRIGGERAI_WEBHOOK_SECRET') or ('demo-webhook' if DEMO else '')
if not all(keys.values()) or len(set(keys.values()))!=2 or not secret: raise RuntimeError('Configure distinct keys and webhook secret')
model=Intelligence()
def identity(authorization:str=Header(default='')):
    for role,key in keys.items():
        if hmac.compare_digest(authorization.encode(),('Bearer '+key).encode()):return role
    raise HTTPException(401,'Invalid credential')
def reviewer(role=Depends(identity)):
    if role!='reviewer':raise HTTPException(403,'Reviewer only')
    return role
@asynccontextmanager
async def lifespan(app):
    async def worker():
        while True:
            await asyncio.to_thread(Store().tick)
            await asyncio.sleep(.25)
    task=asyncio.create_task(worker())
    try:yield
    finally:
        task.cancel()
        try:await task
        except asyncio.CancelledError:pass
app=FastAPI(title='TriggerAI Alert',version='0.1.0',lifespan=lifespan)
def submit(event,actor):
    try:return Store().ingest(event.model_dump(),actor,model,plan)
    except Conflict as e:raise HTTPException(409,str(e))
@app.post('/api/events',status_code=202)
def ingest(event:Event,role=Depends(identity)):
    if role!='producer':raise HTTPException(403,'Producer only')
    return submit(event,role)
@app.post('/webhooks/generic',status_code=202)
async def webhook(request:Request,x_signature:str=Header(default='')):
    body=bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body)>16384:raise HTTPException(413,'Payload too large')
    expected='sha256='+hmac.new(secret.encode(),body,hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(),x_signature.encode()):raise HTTPException(401,'Bad signature')
    try:event=Event.model_validate_json(body)
    except ValidationError:raise HTTPException(422,'Invalid event')
    return await asyncio.to_thread(submit,event,'producer')
@app.get('/api/runs')
def runs(role=Depends(identity)):return Store().list_runs()
@app.get('/api/runs/{rid}')
def detail(rid:str,role=Depends(identity)):
    r=Store().detail(rid)
    if not r:raise HTTPException(404,'Unknown run')
    return r
@app.post('/api/runs/{rid}/review')
def review(rid:str,body:Review,role=Depends(reviewer)):
    if not Store().review(rid,role,body.approve):raise HTTPException(409,'Review unavailable')
    return {'status':'queued' if body.approve else 'rejected'}
@app.post('/api/runs/{rid}/replay')
def replay(rid:str,role=Depends(reviewer)):
    if not Store().replay(rid):raise HTTPException(409,'Replay unavailable')
    return {'status':'queued'}
@app.get('/api/stats')
def stats(role=Depends(identity)):return Store().stats()
@app.get('/health')
def health():return {'status':'ok','demo':DEMO,'mode':'local_simulation'}
@app.get('/')
def index():return FileResponse(ROOT/'frontend/index.html')
