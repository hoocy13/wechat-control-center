from pathlib import Path
import os,sys,subprocess,time,webbrowser,urllib.request
root=Path(__file__).parent.resolve()
os.chdir(root)
url='http://127.0.0.1:8765/'
def ready():
 try:
  with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url,timeout=1) as r:return '微信控制中心'.encode() in r.read()
 except Exception:return False
if not ready():
 with open('data/service.log','ab') as log:
  subprocess.Popen([str(root/'.venv/Scripts/python.exe'),'server.py'],stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
 for _ in range(40):
  if ready():break
  time.sleep(.25)
if '--silent' not in sys.argv and ready():webbrowser.open(url)
