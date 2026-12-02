import sqlite3,json,time,uuid,os,hashlib
from contextlib import contextmanager
from .policy import validate
def encode(obj): return json.dumps(obj,sort_keys=True,separators=(',',':'))
def digest(obj): return hashlib.sha256(encode(obj).encode()).hexdigest()
class Conflict(Exception): pass
class Store:
    def __init__(self,path=None): self.path=path or os.getenv('TRIGGERAI_DB','triggerai.db')
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path,timeout=15,isolation_level=None); c.row_factory=sqlite3.Row
        try:
            c.execute('PRAGMA journal_mode=WAL')
            c.executescript("""
            CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,source TEXT,external_id TEXT,entity TEXT,body TEXT,digest TEXT,received REAL,UNIQUE(source,external_id));
            CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,event_id TEXT UNIQUE,decision TEXT,plan TEXT,status TEXT,step INTEGER DEFAULT 0,attempt INTEGER DEFAULT 0,available REAL,owner TEXT,error TEXT,created REAL);
            CREATE TABLE IF NOT EXISTS receipts(run_id TEXT,step INTEGER,action TEXT,at REAL,PRIMARY KEY(run_id,step));
            CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY,run_id TEXT,state TEXT,at REAL);
            """)
            c.execute('BEGIN IMMEDIATE')
            yield c; c.commit()
        except Exception: c.rollback(); raise
        finally: c.close()
    @staticmethod
    def log(c,rid,state): c.execute('INSERT INTO history(run_id,state,at) VALUES(?,?,?)',(rid,state,time.time()))
    def ingest(self,event,actor,model,planner):
        body=encode(event); checksum=digest(event); now=time.time()
        with self.db() as c:
            existing=c.execute('SELECT id,digest FROM events WHERE source=? AND external_id=?',(event['source'],event['event_id'])).fetchone()
            if existing:
                if existing['digest']!=checksum: raise Conflict('Idempotency key reused with different payload')
                row=c.execute('SELECT id,status FROM runs WHERE event_id=?',(existing['id'],)).fetchone()
                return {'run_id':row['id'],'status':row['status'],'duplicate':True}
            related=c.execute('SELECT count(*) FROM events WHERE entity=? AND received>=?',(event['entity'],now-300)).fetchone()[0]+1
            decision=model.classify(event); decision['related_events_5m']=related
            p=planner(decision,related)
            if not validate(p): raise ValueError('Invalid workflow')
            eid=str(uuid.uuid4()); rid=str(uuid.uuid4()); status='review' if p['requires_review'] else 'queued'
            c.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?)',(eid,event['source'],event['event_id'],event['entity'],body,checksum,now))
            c.execute('INSERT INTO runs(id,event_id,decision,plan,status,available,owner,created) VALUES(?,?,?,?,?,?,?,?)',(rid,eid,encode(decision),encode(p),status,now,actor,now))
            self.log(c,rid,status)
            return {'run_id':rid,'status':status,'duplicate':False,'decision':decision,'plan':p}
    def review(self,rid,reviewer,approve):
        with self.db() as c:
            status='queued' if approve else 'rejected'
            if c.execute("UPDATE runs SET status=?,available=? WHERE id=? AND status='review' AND owner<>?",(status,time.time(),rid,reviewer)).rowcount!=1: return False
            self.log(c,rid,status); return True
    def tick(self,fail=False,now=None):
        now=time.time() if now is None else now
        with self.db() as c:
            r=c.execute("SELECT * FROM runs WHERE status IN ('queued','retry') AND available<=? ORDER BY CASE WHEN json_extract(plan,'$.priority')='high' THEN 0 ELSE 1 END,created LIMIT 1",(now,)).fetchone()
            if not r: return None
            rid=r['id']; p=json.loads(r['plan']); step=r['step']
            if not validate(p):
                c.execute("UPDATE runs SET status='dead_letter',error='invalid_plan' WHERE id=?",(rid,)); self.log(c,rid,'dead_letter'); return rid
            if fail:
                attempt=r['attempt']+1; state='dead_letter' if attempt>=3 else 'retry'
                c.execute('UPDATE runs SET status=?,attempt=?,available=?,error=? WHERE id=?',(state,attempt,now+min(60,2**attempt),'simulated_transient_failure',rid)); self.log(c,rid,state); return rid
            # Local receipt and checkpoint commit atomically. No external action is executed.
            c.execute('INSERT OR IGNORE INTO receipts VALUES(?,?,?,?)',(rid,step,p['actions'][step],now))
            nxt=step+1; state='succeeded' if nxt==len(p['actions']) else 'queued'
            c.execute('UPDATE runs SET status=?,step=?,attempt=0,available=?,error=NULL WHERE id=?',(state,nxt,now,rid)); self.log(c,rid,state); return rid
    def replay(self,rid):
        with self.db() as c:
            if c.execute("UPDATE runs SET status='queued',attempt=0,available=?,error=NULL WHERE id=? AND status='dead_letter' AND error='simulated_transient_failure'",(time.time(),rid)).rowcount!=1: return False
            self.log(c,rid,'replayed'); return True
    def list_runs(self):
        with self.db() as c:
            result=[]
            for r in c.execute('SELECT * FROM runs ORDER BY created DESC LIMIT 100'):
                d=dict(r); d['decision']=json.loads(d['decision']);d['plan']=json.loads(d['plan']);result.append(d)
            return result
    def detail(self,rid):
        with self.db() as c:
            r=c.execute('SELECT * FROM runs WHERE id=?',(rid,)).fetchone()
            if not r:return None
            d=dict(r);d['decision']=json.loads(d['decision']);d['plan']=json.loads(d['plan'])
            d['receipts']=[dict(x) for x in c.execute('SELECT * FROM receipts WHERE run_id=? ORDER BY step',(rid,))]
            d['history']=[dict(x) for x in c.execute('SELECT state,at FROM history WHERE run_id=? ORDER BY id',(rid,))]
            return d
    def stats(self):
        with self.db() as c:return {'events':c.execute('SELECT count(*) FROM events').fetchone()[0],'receipts':c.execute('SELECT count(*) FROM receipts').fetchone()[0],'runs':{r[0]:r[1] for r in c.execute('SELECT status,count(*) FROM runs GROUP BY status')}}
