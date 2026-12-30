import sys,pathlib,os,json,sqlite3,hashlib,subprocess
root=pathlib.Path(__file__).resolve().parent
(root/'data').mkdir(exist_ok=True)
worker=pathlib.Path(os.getenv('WC_WORKER',root.parent/'group-monitor'))
worker.mkdir(exist_ok=True,parents=True)
(worker/'group.log').touch(exist_ok=True)
sys.path.insert(0,str(worker))
import group as g
def db():
 c=sqlite3.connect(root/'data/center.db',timeout=8)
 c.row_factory=sqlite3.Row
 return c
with db() as c:
 c.executescript('''pragma journal_mode=WAL;
 create table if not exists receipts(tag text primary key, room text, own integer, cents integer, sent text, claimed text);
 create table if not exists audit(ts text default (datetime('now','localtime')), action text);
 create table if not exists packets(tag text primary key, data text);
 ''')
def enrich():
 g.setup()
 a=g.api('/v1/accounts')['items'][0]
 tags=set()
 for line in (worker/'group.log').read_text().splitlines():
  x=line.split()
  if len(x)>3 and x[1] in ['attempt','result']:tags.add(x[2])
 with db() as c:tags-=set(r[0] for r in c.execute('select tag from receipts where cents is not null'))
 if not tags:return
 args=g.wx+['--account',g.account,'messages','list','--kind','group','--limit','100']
 for _ in range(4):
  j=json.loads(subprocess.check_output(args,timeout=40,stderr=subprocess.DEVNULL))
  for m in j['items']:
   mid=m['id'];tag=hashlib.sha256(mid.encode()).hexdigest()[:12]
   if tag not in tags:continue
   tags.remove(tag)
   r=g.api(g.msg(mid)+'/red-packet?detail=true')
   detail=r.get('detail') or {}
   rec=next((v for v in detail.get('records',[]) if v.get('recipientUsername') and v['recipientUsername']==a['ownUsername']),{})
   room=hashlib.sha256(m['threadId'].encode()).hexdigest()[:6].upper()
   amount=rec.get('amountCents')
   if not amount and r['redPacketStatus']=='opened':amount=detail.get('amountCents') or None
   with db() as c:c.execute('insert or replace into receipts values(?,?,?,?,?,?)',(tag,room,r.get('isSender'),amount,m.get('createdAt'),rec.get('receivedAtText')))
   print(tag,room,amount,flush=True)
  if not tags or not j.get('nextCursor'):break
  args=args[:args.index('--limit')+2]+['--cursor',j['nextCursor']]
if __name__=='__main__':enrich()
