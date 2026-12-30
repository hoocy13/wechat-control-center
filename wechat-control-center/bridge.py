"""One outbound HTTPS connection per node. Only state and allow-listed commands cross it."""
import os,json,time,hashlib,secrets,re,ssl,http.client,threading
from urllib.parse import urlsplit
from fastapi import HTTPException,Request
from store import db,root,worker
qr_cache={}
ACTIONS={'login','listen','auto','start','stop','restart','block','allow','instant_on','instant_off','daily_on','daily_off','test'}
with db() as c:
 c.executescript("""
 create table if not exists nodes(id text primary key,name text,keyhash text unique,last real default 0,payload text,cmd text,ack text);
 create table if not exists applied(id text primary key, result text);
 """)
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def register(name):
 if not re.fullmatch(r'[\w .-]{1,24}',name):raise HTTPException(400,'请输入 1 至 24 个中英文字符或数字')
 key=secrets.token_urlsafe(32);nid=secrets.token_hex(6)
 with db() as c:c.execute('insert into nodes(id,name,keyhash) values(?,?,?)',(nid,name,digest(key)))
 return dict(id=nid,key=key)
def nodes():
 with db() as c:rows=c.execute('select id,name,last,ack,cmd,payload from nodes order by rowid').fetchall()
 return [dict(id=r['id'],name=r['name'],last=r['last'],pending=bool(r['cmd'] and json.loads(r['cmd'])['until']>time.time()),ack=r['ack'],active=r['last']>time.time()-18,online=json.loads(r['payload'] or '{}').get('online') is True) for r in rows]
def snapshot(nid):
 with db() as c:r=c.execute('select * from nodes where id=?',(nid,)).fetchone()
 if not r or not r['payload']:raise HTTPException(409,'节点尚未连接')
 v=json.loads(r['payload'])
 if r['last']<time.time()-18:v.update(online=False,stale=True,health=dict(connected=False,pid=None,updated=True,since=None))
 return v
def command(nid,act,room):
 if act not in ACTIONS or (act in ('block','allow') and not re.fullmatch('[A-F0-9]{6}',room)):raise HTTPException(400)
 cmd=dict(id=secrets.token_hex(12),act=act,room=room,until=time.time()+40)
 with db() as c:
  c.execute('begin immediate')
  r=c.execute('select * from nodes where id=?',(nid,)).fetchone()
  if not r or r['last']<time.time()-18:raise HTTPException(409,'节点不在线')
  if r['cmd'] and json.loads(r['cmd'])['until']>time.time():raise HTTPException(409,'上次操作尚未返回')
  c.execute('update nodes set cmd=?,ack=null where id=?',(json.dumps(cmd),nid))
 return {'pending':True}
async def exchange(req:Request):
 if req.url.scheme!='https':raise HTTPException(403)
 key=req.headers.get('authorization','').removeprefix('Bearer ')
 with db() as c:r=c.execute('select id from nodes where keyhash=?',(digest(key),)).fetchone()
 if not r:raise HTTPException(401)
 raw=await req.body()
 if len(raw)>1500000:raise HTTPException(413)
 body=json.loads(raw);v=body['snapshot'];ack=body.get('ack') or {}
 # Reject markup in all remote data before it can reach the dashboard.
 if any(ch in json.dumps(v,ensure_ascii=False) for ch in ['<','>','&',chr(92)]):raise HTTPException(400)
 if set(v)!=set('items logs health online config time notify'.split()):raise HTTPException(400)
 with db() as c:
  c.execute('begin immediate')
  n=c.execute('select cmd from nodes where id=?',(r['id'],)).fetchone()
  if not n:raise HTTPException(403)
  if ack.get('qr') and re.fullmatch(r'[A-Za-z0-9+/=]{1,400000}',ack['qr']):
   qr_cache[r['id']]=(time.time()+100,ack['qr'])
  if v['online']:qr_cache.pop(r['id'],None)
  cmd=json.loads(n['cmd'] or 'null')
  if cmd and (ack.get('id')==cmd['id'] or cmd['until']<time.time()):
   state=('已完成' if ack.get('ok') else '执行失败') if ack.get('id')==cmd['id'] else '未确认'
   c.execute('update nodes set cmd=null,ack=? where id=?',(state,r['id']));cmd=None
  c.execute('update nodes set last=?,payload=? where id=?',(time.time(),json.dumps(v),r['id']))
 return {'command':cmd}
