/* ===== Comparar carteiras, completo: rentabilidade por janela, indicadores de risco, risco × retorno, consistência
   (janelas móveis de 12 meses, confronto entre as carteiras), correlação e tabela de rentabilidade mês a mês.
   Recebe as simulações já feitas por spCmpCarts (base mensal, sem aportes e sem IR, no período em comum). ===== */
const SPC={d:null,j:"tudo",sel:0};
const SPC_J=[["12","12 meses"],["24","24 meses"],["36","36 meses"],["60","60 meses"],["tudo","Tudo"]];
/* séries mensais alinhadas: meses k, retorno de cada carteira e do CDI */
function spcSeries(ok,last){
  const K=ok[0].R.rets.filter(q=>q.k<=last).map(q=>q.k),cl=spCdiLv(ok[0].R);
  const car=ok.map(r=>{const m=new Map(r.R.rets.map(q=>[q.k,q.r]));return K.map(k=>m.has(k)?m.get(k):null)});
  const cdi=K.map((k,i)=>{const a=cl(i?K[i-1]:ok[0].R.k0),b=cl(k);return a&&b?b/a-1:null});
  return {K,car,cdi}}
const spcAcum=a=>a.reduce((v,r)=>r==null?v:v*(1+r),1)-1;
function spcStats(rs,cs){const v=rs.filter(r=>r!=null),n=v.length;if(!n)return null;const tot=spcAcum(v),anos=n/12,ann=Math.pow(1+tot,1/anos)-1;
  const mu=v.reduce((a,x)=>a+x,0)/n,sd=Math.sqrt(v.reduce((a,x)=>a+(x-mu)**2,0)/Math.max(1,n-1)),cTot=spcAcum(cs.filter(x=>x!=null)),cAnn=Math.pow(1+cTot,1/anos)-1;
  const neg=v.filter(x=>x<0),dsd=Math.sqrt(v.reduce((a,x)=>a+Math.min(0,x)**2,0)/Math.max(1,n-1));
  let pk=1,lv=1,dd=0,ddI=0,rec=null,pkI=0,emDd=false,maxRec=0;v.forEach((x,i)=>{lv*=1+x;if(lv>=pk){if(emDd){maxRec=Math.max(maxRec,i-pkI);emDd=false}pk=lv;pkI=i}else{emDd=true;if(lv/pk-1<dd){dd=lv/pk-1;ddI=i}}});
  let acima=0,nc=0;rs.forEach((r,i)=>{if(r!=null&&cs[i]!=null){nc++;if(r>cs[i])acima++}});
  return {n,tot,ann,vol:sd*Math.sqrt(12),sharpe:sd>0?(ann-cAnn)/(sd*Math.sqrt(12)):null,sortino:dsd>0?(ann-cAnn)/(dsd*Math.sqrt(12)):null,dd,cTot,pcdi:cTot>0?tot/cTot*100:null,
    pos:v.filter(x=>x>0).length/n*100,acima:nc?acima/nc*100:null,best:Math.max(...v),worst:Math.min(...v),neg:neg.length,emDd,maxRec}}
