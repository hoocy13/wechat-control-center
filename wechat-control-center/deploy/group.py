import os,subprocess,json,time,hashlib,threading,http.client,datetime
if os.name=='nt':import msvcrt
else:import fcntl
from pathlib import Path
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor
os.environ['NO_PROXY']='localhost,127.0.0.1'
token=Path(os.getenv('WC_TOKEN',Path.home()/'.wechat-control'/'wx.token'))
wx=['/usr/local/bin/wx' if os.name!='nt' else os.path.expandvars(r'%LOCALAPPDATA%\AgentWechat\wx.exe'),'--token-file',str(token),'--json']
def log(*a):print(datetime.datetime.now().isoformat(timespec='milliseconds'),*a,flush=True)
local=threading.local()
class HubError(RuntimeError):
 def __init__(self,status,data):
  try: code=json.loads(data)['error']['code']
  except Exception: code='unclassified'
  self.status=status
  self.code=code if isinstance(code,str) and code.isidentifier() and len(code)<70 else 'unclassified'
  super().__init__(status,self.code)
def reset():
 c=getattr(local,'c',None)
 if c:c.close()
 local.c=None
def api(path,method='GET'):
 for n in range(2):
  try:
   if not getattr(local,'c',None):local.c=http.client.HTTPConnection('127.0.0.1',6174,timeout=60)
   c=local.c
   c.request(method,path,headers={'Authorization':'Bearer '+token.read_text().strip()})
   r=c.getresponse();data=r.read()
   if r.status!=200:raise HubError(r.status,data)
   return json.loads(data)
  except (OSError,http.client.HTTPException):
   local.c.close();local.c=None
   if method!='GET' or n:raise
def setup():
 global base,account
 a=api('/v1/accounts')['items']
 if len(a)!=1 or a[0]['connection']!='online':raise RuntimeError('account unavailable')
 account=a[0]['id'];base='/v1/accounts/'+quote(account,safe='')+'/'
def msg(mid):return base+'messages/'+quote(mid,safe='')
def packet(v):
 if isinstance(v,dict):return v.get('kind')=='red_packet' or any(packet(i) for i in v.values())
 if isinstance(v,list):return any(packet(i) for i in v)
 return False
def check(mid,t,start,lag):
 tag=hashlib.sha256(mid.encode()).hexdigest()[:12]
 phase='read'
 def ms():return round((time.monotonic()-start)*1000)
 try:
  path=msg(mid);m=api(path)
  if m.get('threadId')!=t or not(str(m.get('appMessageType'))=='2001' or packet(m.get('projection')) or m.get('type')=='red_packet'):return
  del m
  log('packet',tag,'hub_ms',lag,'lookup_ms',ms())
  room=hashlib.sha256(t.encode()).hexdigest()[:6].upper()
  log('room',tag,room)
  if not permitted(room):
   log('policy',tag,'skip')
   return
  phase='claim'
  claim(path+'/red-packet',tag,ms,room)
 except Exception as ex:log('error',phase,tag,type(ex).__name__,str(ex) if isinstance(ex,RuntimeError) else '')
def describe(ex):
 return (ex.status,ex.code) if isinstance(ex,HubError) else (type(ex).__name__,)
def cover(path,tag,phase):
 for n,delay in enumerate((0,.4,1.2)):
  if delay:time.sleep(delay)
  if Path('STOP').exists():return
  try:
   v=api(path)
   log(phase,tag,n+1,v.get('kind'),v.get('redPacketStatus'),'canOpen',v.get('canOpen'))
   return v
  except Exception as ex:
   reset()
   log('read_error',phase,tag,*describe(ex))
   if isinstance(ex,HubError) and ex.status<500:return
def eligible(v):
 return v and v.get('kind')=='lucky_draw' and v.get('canOpen') is True and v.get('redPacketStatus','unopened')=='unopened'
def permitted(room):
 f=Path('monitor-policy.json')
 if not f.exists():return True
 v=json.loads(f.read_text('utf8'))
 return v['mode']=='auto' and room not in v['blocked']
def claim(path,tag,ms,room=None):
 v=cover(path,tag,'inspect')
 for n in range(1,4):
  if not eligible(v) or Path('STOP').exists() or not permitted(room):return
  log('attempt',tag,n,ms())
  safe=False
  try:
   r=api(path+'/open','POST')
   outcome=r.get('outcome')
   log('result',tag,outcome,r.get('redPacketStatus'),'sent',r.get('sent'),'elapsed_ms',ms())
   if outcome=='done':return
  except Exception as ex:
   reset()
   safe=isinstance(ex,HubError) and ex.status==502 and ex.code=='red_packet_status_unavailable'
   log('open_error',tag,n,*describe(ex),'elapsed_ms',ms())
  time.sleep(.35*n)
  v=cover(path,tag,'recheck')
  if not v or v.get('redPacketStatus')=='opened':return
  if not safe or n==3 or not eligible(v):
   log('no_resubmit',tag,n)
   return
  log('retry',tag,n+1)
seen=set()
def dispatch(e,pool):
 d=e.get('data') or {};t=d.get('threadId','');mid=d.get('messageId')
 if e.get('kind')!='message.committed' or not mid or not t.endswith('@chatroom') or d.get('origin') not in ('live','local_send'):return
 if mid in seen:return
 seen.add(mid)
 lag=round((time.time()-datetime.datetime.fromisoformat(e['createdAt']).timestamp())*1000)
 pool.submit(check,mid,t,time.monotonic(),lag)
def stopwatch():
 while not Path('STOP').exists():time.sleep(.5)
 if child and child.poll() is None:child.terminate()
if __name__=='__main__':
 lock=open('listener.lock','a+b')
 if os.name=='nt':msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
 else:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 child=None;threading.Thread(target=stopwatch,daemon=True).start()
 cursor=None;started=time.time()
 with ThreadPoolExecutor(max_workers=3) as pool:
  while not Path('STOP').exists():
   try:
    setup()
    if cursor is None:cursor=json.loads(subprocess.check_output(wx+['--account',account,'events','list','--limit','1'],timeout=12,stderr=subprocess.DEVNULL))['nextCursor']
    child=subprocess.Popen(wx+['--account',account,'events','watch','--after',str(cursor)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    log('watch',child.pid)
    for line in child.stdout:
     if Path('STOP').exists():break
     e=json.loads(line);cursor=e['cursor']
     if e.get('accountId')==account and datetime.datetime.fromisoformat(e['createdAt']).timestamp()>=started:dispatch(e,pool)
    log('stream_exit',child.wait(timeout=2))
   except Exception as ex:log('stream_error',type(ex).__name__)
   finally:
    if child and child.poll() is None:child.terminate()
   time.sleep(3)
 log('stopped')
