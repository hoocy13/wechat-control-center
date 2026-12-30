let selected=sessionStorage.selected||'local'
const $=s=>document.querySelector(s),dlg=$('dialog'),views=['运行概览','自动领取','领取记录','数据统计','群聊管理','系统日志','账号与节点','通知中心'],icons=['layout-dashboard','radio','receipt-text','chart-no-axes-combined','users','scroll-text','server','bell']
let d,page=0,range=1,filter='全部',busy=false,loading=false,stamp='',timer
const i=n=>'<i data-lucide="'+n+'"></i>',btn=(a,t,n='',c='')=>'<button class="'+c+'" data-act="'+a+'">'+(n?i(n):'')+t+'</button>',esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;'),money=v=>'¥'+(v/100).toFixed(2),sec=v=>v==null?'—':(v/1000).toFixed(2)+' s',line=(a,b)=>'<div class="line"><span class="muted">'+a+'</span><span>'+b+'</span></div>',pill=(s,c='ok')=>'<span class="pill '+c+'">'+s+'</span>',head=(a,b='')=>'<div class="panelhead"><h2>'+a+'</h2>'+b+'</div>',empty=t=>'<div class="empty">'+t+'</div>',room=r=>r.room?'群 '+r.room:'未关联',ok=r=>r.state==='成功',rate=(n,m)=>m?(100*n/m).toFixed(1)+'%':'—',sum=rs=>rs.reduce((a,r)=>a+(r.cents||0),0)
document.documentElement.classList.toggle('dark',localStorage.dark==='1')
function toast(t){clearTimeout(timer);$('#toast').textContent=t;$('#toast').hidden=false;timer=setTimeout(()=>$('#toast').hidden=true,3800)}
function modal(t,b){dlg.innerHTML=head(t,btn('close','','x','plain'))+b;dlg.showModal();lucide.createIcons()}
async function api(path,body){let r=await fetch('/api/'+path+(['state','control'].includes(path)?'?node='+encodeURIComponent(selected):''),{headers:{'X-Center':'1','Content-Type':'application/json'},...(body?{method:'POST',body:JSON.stringify(body)}:{})});if(!r.ok){if(r.status===401)throw Error('请配对');throw Error(r.status===429?'尝试过多，请稍后再试':(await r.json()).detail||'操作未成功')}return r.json()}
function nav(){
 $('nav').innerHTML=views.map((v,j)=>(j===0?'<small>工作台</small>':j===1?'<small>红包管理</small>':j===5?'<small>系统管理</small>':'')+btn('p'+j,'<span class="desk">'+v+'</span><span class="mob">'+['概览','控制','记录','统计','群聊','日志','账号','通知'][j]+'</span>',icons[j],page===j?'active':'')).join('')
 $('#crumb').innerHTML='<span class="muted desk">微信控制中心　/</span><span class="mob">微信控制中心</span><b class="desk">'+views[page]+'</b>'
 $('#toolbar').innerHTML=pill(d.online?'微信在线':'微信离线',d.online?'ok':'bad')+(d.local?btn('pair','手机访问','smartphone'):btn('logout','退出'))+btn('theme','',document.documentElement.classList.contains('dark')?'sun':'moon','plain')+btn('refresh','','refresh-cw','plain')
}
function metrics(rs){
 let a=rs.filter(x=>x.attempt),b=a.filter(ok),t=b.filter(x=>x.ms!=null),v=t.length?t.reduce((z,x)=>z+x.ms,0)/t.length:null
 return '<div class="grid">'+[['自动领取金额',money(sum(b)),b.some(x=>!x.cents)?b.filter(x=>!x.cents).length+' 笔金额待核实':'已核实本人领取记录','wallet','r'],['成功领取',b.length+' 笔','共尝试 '+a.length+' 笔','gift','g'],['领取成功率',rate(b.length,a.length),'重试 '+a.reduce((z,x)=>z+x.retry,0)+' 次','circle-check',''],['平均处理耗时',sec(v),'仅统计成功请求','timer','']].map(([l,m,s,n,c])=>'<section class="metric">'+line(l,'<span class="icon '+c+'">'+i(n)+'</span>')+'<strong>'+m+'</strong><small>'+s+'</small></section>').join('')+'</div>'
}
function chart(rs){
 let arr=rs.filter(x=>x.attempt).slice(0,innerWidth<620?5:12).reverse()
 if(!arr.length)return empty('暂无领取尝试')
 let w=innerWidth<620?330:580,x=j=>52+j*(w-82)/Math.max(1,arr.length-1),y=r=>r.ms==null?154:154-r.ms/Math.max(3000,...arr.map(v=>v.ms||0))*134
 let svg='<svg class="chart" viewBox="0 0 '+w+' 190">'
 for(let j=0;j<=3;j++){let h=154-j*134/3;svg+='<path stroke="var(--line)" stroke-dasharray="4 4" d="M32 '+h+' H'+(w-8)+'"/><text x="0" y="'+(h+4)+'">'+(j*Math.max(3000,...arr.map(v=>v.ms||0))/3000).toFixed(1)+'s</text>'}
 let pts=arr.map((r,j)=>r.ms==null?'':((j&&arr[j-1].ms!=null)?'L':'M')+x(j)+' '+y(r)).join(' ')
 svg+='<path d="'+pts+'" stroke="var(--a)" stroke-width="2" fill="none"/>'
 return svg+arr.map((r,j)=>'<g data-id="'+r.tag+'" style="cursor:pointer"><circle cx="'+x(j)+'" cy="'+y(r)+'" r="5" fill="'+(ok(r)?'var(--a)':'var(--red)')+'"/><text text-anchor="middle" x="'+x(j)+'" y="'+(y(r)-11)+'">'+(r.ms==null?'异常':sec(r.ms))+'</text>'+(j%Math.ceil(arr.length/(w<400?5:9))===0?'<text text-anchor="middle" x="'+x(j)+'" y="178">'+r.ts.slice(11,16)+'</text>':'')+'</g>').join('')+'</svg>'
}
function table(rs){
 if(!rs.length)return empty('当前条件下没有记录')
 return '<div class="table"><table><thead><tr>'+['检测时间','群聊','来源','金额','处理耗时','重试','状态',''].map((h,j)=>'<th class="'+([1,2,5,7].includes(j)?'hidephone':'')+'">'+h+'</th>').join('')+'</tr></thead><tbody>'+rs.map(r=>'<tr data-id="'+r.tag+'"><td><span class="desk">'+r.ts.slice(5,10)+'　</span>'+r.ts.slice(11,19)+'<small class="mob">'+room(r)+'</small></td><td class="hidephone">'+room(r)+'</td><td class="hidephone">'+(r.own==null?'—':r.own?'自己发送':'他人发送')+'</td><td class="amt">'+(r.cents?money(r.cents):ok(r)?'待核实':'—')+'</td><td>'+sec(r.ms)+'</td><td class="hidephone">'+r.retry+'</td><td>'+pill(r.state,ok(r)?'ok':r.state==='异常'?'bad':r.state==='跳过'?'grey':'')+'</td><td class="hidephone">'+i('chevron-right')+'</td></tr>').join('')+'</tbody></table></div>'
}
function render(){
 if(d.centerOnly&&selected==='local')page=6
 nav()
 let h=d.health,on=h.pid,auto=d.config.mode==='auto',blocked=d.config.blocked,rs=d.items.filter(r=>!range||Date.parse(r.ts.slice(0,10))>=Date.parse(d.time.slice(0,10))-(range-1)*86400000)
 let tabs='<div class="tabs">'+[[1,'今日'],[7,'近 7 天'],[30,'近 30 天'],[0,'全部']].map(([v,l])=>btn('r'+v,l,'',range===v?'active':'')).join('')+'</div>'
 let body='<div class="row"><div><h1>'+views[page]+'</h1><small>'+d.time.replace('T',' ')+' 更新 · 每 5 秒刷新</small></div>'+([0,2,3].includes(page)?tabs:'')+'</div>'
 let status=!on?'已停止':!h.connected?'连接中断':!d.online?'微信离线':auto?'自动领取中':'仅监听'
 let control='<section>'+head('监听服务',pill(status,!on?'grey':h.connected&&d.online?'ok':'bad'))+line('监听范围',blocked.length?'已排除 '+blocked.length+' 个群':'全部微信群')+line('红包类型','拼手气红包')+line('实时连接',h.connected?'已连接':'未连接')+'<div class="actions" style="margin-top:12px">'+(on?btn(auto?'listen':'auto',auto?'切换仅监听':'恢复自动领取',auto?'pause':'play','primary')+btn('stop','停止','square','danger'):btn('start','启动'+(auto?'自动领取':'监听'),'play','primary'))+btn('restart','重启','rotate-cw')+'</div></section>'
 if(!h.updated)body+='<div class="note">监听程序有更新，重启监听后即可使用群聊排除和仅监听模式。 '+btn('restart','重启监听')+'</div>'
 if(page===0)body+=metrics(rs)+'<div class="split"><section>'+head('领取耗时','<small>近期尝试 · 点击查看明细</small>')+chart(rs)+'</section>'+control+'</div><section>'+head('最近领取记录',btn('p2','全部记录 →','','link'))+table(rs.slice(0,6))+'</section>'
 if(page===1)body+=control+'<section>'+head('运行设置')+line('运行模式',btn(auto?'listen':'auto',auto?'自动领取 · 切换仅监听':'仅监听 · 切换自动领取'))+line('群聊范围',btn('p4','管理排除群聊','users'))+line('断线重连','开启')+line('状态复查','开启 · 最多 3 次尝试')+line('监听进程',on?'PID '+on:'未运行')+line('启动时间',on?new Date(h.since*1000).toLocaleString():'—')+'<p class="note">仅监听模式会记录新红包，不发起领取。停止监听不会退出微信或关闭管理后台。</p></section>'
 if(page===2)body+='<section>'+head('红包明细','<div class="actions">'+['全部','成功','异常','跳过'].map(t=>btn('f'+t,t,'',filter===t?'active':'')).join('')+'</div>')+table(rs.filter(r=>filter==='全部'||r.state===filter||filter==='异常'&&['待核实','后续已领'].includes(r.state)))+'</section>'
 if(page===3)body+=metrics(rs)+'<section>'+head('领取金额构成')+line('本人发送 · 自动领取',money(sum(rs.filter(r=>ok(r)&&r.own))))+line('他人发送 · 自动领取',money(sum(rs.filter(r=>ok(r)&&r.own===0))))+line('后续已领 · 不计入自动领取',money(sum(rs.filter(r=>r.state==='后续已领'))))+'<small>仅汇总已核实的记录，自己发出的红包计入领取金额，不代表净收入。成功率按实际尝试笔数计算。</small></section><section>'+head('每日汇总')+[...new Set(rs.map(r=>r.ts.slice(0,10)))].map(day=>{let a=rs.filter(r=>r.ts.startsWith(day)&&ok(r));return line(day,a.length+' 笔　'+money(sum(a)))}).join('')+'</section>'
 if(page===4)body+='<section>'+head('群聊范围','<small>新群默认纳入</small>')+'<p class="muted">按红包记录自动收录，以匿名编号展示群聊。排除后仅记录事件，不发起领取。</p>'+([...new Set([...d.items.map(r=>r.room).filter(Boolean),...blocked])].map(k=>{let b=blocked.includes(k),a=d.items.filter(r=>r.room===k&&ok(r));return line('群 '+k+'　'+a.length+' 笔 · '+money(sum(a)),btn((b?'allow:':'block:')+k,b?'已排除 · 恢复':'参与领取 · 排除','',b?'':'active'))}).join('')||empty('暂无已关联群聊'))+'</section>'
 if(page===5)body+='<section>'+head('服务状态')+line('微信账号',d.online?'在线':'离线')+line('事件订阅',status)+line('手机管理',btn(d.local?'logout':'logout',d.local?'注销全部手机':'退出登录'))+'</section><section>'+head('运行日志','<small>最近 120 条 · 新到旧</small>')+'<div class="log">'+esc(d.logs.join('\n'))+'</div></section>'
 const cur=d.nodes.find(v=>v.id===selected)
 if(page===6||page===7)body+=systemPages()
 if(!(d.centerOnly&&selected==='local')){
 let top='<div class="fleetbar">'+btn('p6',esc(cur?.name||'本机微信')+'　⌄','server','plain')+'<div class="actions">'+(cur?pill(cur.pending?'指令执行中':cur.ack||'已连接',cur.pending?'grey':cur.ack==='执行失败'?'bad':'ok'):'')+btn('p7',d.notify.instant?'领取通知已开':'通知设置','bell','plain')+'</div></div>'
 if(d.stale)top+='<div class="note">节点离线，当前显示上次同步的数据。</div>'
 if(cur&&!d.online&&!d.stale&&page!==6)top+='<section class="loginqr">'+head('节点等待微信登录',btn('qrlogin','获取登录二维码','qr-code','primary'))+(d.qr?'<img class="qr" src="data:image/png;base64,'+d.qr+'"><center>请用独立账号扫码确认登录</center>':'')+'</section>'
 body=top+body
 }
 $('#view').innerHTML=body;lucide.createIcons()
}
function auth(){if(document.body.classList.contains('login'))return;dlg.close();document.body.className='login';$('#view').innerHTML='<section class="auth"><h1>微信控制中心</h1><p>在电脑端打开「手机访问」，输入临时配对码。</p><input id="pin" type="password" maxlength="96" placeholder="配对码或中心管理码">'+btn('login','连接管理后台','','primary wide')+'</section>'}
async function refresh(){if(loading)return;loading=true;try{d=await api('state');document.body.className='';render()}catch(e){if(e.message==='请配对')auth();else if(selected!='local'&&e.message==='节点尚未连接'){selected='local';sessionStorage.removeItem('selected');page=6;setTimeout(refresh,50)}else{$('#toolbar').innerHTML=pill('连接中断','bad');$('#view').innerHTML=empty('管理服务连接中断，正在重连…');console.error(e)}}finally{loading=false}}
document.addEventListener('click',async e=>{
 let id=e.target.closest('[data-id]')?.dataset.id,x=e.target.closest('[data-act]')?.dataset.act
 if(busy||loading)return
 if(id){let r=d.items.find(v=>v.tag===id);modal('红包详情',line('群聊',room(r))+line('状态',r.state)+line('本人领取金额',r.cents?money(r.cents):'待核实')+line('程序处理耗时',sec(r.ms))+line('事件传递',r.lag+' ms')+line('重试次数',r.retry)+(r.sent?line('微信发送时间',new Date(r.sent).toLocaleString()):'')+(r.claimed?line('本人领取时间',new Date(Number(r.claimed)*1000).toLocaleString()):'')+'<div class="log">'+esc(r.events.join('\n'))+'</div>');return}
 if(!x)return
 if(x==='close'){dlg.close();return}
 if(/^p\d/.test(x)){page=+x[1];window.scrollTo(0,0);filter='全部';render();return}
 if(/^r\d/.test(x)){range=+x.slice(1);render();return}
 if(x.startsWith('f')){filter=x.slice(1);render();return}
 if(x==='theme'){localStorage.dark=document.documentElement.classList.toggle('dark')?'1':'0';render();return}
 busy=true
 try{
 if(await fleetAction(x))return
 if(x==='login')await api('login',{code:$('#pin').value})
 else if(x==='pair'){let p=await api('pair',{});modal('手机访问','<p>手机连接同一局域网后扫码，输入下方一次性配对码。</p><img class="qr" src="'+p.qr+'"><center>'+p.url+'</center><div class="code">'+p.code+'</div><center>3 分钟内有效 · 登录持续 12 小时</center><p class="note">使用本机自签名证书，请核对 SHA-256 指纹。<br>'+p.fp+'</p>');return}
 else if(x==='logout'){if(confirm(d.local?'注销全部已配对手机？':'退出当前设备？'))await api('logout',{})}
 else if(x!=='refresh'){
 let [act,k]=x.split(':'),labels={start:'启动监听',stop:'停止监听',restart:'重启监听',listen:'切换为仅监听',auto:'开启持续自动领取',allow:'恢复该群领取',block:'排除该群'}
 if(!confirm('确认'+labels[act]+'？'+(['start','restart','auto'].includes(act)&& (act==='auto'||d.config.mode==='auto')?'将自动领取未排除群聊的拼手气红包。':'')))return
 toast('正在执行…');const res=await api('control',{act,room:k||''});toast(res.pending?'指令已排队，请等待节点回执':'设置已生效')}
 await refresh()
 }catch(e){toast(e.message==='请配对'?'配对码无效或已过期':e.message)}finally{busy=false}
})
refresh();setInterval(()=>{if(!busy&&!dlg.open&&!document.hidden&&!document.body.classList.contains('login'))refresh()},5000)