function spcCor(a,b){const xs=[],ys=[];a.forEach((v,j)=>{if(v!=null&&b[j]!=null){xs.push(v);ys.push(b[j])}});if(xs.length<12)return null;const mx=xs.reduce((s,x)=>s+x,0)/xs.length,my=ys.reduce((s,x)=>s+x,0)/ys.length;let sxy=0,sxx=0,syy=0;for(let j=0;j<xs.length;j++){sxy+=(xs[j]-mx)*(ys[j]-my);sxx+=(xs[j]-mx)**2;syy+=(ys[j]-my)**2}return sxx&&syy?sxy/Math.sqrt(sxx*syy):null}
/* janelas móveis de n meses: retorno de cada janela */
function spcJan(rs,n){const o=[];for(let i=n;i<=rs.length;i++){const s=rs.slice(i-n,i);if(s.every(x=>x!=null))o.push(spcAcum(s))}return o}
/* gráfico de dispersão risco (volatilidade) × retorno ao ano */
function spcDisp(P){const W=560,H=300,m={l:66,r:16,t:14,b:40},xs=P.map(p=>p.x),ys=P.map(p=>p.y);
  let x0=0,x1=Math.max(...xs)*1.15||1,y0=Math.min(0,...ys),y1=Math.max(...ys);const py=(y1-y0)*0.15||1;y0-=py;y1+=py;
  const X=v=>m.l+(v-x0)/(x1-x0)*(W-m.l-m.r),Y=v=>H-m.b-(v-y0)/(y1-y0)*(H-m.t-m.b),tk=(a,b,n)=>{const st=(b-a)/n;return Array.from({length:n+1},(_,i)=>a+st*i)};
  let s='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="Risco versus retorno" style="width:100%;max-width:640px;height:auto;display:block">';
  tk(y0,y1,5).forEach(v=>{s+='<line x1="'+m.l+'" x2="'+(W-m.r)+'" y1="'+Y(v)+'" y2="'+Y(v)+'" stroke="var(--line)" stroke-width="1"/><text x="'+(m.l-6)+'" y="'+(Y(v)+4)+'" text-anchor="end" font-size="11" fill="var(--muted)">'+fx(v,1)+'%</text>'});
  tk(x0,x1,5).forEach(v=>{s+='<text x="'+X(v)+'" y="'+(H-m.b+16)+'" text-anchor="middle" font-size="11" fill="var(--muted)">'+fx(v,1)+'%</text>'});
  s+='<text x="'+((m.l+W-m.r)/2)+'" y="'+(H-6)+'" text-anchor="middle" font-size="11" fill="var(--muted)">Volatilidade ao ano (risco)</text><text transform="translate(12,'+((m.t+H-m.b)/2)+') rotate(-90)" text-anchor="middle" font-size="11" fill="var(--muted)">Retorno ao ano</text>';
  P.forEach(p=>{s+='<circle cx="'+X(p.x)+'" cy="'+Y(p.y)+'" r="7" fill="'+p.col+'" stroke="var(--bg)" stroke-width="2"><title>'+esc(p.lab)+': '+fx(p.y,2)+'% ao ano, volatilidade '+fx(p.x,2)+'%</title></circle><text x="'+(X(p.x)+10)+'" y="'+(Y(p.y)+4)+'" font-size="11" fill="var(--text)">'+esc(p.lab.slice(0,22))+'</text>'});
  return s+'</svg>'}
