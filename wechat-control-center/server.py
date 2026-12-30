from store import *
import notify,bridge
center_only=os.getenv("WC_ROLE")=="center"
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import FileResponse,Response,JSONResponse
import uvicorn,time,secrets,threading,datetime,psutil,socket,ipaddress,re,qrcode,qrcode.image.svg,io
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
ip=os.getenv('WC_HOST','127.0.0.1')
lan='https://'+ip+':'+os.getenv('WC_PORT','8766')
policy=worker/'monitor-policy.json'
lock=threading.Lock()
sessions={}
codes={}
fails={}
def now():return datetime.datetime.now().isoformat(timespec='seconds')
def local(req):return not center_only and req.client.host=='127.0.0.1' and req.url.scheme=='http'
@app.middleware('http')
async def guard(req:Request,nxt):
 here=local(req)
 host='127.0.0.1:8765' if here else ip+':8766'
 if center_only and req.headers.get('host','').split(':')[0]!=ip:return Response(status_code=403)
 if not center_only and (req.headers.get('host')!=host or (not here and (req.url.scheme!='https' or ipaddress.ip_address(req.client.host) not in ipaddress.ip_network(os.getenv('WC_NETWORK','127.0.0.0/8'))))):return Response(status_code=403)
 if center_only and req.url.scheme!='https':return Response(status_code=403)
 if req.url.path.startswith('/api/'):
  if req.headers.get('x-center')!='1' or req.headers.get('sec-fetch-site','same-origin')!='same-origin':return Response(status_code=403)
  if not here and req.url.path!='/api/login' and sessions.get(req.cookies.get('wc'),0)<time.time():return Response(status_code=401)
 r=await nxt(req)
 r.headers.update({'Cache-Control':'no-store','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'","Referrer-Policy":"no-referrer"})
 return r
@app.get('/')
def home():return FileResponse(root/'static/index.html')
@app.get('/assets/{name}')
def asset(name:str):
 if name not in ['app.js','lucide.min.js','style.css']:raise HTTPException(404)
 return FileResponse(root/'static'/name)
@app.post('/api/pair')
def pair(req:Request):
 if not admin(req):raise HTTPException(403)
 code=str(secrets.randbelow(90000000)+10000000);codes.clear();codes[code]=time.time()+180
 im=qrcode.make(lan,image_factory=qrcode.image.svg.SvgPathImage)
 import base64
 buf=io.BytesIO();im.save(buf)
 return dict(url=lan,code=code,qr='data:image/svg+xml;base64,'+base64.b64encode(buf.getvalue()).decode(),fp=fingerprint)
@app.post('/api/login')
def login(req:Request,data:dict):
 client=req.client.host
 fails[client]=[i for i in fails.get(client,[]) if i>time.time()-60]
 if len(fails[client])>=6:raise HTTPException(429)
 master=center_only and secrets.compare_digest(str(data.get('code')).encode(),(root/'data/admin.code').read_bytes().strip())
 if not master and codes.pop(str(data.get('code')),0)<time.time():
  fails[client].append(time.time());raise HTTPException(401)
 sid=secrets.token_urlsafe(32);sessions[sid]=time.time()+43200
 if master:masters.add(sid)
 r=JSONResponse({'ok':True});r.set_cookie('wc',sid,secure=True,httponly=True,samesite='strict',max_age=43200);return r
@app.post('/api/logout')
def logout(req:Request):
 if local(req):sessions.clear();codes.clear()
 else:sessions.pop(req.cookies.get('wc'),None)
 return {}
masters=set()
def admin(req):return local(req) or (center_only and req.cookies.get('wc') in masters)
app.post('/node/poll')(bridge.exchange)
@app.get('/api/ca')
def public_cert(req:Request):
 if not admin(req):raise HTTPException(403)
 return FileResponse(root/'data/local.pem',filename='center.pem')
@app.post('/api/nodes')
def manage(req:Request,data:dict):
 if not admin(req):raise HTTPException(403)
 if data.get('remove'):
  with db() as c:c.execute('delete from nodes where id=?',(data['remove'],))
  audit('unbind');return {}
 audit('register')
 return dict(**bridge.register(data.get('name','').strip()),url=lan)
def config():return json.loads(policy.read_text('utf8')) if policy.exists() else dict(mode='auto',blocked=[])
def health():
 for p in psutil.process_iter(['name','pid']):
  try:
   if not p.info['name'].lower().startswith('python') or not any(pathlib.Path(x).name=='group.py' for x in p.cmdline()) or pathlib.Path(p.cwd())!=worker:continue
   online=any(c.status=='ESTABLISHED' and c.raddr and c.raddr.port==6174 for ch in p.children() if ch.name() in ('wx.exe','wx') for c in ch.net_connections('tcp'))
   return dict(pid=p.pid,connected=online,since=int(p.create_time()),updated=p.create_time()>=(worker/'group.py').stat().st_mtime)
  except (psutil.Error,OSError):continue
 return dict(pid=None,connected=False,since=None,updated=True)
def audit(s):
 with db() as c:c.execute('insert into audit(action) values(?)',(s,))
@app.post('/api/control')
def control(data:dict,node:str='local'):
 if node!='local':return bridge.command(node,data.get('act'),data.get('room',''))
 if center_only:raise HTTPException(409,'请选择已连接的节点')
 return execute(data)
def execute(data):
 with lock:
  act=data.get('act');h=health();v=config()
  if act=='login' and os.getenv('WC_ROLE')=='node':return bridge.login_qr(data['id'])
  if act in ('daily_on','daily_off','instant_on','instant_off'):
   notify.setpref(act.split('_')[0],act.endswith('_on'))
  elif act=='test':
   if not notify.report()['alive']:raise HTTPException(409,'通知服务离线')
   notify.enqueue('test-'+str(int(time.time()/60)),'test','微信控制中心 · 文件传输助手通知测试 '+now()[11:19])
  elif act in ('block','allow','listen','auto'):
   if h['pid'] and not h['updated']:raise HTTPException(409,'请先重启监听以加载新版本')
   if act in ('block','allow'):
    k=str(data.get('room'))
    if not re.fullmatch('[A-F0-9]{6}',k):raise HTTPException(400)
    b=set(v['blocked']);(b.add if act=='block' else b.discard)(k);v['blocked']=sorted(b)
   else:v['mode']=act
   tmp=policy.with_suffix('.tmp');tmp.write_text(json.dumps(v));tmp.replace(policy)
  elif act in ('start','stop','restart'):
   stop=worker/'STOP'
   if act!='start':
    stop.touch()
    for _ in range(40):
     if not health()['pid']:break
     time.sleep(.3)
    if health()['pid']:raise HTTPException(409,'停止请求已发出，等待在途请求完成')
   if act!='stop' and not health()['pid']:
    try:g.setup()
    except Exception:raise HTTPException(409,'请检查微信登录与访问密钥')
    stop.unlink(missing_ok=True)
    with open(worker/'group.log','ab') as out,open(worker/'group.err','ab') as err:
     proc=subprocess.Popen([sys._base_executable,str(worker/'group.py') if os.name!='nt' else 'group.py'],cwd=worker,stdout=out,stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
     threading.Thread(target=proc.wait,daemon=True).start()
    for _ in range(16):
     time.sleep(.4)
     if health()['connected']:break
    if not health()['connected']:raise HTTPException(409,'尚未确认连接，请查看运行日志')
  else:raise HTTPException(400)
  audit(act+' '+str(data.get('room',''))[:6]);return health()
def parse():
 rows={};logs=(worker/'group.log').read_text(errors='replace').splitlines()
 for l in logs:
  x=l.split()
  if len(x)<3:continue
  dt,k,t=x[:3]
  if k=='error' and len(x)>3:t=x[3]
  if k=='packet':
   rows[t]=dict(tag=t,ts=dt,lag=int(x[4]),state='待核实',ms=None,retry=0,attempt=False,events=[])
  if t not in rows:continue
  r=rows[t];r['events'].append(l)
  if k=='attempt':r['attempt']=True;r['retry']=max(0,len([a for a in r['events'] if ' attempt ' in a])-1)
  if k=='result':
   r['state']='成功' if x[3]=='done' else '待核实' if x[3]=='unknown' else '未领取'
   if 'elapsed_ms' in x:r['ms']=int(x[-1])
  if k in ['error','open_error','read_error']:r['state']='异常'
  if k=='skip' or (k=='inspect' and 'canOpen False' in l):r['state']='跳过'
  if k=='recheck' and ' opened ' in l:r['state']='复查已领'
  if k=='policy':r['state']='仅记录'
 with db() as c:
  for tag,r in rows.items():
   c.execute('insert into packets values(?,?) on conflict(tag) do update set data=excluded.data where data!=excluded.data',(tag,json.dumps(r)))
  items=[]
  for v in c.execute('select data,room,own,cents,sent,claimed from packets left join receipts using(tag)'):
   a=dict(v);r=json.loads(a.pop('data'));r.update(a)
   if r['state']=='异常' and r['cents']:r['state']='后续已领'
   if not r['room']:
    for line in r['events']:
     if ' room ' in line:r['room']=line.split(' room ')[1][:6]
   items.append(r)
  logs+=['T'.join(v['ts'].split())+' control '+v['action'] for v in c.execute('select * from audit order by rowid desc limit 100')]
 return sorted(items,key=lambda x:x['ts'],reverse=True),sorted(logs,reverse=True)[:120]
@app.get('/api/state')
def state(req:Request,node:str='local'):
 nodes=bridge.nodes()
 if node!='local':
  v=bridge.snapshot(node)
 elif center_only:
  v=dict(items=[],logs=[],online=False,config=config(),health=dict(pid=None,connected=False,updated=True,since=None),notify=notify.report(),time=now())
 else:v=snapshot()
 exp,img=bridge.qr_cache.get(node,(0,None))
 local_online=False
 if not center_only:
  if node=='local':local_online=v['online']
  else:
   try:local_online=g.api('/v1/accounts')['items'][0]['connection']=='online'
   except Exception:pass
 return dict(**v,localOnline=local_online,qr=img if exp>time.time() else None,local=admin(req),nodes=nodes,lan=lan,centerOnly=center_only)
def snapshot():
 items,logs=parse()
 try:online=g.api('/v1/accounts')['items'][0]['connection']=='online'
 except Exception:online=False
 return dict(items=items,logs=logs,health=health(),online=online,config=config(),notify=notify.report(),time=now())
def sync():
 old=None;last=0
 while True:
  try:
   f=worker/'group.log';v=f.stat().st_size
   if v!=old or time.time()-last>=30:
    items,_=parse()
    if any(r['state']=='成功' and not r['cents'] for r in items):
     enrich();items,_=parse()
    notify.queue(items);old=v;last=time.time()
  except Exception as ex:print('sync',type(ex).__name__,flush=True);time.sleep(5)
  time.sleep(1)
def notifications():
 while True:
  proc=subprocess.Popen([sys.executable,str(root/'notify.py')],cwd=root,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),env=dict(os.environ,WC_PARENT=str(os.getpid())))
  proc.wait();time.sleep(3)
def background():
 for fn in (sync,notifications):threading.Thread(target=fn,daemon=True).start()
def tls():
 from cryptography import x509
 from cryptography.hazmat.primitives import hashes,serialization
 from cryptography.hazmat.primitives.asymmetric import rsa
 from cryptography.x509.oid import NameOID
 pem=root/'data/local.pem';key=root/'data/local.key'
 if not pem.exists():
  k=rsa.generate_private_key(public_exponent=65537,key_size=2048)
  name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,ip)])
  dt=datetime.datetime.now(datetime.UTC)
  cert=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key()).serial_number(x509.random_serial_number()).not_valid_before(dt-datetime.timedelta(days=1)).not_valid_after(dt+datetime.timedelta(days=360)).add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(ip))]),False).sign(k,hashes.SHA256())
  pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM));key.write_bytes(k.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
 global fingerprint
 fingerprint=x509.load_pem_x509_certificate(pem.read_bytes()).fingerprint(hashes.SHA256()).hex(':')
 uvicorn.run(app,host='0.0.0.0' if center_only else ip,port=8766,ssl_keyfile=str(key),ssl_certfile=str(pem),proxy_headers=False,access_log=False)
fingerprint=''
if __name__=='__main__':
 import msvcrt
 guardfile=open(root/'data/app.lock','a+b');msvcrt.locking(guardfile.fileno(),msvcrt.LK_NBLCK,1)
 background()
 threading.Thread(target=tls,daemon=True).start()
 if os.getenv('WC_CENTER'):threading.Thread(target=bridge.run,args=(snapshot,execute),daemon=True).start()
 uvicorn.run(app,host='127.0.0.1',port=8765,proxy_headers=False,access_log=False)