function systemPages(){
 const n=d.notify,cur=d.nodes.find(r=>r.id===selected)
 let status={pending:'等待发送',queued:'已排队',submitting:'提交中',needs_review:'待核实',accepted:'微信已接收',failed:'发送失败',cancelled:'已取消'}
 let names={test:'测试消息',receipt:'领取成功',daily:'每日汇总'}
 let note='<section>'+head('文件传输助手',pill(n.alive&&!d.stale?'通知服务在线':'服务未连接',n.alive&&!d.stale?'ok':'bad'))+line('领取成功后通知',btn(n.instant?'instant_off':'instant_on',n.instant?'已开启 · 关闭':'开启','bell',n.instant?'active':''))+line('每日 22:00 汇总',btn(n.daily?'daily_off':'daily_on',n.daily?'已开启 · 关闭':'开启','calendar-days',n.daily?'active':''))+'<div class="note">仅发送到当前账号自己的文件传输助手。实时消息包含金额、时间、群编号及处理耗时。微信接收后，手机是否弹出提醒取决于微信设置。</div>'+btn('test','发送测试消息','send','primary')+'</section>'
 if(page===7)return note+'<section>'+head('通知记录','<small>最近 12 条</small>')+(n.rows.map(r=>line((names[r.kind]||'通知')+'　'+new Date(r.ts*1000).toLocaleString(),pill((status[r.status]||'未知')+' '+esc(r.error),r.status==='accepted'?'ok':'grey'))).join('')||empty('尚未发送通知'))+'</section>'
 const card=(id,name,active,online,sub)=>'<section class="nodecard '+(id===selected?'selected':'')+'">'+head(esc(name),pill(active?'节点在线':'未连接',active?'ok':'grey'))+line('微信账号',online&&active?'已登录':'未在线')+line(id==='local'?'运行环境':'指令 / 心跳',sub)+'<div class="actions">'+(active?btn('choose:'+id,id===selected?'当前账号 · 查看':'切换管理','monitor',id===selected?'primary':''):'')+(id!=='local'&&d.local?btn('unbind:'+id,'解除绑定','','danger'):'')+'</div></section>'
 if(page===6)return '<section class="batch">'+head('统一控制','<div class="actions">'+btn('batchStart','全部启动','play','primary')+btn('batchStop','全部停止','square','danger')+'</div>')+'<small>只操作在线节点。启动时保留各自的领取模式，未登录账号自动跳过。</small></section><div class="nodegrid">'+(!d.centerOnly?card('local','本机微信',true,d.localOnline,'Windows'):'')+d.nodes.map(r=>card(r.id,r.name,r.active,r.online,(r.pending?'执行中':r.ack||'无指令')+' · '+(r.last?new Date(r.last*1000).toLocaleTimeString():'等待绑定'))).join('')+'</div><section>'+head('接入独立节点',d.local?btn('register','添加节点','plus','primary'):'')+'<p class="muted">每个节点独立保存微信登录状态、群聊设置、领取记录及通知队列。切换账号不会停止其他节点。解除绑定仅移除管理连接。如需停用，请先停止该节点的监听。</p></section>'
 return ''
}
async function fleetAction(x){
 if(x==='batchStart'||x==='batchStop'){
  let start=x==='batchStart',ids=d.nodes.filter(r=>r.active&&(!start||r.online)).map(r=>r.id)
  if(!d.centerOnly&&(!start||d.localOnline))ids.unshift('local')
  if(!ids.length){toast('没有可操作的节点');return true}
  if(!confirm('即将'+(start?'启动监听，自动模式会执行领取':'停止监听')+'，共 '+ids.length+' 个节点。确认继续？'))return true
  let results=await Promise.allSettled(ids.map(id=>api('control?node='+encodeURIComponent(id),{act:start?'start':'stop'})))
  let sent=results.filter(r=>r.status==='fulfilled').length
  toast('指令受理 '+sent+' / '+ids.length+'，请查看各节点回执');await refresh();return true
 }
 if(x.startsWith('choose:')){
  selected=x.slice(7);page=0;filter='全部';sessionStorage.selected=selected;await refresh();return true
 }
 if(x==='register'){
  modal('添加运行节点','<p>为独立的微信账号设置名称。</p><input class="wide" id="nn" placeholder="例如：家庭主机" maxlength="24">'+btn('newnode','生成接入密钥','','primary wide'));return true
 }
 if(x==='newnode'){
  let r=await api('nodes',{name:$('#nn').value})
  modal('节点接入凭据','<p>将两个文件保存到该节点的独立配置目录。接入密钥只提供一次，请勿分享。</p>'+line('管理中心',esc(r.url))+'<div class="actions"><a class="pill" download="node.key" href="data:text/plain,'+r.key+'">下载 node.key</a>'+btn('cert','下载 center.pem')+'</div><p class="note">部署节点后自动上线。请勿在不同节点共用密钥。</p>');await refresh();return true
 }
 if(x==='cert'){
  const res=await fetch('/api/ca',{headers:{'X-Center':'1'}});if(!res.ok)throw Error('请重新登录')
  const a=document.createElement('a');a.href=URL.createObjectURL(await res.blob());a.download='center.pem';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);return true
 }
 if(x.startsWith('unbind:')){
  if(confirm('解除管理连接？此操作不会停止远端服务。')){
   await api('nodes',{remove:x.slice(7)});selected='local';sessionStorage.removeItem('selected');await refresh()
  }return true
 }
 if(['test','instant_on','instant_off','daily_on','daily_off','qrlogin'].includes(x)){
  if(x==='test'&&!confirm('发送一条测试消息到当前账号的文件传输助手？'))return true
  if(x==='qrlogin'&&!confirm('为此节点申请微信登录二维码？请使用独立测试账号。'))return true
  const r=await api('control',{act:x==='qrlogin'?'login':x})
  toast(r.pending?'指令已排队，请等待节点回执':x==='test'?'已加入通知队列':'设置已更新');await refresh();return true
 }
 return false
}
