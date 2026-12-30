import os,sys,secrets,shutil,time,pathlib,signal
root=pathlib.Path(__file__).parent
role=os.environ.get('WC_ROLE','node')
worker=pathlib.Path(os.environ['WC_WORKER'])
worker.mkdir(mode=0o700,parents=True,exist_ok=True)
if role=='node':
 shutil.copy2(root/'group.py',worker/'group.py')
import server
if role=='center':
 master=root/'data/admin.code'
 if not master.exists():
  with os.fdopen(os.open(master,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w') as f:f.write(secrets.token_urlsafe(24))
 server.tls()
elif role=='node':
 server.background()
 server.bridge.run(server.snapshot,server.execute)
else:raise ValueError('Invalid role')
