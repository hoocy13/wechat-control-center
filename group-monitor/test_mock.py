import group as g
g.base='/test/'
posts=[]
def fake(path,method='GET'):
 if method=='POST':posts.append(path);return {'outcome':'done'}
 if path.endswith('red-packet'):return {'kind':'exclusive' if '/3/' in path else 'lucky_draw','canOpen':'/4/' not in path}
 return {'threadId':'g'+path[-1]+'@chatroom','appMessageType':2001}
g.api=fake
with g.ThreadPoolExecutor(1) as p:
 for i in '112345':
  g.dispatch(dict(kind='message.committed',createdAt=g.datetime.datetime.now().astimezone().isoformat(),data=dict(origin='live',threadId='g'+i+('@chatroom' if i!='5' else ''),messageId=i)),p)
assert posts==['/test/messages/1/red-packet/open','/test/messages/2/red-packet/open']
print('PASS')
