import os,sys,time,subprocess,ctypes,msvcrt
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
def notify(s):
 if '--test' in sys.argv: print(s)
 else: ctypes.windll.user32.MessageBoxW(None,s,'微信群红包',0x40040)
def busy():
 with open('listener.lock','a+b') as f:
  f.seek(0)
  try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
  except OSError:return True
  return False
def main():
 stop=Path('STOP')
 if 'stop' in sys.argv:
  stop.touch()
  for _ in range(60):
   if not busy():return notify('监听已停止。')
   time.sleep(.2)
  return notify('已请求停止，正在等待在途请求结束。')
 if busy():return notify('监听进程已在运行，无需重复启动。')
 if '--test' in sys.argv:return notify('未运行')
 import group
 try:group.setup()
 except Exception:return notify('请打开 AgentWechat，确认账号在线且密钥有效，再双击启动。')
 stop.unlink(missing_ok=True)
 with open('group.log','ab') as out,open('group.err','ab') as err:
  offset=out.tell()
  p=subprocess.Popen([str(Path(sys.executable).with_name('python.exe')),'group.py'],stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
 for _ in range(20):
  time.sleep(.5)
  if p.poll()!=None:break
  with open('group.log','rb') as f:
   f.seek(offset);lines=f.read().decode(errors='ignore').splitlines()
  if lines and ' watch ' in lines[-1]:
   pid=int(lines[-1].split()[-1])
   result=subprocess.run(['netstat','-ano','-p','tcp'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
   if any(b'127.0.0.1:6174 ' in l and b'ESTABLISHED' in l and l.split()[-1]==str(pid).encode() for l in result.stdout.splitlines()):return notify('全群自动领取已启动，本地连接已建立。')
 notify('尚未确认连接，请检查 AgentWechat 和 group.log。')
if __name__=='__main__':main()
