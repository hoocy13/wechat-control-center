from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import notify,time,sqlite3
def main():
 with TemporaryDirectory() as temp:
  class Db(sqlite3.Connection):
   def __exit__(self,*args):
    try:return super().__exit__(*args)
    finally:self.close()
  def sandbox():
   c=sqlite3.connect(Path(temp)/'test.sqlite',factory=Db)
   c.row_factory=sqlite3.Row
   return c
  notify.db=sandbox
  notify.init()
  item={'state':'成功','cents':19,'attempt':True,'ms':1900,'ts':'2099-01-01T12:00:00','own':True,'tag':'test1'}
  for n in range(2):notify.queue([item,{**item,'state':'后续已领','tag':'test2'},{**item,'cents':None,'tag':'test3'}])
  assert len(notify.report()['rows'])==1
  keys=[]
  def fake(j):
   keys.append(j['k'])
   if len(keys)==1:raise TimeoutError
   return dict(id='xyz',state='needs_review',destination='filehelper')
  notify.send=fake
  notify.tick()
  assert notify.report()['rows'][0]['status']=='pending'
  with closing(sandbox()) as c:c.execute('update outbox set due=0');c.commit()
  notify.tick();notify.tick()
  assert len(keys)==2 and keys[0]==keys[1] and notify.report()['rows'][0]['status']=='needs_review'
  notify.setpref('instant',False);notify.queue([{**item,'tag':'test4'}])
  assert len(notify.report()['rows'])==1
  print('PASS: dedup, attribution, amount, retry, unknown outcome, mute')
if __name__=='__main__':main()