def run(snapshot_fn,action_fn):
 url=urlsplit(os.environ['WC_CENTER'])
 if url.scheme!='https' or url.path not in ('','/'):raise ValueError('HTTPS origin required')
 ca=os.environ.get('WC_CA') or None
 ctx=ssl.create_default_context(cafile=ca)
 key=open(os.environ['WC_NODE_FILE']).read().strip()
 ack=None;connected=False
 while True:
  try:
   s=snapshot_fn();s['items']=s['items'][:300];s['logs']=s['logs'][:50]
   conn=http.client.HTTPSConnection(url.hostname,url.port,context=ctx,timeout=10)
   try:
    conn.request('POST','/node/poll',json.dumps(dict(snapshot=s,ack=ack)).encode(),{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    res=conn.getresponse()
    if res.status!=200:raise RuntimeError(res.status)
    cmd=json.loads(res.read())['command']
   finally:conn.close()
   if not connected:print('center connected',flush=True)
   connected=True
   if cmd and cmd['act'] in ACTIONS and cmd['until']>time.time():
    k=cmd['id']
    with db() as c:new=c.execute("insert or ignore into applied values(?,'0')",(k,)).rowcount
    if new:
     try:
      result=action_fn(cmd)
      with db() as c:c.execute("update applied set result='1' where id=?",(k,))
     except Exception as e:print('command failed',type(e).__name__,flush=True)
    with db() as c:ack=dict(id=k,ok=c.execute('select result from applied where id=?',(k,)).fetchone()[0]=='1')
    if new and cmd['act']=='login' and ack['ok']:ack['qr']=result
    continue
   ack=None
  except Exception as e:
   if connected or not getattr(run,'warned',False):print('center unavailable',type(e).__name__,getattr(e,'args',[])[:1] if type(e)==RuntimeError else '',flush=True)
   run.warned=True;connected=False
  time.sleep(3 if connected else 6)

def login_qr(k):
 import base64
 from store import g
 from urllib.parse import quote
 def post(path,body):
  c=http.client.HTTPConnection('127.0.0.1',6174,timeout=12)
  try:
   c.request('POST',path,json.dumps(body),{'Authorization':'Bearer '+g.token.read_text().strip(),'Idempotency-Key':k+str(len(path)),'Content-Type':'application/json'})
   r=c.getresponse()
   if r.status not in (200,201,202):raise RuntimeError(r.status)
   return json.loads(r.read())
  finally:c.close()
 a=g.api('/v1/accounts')['items']
 if not a:
  post('/v1/accounts',{'alias':'node-account'})
  a=g.api('/v1/accounts')['items']
 if len(a)!=1 or a[0].get('connection')=='online':raise RuntimeError('account unavailable')
 base='/v1/accounts/'+quote(a[0]['id'],safe='')
 op=post(base+'/auth/login',{'allowQr':True,'forceQr':True})
 for _ in range(24):
  time.sleep(.5)
  c=http.client.HTTPConnection('127.0.0.1',6174,timeout=5)
  try:
   c.request('GET',base+'/account-operations/'+quote(op['id'],safe='')+'/qr',headers={'Authorization':'Bearer '+g.token.read_text().strip()})
   r=c.getresponse();raw=r.read(300000)
   if r.status==200 and raw.startswith(b'\x89PNG'):return base64.b64encode(raw).decode()
  finally:c.close()
 raise RuntimeError('QR not available')
