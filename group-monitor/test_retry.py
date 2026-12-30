import group as g
g.time.sleep=lambda _:None
g.log=lambda *a:None
def case(name,actions,expected):
 calls=[]
 def fake(path,method='GET'):
  calls.append(method[0])
  x=actions.pop(0)
  if isinstance(x,Exception):raise x
  return x
 g.api=fake
 g.claim('/mock','test',lambda:0)
 assert ''.join(calls)==expected and not actions,(name,calls)
 print(name,'PASS')
u=dict(kind='lucky_draw',redPacketStatus='unopened',canOpen=True)
o=dict(kind='lucky_draw',redPacketStatus='opened',canOpen=False)
e=g.HubError(502,b'{"error":{"code":"red_packet_status_unavailable"}}')
case('retry success',[u,e,u,dict(outcome='done')],'GPGP')
case('cap',[u,e,u,e,u,e,u],'GPGPGPG')
case('already claimed',[u,e,o],'GPG')
case('unknown',[u,dict(outcome='unknown'),u],'GPG')
case('lost reply',[u,TimeoutError(),u],'GPG')
case('generic gateway',[u,g.HubError(502,b'bad gateway'),u],'GPG')
case('read recovery',[e,u,dict(outcome='done')],'GGP')
case('read exhausted',[u,e,e,e,e],'GPGGG')
case('refused',[u,dict(outcome='refused'),u],'GPG')
case('exclusive',[dict(u,kind='exclusive')],'G')