function spcHtml(){
  const D=SPC.d;if(!D)return "";const {ok,last}=D,S=spcSeries(ok,last),N=S.K.length,col=j=>CMP_COLS[j%CMP_COLS.length],nm=r=>esc(r.c.nome);
  const jn=SPC.j==="tudo"?N:Math.min(N,+SPC.j),i0=N-jn,win=a=>a.slice(i0);
  const dot=j=>'<i class="fndot" style="background:'+col(j)+'"></i>',cel=(v,cl)=>v==null||!isFinite(v)?'<td>—</td>':'<td'+(cl?' class="'+(v>=0?'pos':'neg')+'"':'')+'>'+fx(v,2)+'%</td>';
  let h='<p class="sub">De '+mname(S.K[0])+' a '+mname(S.K[N-1])+' ('+N+' meses em comum), base mensal, sem aportes e sem IR. As carteiras e os pesos são os de cada simulação salva.</p>';
  // 1) rentabilidade acumulada, com período escolhido
  h+='<div class="label" style="margin-top:10px">Rentabilidade acumulada</div>'+fnSeg("spcj",SPC_J.filter(([v])=>v==="tudo"||+v<=N),SPC.j);
  const T=new Map(ok[0].R.rets.map(q=>[q.k,q.t])),t0=i0>0?T.get(S.K[i0-1]):ok[0].R.pts[0].t;
  h+=fnUse(FN,()=>{const Ks=win(S.K),ser=(rs,lab,c,w)=>{let v=1;const pts=[[t0,0]];win(rs).forEach((r,i)=>{if(r!=null)v*=1+r;pts.push([T.get(Ks[i]),(v-1)*100])});return {lab,col:c,w,pts}};
    return fnChart(ok.map((r,j)=>ser(S.car[j],r.c.nome,col(j),2)).concat([ser(S.cdi,"CDI","var(--muted)",1)]),{fmt:"pct",zero:true,months:true,aria:"Rentabilidade acumulada das carteiras"})});
  // 2) rentabilidade por janela
  const JJ=[["Mês",1],["Ano",null],["12 meses",12],["24 meses",24],["36 meses",36],["60 meses",60],["Total",N]].filter(([,n])=>n==null||n<=N);
  const ytd=S.K.filter(k=>Math.floor(k/12)===Math.floor(S.K[N-1]/12)).length,retJ=(rs,n)=>{const s=rs.slice(N-(n==null?ytd:n));return s.some(x=>x==null)?null:spcAcum(s)*100};
  h+='<div class="label" style="margin-top:14px">Rentabilidade por janela</div><div class="tablewrap" style="max-height:none"><table class="ctab"><thead><tr><th style="text-align:left">Carteira</th>'+JJ.map(([l])=>'<th>'+l+'</th>').join("")+'</tr></thead><tbody>';
  ok.forEach((r,j)=>{h+='<tr><td style="text-align:left">'+dot(j)+nm(r)+'</td>'+JJ.map(([,n])=>{const v=retJ(S.car[j],n),c=retJ(S.cdi,n);return v==null?'<td>—</td>':'<td><b class="'+(v>=0?'pos':'neg')+'">'+fx(v,2)+'%</b>'+(c>0&&v>0?'<small style="display:block;color:var(--muted)">'+fx(v/c*100,0)+'% do CDI</small>':'')+'</td>'}).join("")+'</tr>'});
  h+='<tr class="cmpbm"><td style="text-align:left">CDI</td>'+JJ.map(([,n])=>cel(retJ(S.cdi,n))).join("")+'</tr></tbody></table></div><p class="sub" style="font-size:.8rem">Ano: desde janeiro de '+Math.floor(S.K[N-1]/12)+'. Mês: '+mname(S.K[N-1])+' (até o último dado disponível). O % do CDI só aparece quando o retorno é positivo.</p>';
  // 3) indicadores de risco e retorno no período escolhido
  const st=ok.map((r,j)=>spcStats(win(S.car[j]),win(S.cdi))),pl=SPC_J.find(x=>x[0]===SPC.j)[1].toLowerCase();
  const IND=[["Retorno no período",s=>fnPct(s.tot*100)],["% do CDI",s=>s.pcdi!=null?fx(s.pcdi,0)+'%':'—'],["Retorno ao ano",s=>fnPctT(s.ann*100)],["Volatilidade ao ano",s=>fx(s.vol*100,2)+'%'],["Índice de Sharpe",s=>s.sharpe!=null?fx(s.sharpe,2):'—'],["Índice de Sortino",s=>s.sortino!=null?fx(s.sortino,2):'—'],["Perda máxima",s=>'<span class="neg">'+fx(s.dd*100,2)+'%</span>'],["Maior tempo para recuperar",s=>s.maxRec?s.maxRec+' meses':(s.emDd?'ainda abaixo do pico':'—')],["Melhor mês",s=>fnPct(s.best*100)],["Pior mês",s=>fnPct(s.worst*100)],["Meses positivos",s=>fx(s.pos,0)+'%'],["Meses acima do CDI",s=>s.acima!=null?fx(s.acima,0)+'%':'—']];
  h+='<div class="label" style="margin-top:14px">Indicadores ('+pl+')</div><div class="tablewrap" style="max-height:none"><table class="ctab"><thead><tr><th style="text-align:left">Indicador</th>'+ok.map((r,j)=>'<th>'+dot(j)+nm(r)+'</th>').join("")+'</tr></thead><tbody>'
    +IND.map(([l,f])=>'<tr><td style="text-align:left">'+l+'</td>'+st.map(s=>'<td>'+(s?f(s):'—')+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>'
    +'<p class="sub" style="font-size:.8rem">Sharpe: retorno acima do CDI por unidade de volatilidade. Sortino: o mesmo, contando só a oscilação para baixo. Perda máxima: a maior queda do pico ao fundo. Retorno ao ano e volatilidade anualizados dos meses do período.</p>';
  // 4) risco × retorno
  const P=st.map((s,j)=>s&&{x:s.vol*100,y:s.ann*100,col:col(j),lab:ok[j].c.nome}).filter(Boolean),cs=spcStats(win(S.cdi),win(S.cdi));if(cs)P.push({x:cs.vol*100,y:cs.ann*100,col:"var(--muted)",lab:"CDI"});
  h+='<div class="label" style="margin-top:14px">Risco × retorno ('+pl+')</div>'+spcDisp(P)+'<p class="sub" style="font-size:.8rem">Quanto mais para cima e para a esquerda, mais retorno por unidade de risco.</p>';
  // 5) consistência: janelas móveis de 12 meses
  if(N>=24){const J=S.car.map(rs=>spcJan(rs,12)),Jc=spcJan(S.cdi,12),nj=Jc.length;
    h+='<div class="label" style="margin-top:14px">Consistência: janelas móveis de 12 meses</div><p class="sub" style="margin:2px 0 6px">Todos os '+nj+' períodos de 12 meses seguidos dentro do histórico em comum. Mostra se o resultado se repete ou veio de um ano bom.</p><div class="tablewrap" style="max-height:none"><table class="ctab"><thead><tr><th style="text-align:left">Carteira</th><th>Janelas acima do CDI</th><th>Janelas positivas</th><th>Melhor 12 meses</th><th>Mediana</th><th>Pior 12 meses</th></tr></thead><tbody>';
    ok.forEach((r,j)=>{const a=J[j];if(!a.length){h+='<tr><td style="text-align:left">'+dot(j)+nm(r)+'</td><td colspan="5">—</td></tr>';return}const s=[...a].sort((p,q)=>p-q),ac=a.filter((v,i)=>Jc[i]!=null&&v>Jc[i]).length;
      h+='<tr><td style="text-align:left">'+dot(j)+nm(r)+'</td><td><b>'+fx(ac/a.length*100,0)+'%</b></td><td>'+fx(a.filter(v=>v>0).length/a.length*100,0)+'%</td>'+cel(s[s.length-1]*100,1)+cel(s[s.length>>1]*100,1)+cel(s[0]*100,1)+'</tr>'});
    h+='</tbody></table></div>';
    if(ok.length>=2){h+='<div class="label" style="margin-top:10px">Confronto: em quantas janelas de 12 meses a carteira da linha ganhou da coluna</div><div class="tablewrap" style="max-height:none"><table class="ctab cmpcor"><thead><tr><th></th>'+ok.map((r,j)=>'<th>'+dot(j)+(j+1)+'</th>').join("")+'</tr></thead><tbody>';
      ok.forEach((r,i)=>{h+='<tr><td class="cmpn" style="text-align:left">'+dot(i)+(i+1)+'. '+nm(r)+'</td>'+ok.map((q,j)=>{if(i===j)return '<td>—</td>';const a=J[i],b=J[j],n=Math.min(a.length,b.length);if(!n)return '<td>—</td>';const w=a.slice(-n).filter((v,k)=>v>b.slice(-n)[k]).length/n*100;return '<td class="'+(w>=60?'pos':w<=40?'neg':'')+'"><b>'+fx(w,0)+'%</b></td>'}).join("")+'</tr>'});
      h+='</tbody></table></div>'}}
  // 6) correlação
  if(ok.length>=2){h+='<div class="label" style="margin-top:14px">Correlação dos retornos mensais ('+pl+')</div><div class="tablewrap" style="max-height:none"><table class="ctab cmpcor"><thead><tr><th></th>'+ok.map((r,j)=>'<th>'+dot(j)+(j+1)+'</th>').join("")+'</tr></thead><tbody>';
    ok.forEach((r,i)=>{h+='<tr><td class="cmpn" style="text-align:left">'+dot(i)+(i+1)+'. '+nm(r)+'</td>'+ok.map((q,j)=>{const c=i===j?1:spcCor(win(S.car[i]),win(S.car[j]));return '<td>'+(c==null?'—':'<span class="fncor" style="--a:'+Math.abs(c).toFixed(2)+'">'+fx(c,2)+'</span>')+'</td>'}).join("")+'</tr>'});
    h+='</tbody></table></div><p class="sub" style="font-size:.8rem">Perto de 1: as carteiras sobem e caem juntas (pouca diversificação entre elas). Perto de 0 ou negativa: se compensam.</p>'}
  // 7) tabela de rentabilidade mês a mês
  const sel=Math.min(SPC.sel,ok.length-1),rs=S.car[sel],anos=[...new Set(S.K.map(k=>Math.floor(k/12)))].sort((a,b)=>b-a),MES=["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"];
  h+='<div class="label" style="margin-top:14px">Tabela de rentabilidade</div>'+fnSeg("spcsel",ok.map((r,j)=>[String(j),r.c.nome.slice(0,24)]),String(sel));
  let acum=1;const acA=new Map();[...anos].reverse().forEach(y=>{const v=S.K.map((k,i)=>Math.floor(k/12)===y?rs[i]:null).filter(x=>x!=null);acum*=1+spcAcum(v);acA.set(y,acum-1)});
  h+='<div class="tablewrap" style="max-height:none"><table class="ctab"><thead><tr><th style="text-align:left">Ano</th>'+MES.map(m=>'<th class="c-ph">'+m+'</th>').join("")+'<th>No ano</th><th>% do CDI</th><th>Acumulado</th></tr></thead><tbody>';
  anos.forEach(y=>{const mes=MES.map((_,m)=>{const i=S.K.indexOf(y*12+m);return i<0?null:rs[i]}),ci=S.K.map((k,i)=>Math.floor(k/12)===y?S.cdi[i]:null).filter(x=>x!=null),va=spcAcum(mes.filter(x=>x!=null)),ca=spcAcum(ci);
    h+='<tr><td style="text-align:left"><b>'+y+'</b></td>'+mes.map(v=>v==null?'<td class="c-ph"></td>':'<td class="c-ph '+(v>=0?'pos':'neg')+'">'+fx(v*100,2)+'</td>').join("")+'<td><b class="'+(va>=0?'pos':'neg')+'">'+fx(va*100,2)+'%</b></td><td>'+(ca>0&&va>0?fx(va/ca*100,0)+'%':'—')+'</td><td>'+fx(acA.get(y)*100,2)+'%</td></tr>'});
  h+='</tbody></table></div><p class="sub" style="font-size:.8rem">Valores mensais em %. No tablet de pé, os meses ficam ocultos: gire a tela para ver todos.</p>';
  return h}
document.addEventListener("click",e=>{const x=e.target.closest&&e.target.closest("[data-spcj],[data-spcsel]");if(!x||!SPC.d)return;if(x.dataset.spcj)SPC.j=x.dataset.spcj;if(x.dataset.spcsel!=null)SPC.sel=+x.dataset.spcsel;const b=$("spCmpBox");if(b){SP_CMP=spcHtml();b.innerHTML=SP_CMP}});
