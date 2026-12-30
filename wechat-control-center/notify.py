"""Durable, single-destination notification queue. No chat content accepted from HTTP."""
from store import db,g,root
import json,datetime,time,hashlib,threading,http.client,secrets
from urllib.parse import quote
def init():
 with db() as c:
  c.executescript("""
  create table if not exists settings(key text primary key,value text not null);
  create table if not exists outbox(k text primary key,kind text,ts real,body text,status text default 'pending',tries integer default 0,due real default 0,ref text default '',error text default '');
  """)
  c.execute("insert or ignore into settings values('start',?)",(datetime.datetime.now().isoformat(),))
def pref():
 with db() as c:
  v=dict(c.execute('select * from settings'))
 return {'instant':v.get('instant','1')=='1','daily':v.get('daily','0')=='1','start':v['start']}
def setpref(name,on):
 assert name in ('daily','instant')
 with db() as c:
  c.execute('insert or replace into settings values(?,?)',(name,str(int(on))))
  if name=='instant':
   c.execute("update settings set value=? where key='start'",(datetime.datetime.now().isoformat(),))
   if not on:c.execute("update outbox set status='cancelled' where kind='receipt' and status='pending' and tries=0")
def enqueue(key,kind,text):
 with db() as c:c.execute('insert or ignore into outbox(k,kind,ts,body) values(?,?,?,?)',(key,kind,time.time(),text))
def queue(items):
 p=pref();today=datetime.date.today().isoformat()
 verified=[r for r in items if r['state']=='成功' and r.get('cents') and r['attempt']]
 if p['instant']:
  for r in verified:
   if r['ts']<p['start']:continue
   elapsed=("%.2f 秒"%(r['ms']/1000)) if r.get('ms') else '待核实'
   enqueue('receipt-'+r['tag'],'receipt',f"🧧 已领取 ¥{r['cents']/100:.2f}\n{r['ts'][11:19]} · 群 {r.get('room') or '未关联'}\n{'自己发送' if r.get('own') else '他人发送'} · 处理耗时 {elapsed}")
 if p['daily'] and datetime.datetime.now().hour>=22:
  rows=[r for r in verified if r['ts'][:10]==today]
  enqueue('daily-'+today,'daily',f"红包日报 · {today} 截至当前\n已核实 {len(rows)} 笔，共 ¥{sum(r['cents'] for r in rows)/100:.2f}\n其中自己发送 ¥{sum(r['cents'] for r in rows if r['own'])/100:.2f}")
def report():
 with db() as c:
  rows=[dict(r) for r in c.execute('select kind,ts,status,tries,error from outbox order by ts desc limit 12')]
  beat=c.execute("select value from settings where key='beat'").fetchone()
 return dict(**pref(),rows=rows,alive=bool(beat and time.time()-float(beat[0])<35))
def send(job):
 g.setup()
 key='wc-'+hashlib.sha256((g.account+job['k']).encode()).hexdigest()
 if job['ref']:
  return g.api(g.base+'sends/'+quote(job['ref'],safe=''))
 c=http.client.HTTPConnection('127.0.0.1',6174,timeout=10)
 try:
  c.request('POST',g.base+'sends',json.dumps(dict(threadId='filehelper',text=job['body']),ensure_ascii=False).encode(),{'Authorization':'Bearer '+g.token.read_text().strip(),'Content-Type':'application/json','Idempotency-Key':key})
  r=c.getresponse()
  if r.status not in (200,201,202):raise RuntimeError('HTTP '+str(r.status))
  return json.loads(r.read())
 finally:c.close()
def tick():
 now=time.time()
 with db() as c:
  c.execute('begin immediate')
  c.execute("insert or replace into settings values('beat',?)",(str(now),))
  job=c.execute("select * from outbox where status in ('pending','queued','submitting') and due<=? order by ts limit 1",(now,)).fetchone()
  if not job:return
  c.execute('update outbox set due=?,tries=tries+1 where k=?',(now+90,job['k']))
 status='pending';ref=job['ref'];error=''
 try:
  if now-job['ts']>86400:status='needs_review'
  else:
   r=send(job)
   if r.get('destination')!='filehelper':raise ValueError()
   ref=r['id'];status=r['state']
   if status not in ('queued','submitting','accepted','failed','needs_review','cancelled'):status='needs_review'
 except Exception as e:
  error=type(e).__name__
  if type(e) is RuntimeError and str(e).startswith('HTTP '):error=str(e)
  g.reset()
 if job['tries']>=10 and status in ('pending','queued','submitting'):status='needs_review'
 with db() as c:
  c.execute('update outbox set status=?,ref=?,error=?,due=? where k=?',(status,ref,error,time.time()+(min(60,2**job['tries']) if error else 1),job['k']))
def run():
 import psutil,os
 while not os.getenv('WC_PARENT') or psutil.pid_exists(int(os.environ['WC_PARENT'])):
  try:tick()
  except Exception:time.sleep(3)
  time.sleep(1)
init()
if __name__=='__main__':run()
