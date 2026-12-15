/* ---------- Ficha do emissor: dossiê em sobreposição de uma EMPRESA (emissora de debênture, por CNPJ) ou de um
   BANCO (IF.data do Banco Central, por código). Abre da Saúde dos emissores (data-emficha), da Saúde dos bancos
   (data-bkficha) e tem busca própria. Reaproveita emCalc/emPares/empBlocos (empresa) e bkSaudeCalc (banco), mais
   as debêntures (CRB) e as ofertas públicas (OF). Chaveada por CNPJ: devedor-ready para CRI/CRA no futuro. */
const EMF={kind:null,id:null,q:""};  // kind: "emp" (CNPJ) | "banco" (código IF.data)
let EMF_T=null;
function emfBoot(){ // mantém as fontes assíncronas carregando
  try{if(typeof emBoot==="function")emBoot()}catch(e){}
  try{if(typeof bkBoot==="function")bkBoot()}catch(e){}
  try{if(typeof empBoot==="function")empBoot()}catch(e){}
  try{if(typeof crbCarrega==="function")crbCarrega()}catch(e){}
  try{if(typeof ofCarrega==="function")ofCarrega()}catch(e){}
}
function emfAbreEmp(cnpj){EMF.kind="emp";EMF.id=String(cnpj);EMF.q="";emfBoot();emfRender();emfWait()}
function emfAbreBanco(cod){EMF.kind="banco";EMF.id=String(cod);EMF.q="";emfBoot();emfRender();emfWait()}
function emfFecha(){clearTimeout(EMF_T);const el=$("emfPop");if(el)el.remove();EMF.kind=null;EMF.id=null}
function emfWait(){clearTimeout(EMF_T);let n=0;const tick=()=>{if(!EMF.id)return;emfRender();if(++n<6)EMF_T=setTimeout(tick,650)};EMF_T=setTimeout(tick,500)}
function emfFmt(v,d,s){return v==null||!isFinite(v)?'—':fx(v,d)+(s||'')}
function emfMoney(v){return typeof fnMoney==="function"?fnMoney(v):(v==null?'—':String(v))}
function emfCnpj(c){c=String(c||"").replace(/\D/g,"");if(c.length&&c.length<14)c=c.padStart(14,"0");return c.length===14?c.replace(/(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})/,"$1.$2.$3/$4-$5"):String(c||"—")}
function emfPdt(d){d=String(d||"");if(/^\d{4}-\d{2}-\d{2}/.test(d))return Date.parse(d.slice(0,10)+"T00:00:00Z");const m=d.match(/(\d{2})\/(\d{2})\/(\d{4})/);return m?Date.parse(m[3]+"-"+m[2]+"-"+m[1]+"T00:00:00Z"):NaN}
function emfBusca(q){q=fnNorm(q);if(q.length<2)return [];const out=[];
  if(typeof EM!=="undefined"&&EM.d)Object.entries(EM.d.e).forEach(([cnpj,e])=>{if(fnNorm(e.n).includes(q))out.push({kind:"emp",id:cnpj,n:e.n})});
  if(typeof BK!=="undefined"&&BK.d)Object.entries(BK.d.b).forEach(([cod,b])=>{if((b.n||[]).some(n=>fnNorm(n).includes(q)))out.push({kind:"banco",id:cod,n:(b.n||[])[0]||cod})});
  out.sort((a,b)=>a.n.length-b.n.length);return out.slice(0,12)}
function emfDebs(codes){ // debêntures do emissor com taxa ANBIMA, ágio/deságio e vencimento
  if(!codes||!codes.length)return '';
  if(typeof CRB==="undefined"||!CRB.L)return '<section class="panel"><div class="label">Debêntures do emissor</div><p class="sub">Carregando as taxas da ANBIMA…</p></section>';
  const m={};CRB.L.forEach(x=>{m[x.cod]=x});
  const rows=codes.map(c=>m[String(c).toUpperCase()]).filter(Boolean);
  const txT=x=>x.rf==="cdi"?fx(x.tx,2)+'% do CDI':x.rf==="cdimais"?'CDI + '+fx(x.tx,2)+'%':x.rf==="ipca"?'IPCA + '+fx(x.tx,2)+'%':fx(x.tx,2)+'% a.a.';
  const agT=x=>x.agio==null?'—':'<span class="'+(x.agio<0?'pos':'neg')+'">'+(x.agio>=0?'+':'−')+fx(Math.abs(x.agio),2)+'%</span>';
  let h='<section class="panel"><div class="label">Debêntures do emissor</div>';
  if(!rows.length)h+='<p class="sub">'+codes.map(esc).join(", ")+' — sem taxa indicativa da ANBIMA no dia.</p>';
  else h+='<div class="tablewrap" style="max-height:none"><table class="ctab"><thead><tr><th style="text-align:left">Debênture</th><th>Taxa ANBIMA</th><th>Preço vs par</th><th>Vencimento</th><th class="c-ph">Duration</th></tr></thead><tbody>'
    +rows.map(x=>'<tr><td style="text-align:left"><b>'+esc(x.cod)+'</b></td><td>'+txT(x)+'</td><td>'+agT(x)+'</td><td>'+(x.venc?fdate(Date.parse(x.venc+"T00:00:00Z")):'—')+'</td><td class="c-ph">'+(x.dur!=null?fx(x.dur,1)+' anos':'—')+'</td></tr>').join("")
    +'</tbody></table></div><p class="sub" style="font-size:.8rem;margin:6px 0 0">Preço vs par: PU indicativo da ANBIMA sobre o PU par — deságio é preço abaixo do par, ágio acima.</p>';
  return h+'</section>'}
function emfOfertas(nome){if(typeof OF==="undefined"||!OF.d)return '';const q=fnNorm(nome);if(q.length<4)return '';
  const L=OF.d.ofertas.filter(o=>{const e=fnNorm(o.emissor||"");return e&&(e.includes(q)||q.includes(e))});
  if(!L.length)return '';
  let h='<section class="panel"><div class="label">Ofertas públicas recentes (CVM)</div><div class="tablewrap" style="max-height:none"><table class="ctab"><thead><tr><th style="text-align:left">Data</th><th style="text-align:left">Tipo</th><th>Valor</th><th style="text-align:left">Situação</th></tr></thead><tbody>';
  h+=L.slice(0,10).map(o=>{const t=emfPdt(o.dreg||o.dreq||o.data||'');return '<tr><td style="text-align:left">'+(isFinite(t)?fdate(t):'—')+'</td><td style="text-align:left">'+esc(o.tipo||'—')+(/^s/i.test(o.incent||'')?' <span class="pos" style="font-size:.78rem">incentivada</span>':'')+'</td><td>'+(o.valor?emfMoney(o.valor):'—')+'</td><td style="text-align:left"><small>'+esc([o.status,o.rito].filter(Boolean).join(" · ")||'—')+'</small></td></tr>'}).join("");
  return h+'</tbody></table></div></section>'}
function emfEmpHtml(cnpj){
  if(typeof EM==="undefined"||!EM.d)return '<p class="sub">Carregando os balanços dos emissores…</p>';
  const e=EM.d.e[cnpj];if(!e)return '<p class="sub">Emissor não encontrado na base da CVM (empresas sem registro de companhia aberta ficam de fora).</p>';
  const c=typeof emCalc==="function"?emCalc(e):null,sel=c?'<b style="color:'+EM_COR[c.nivel]+'">'+EM_NV[c.nivel]+'</b>':'—';
  let h='<h3 style="margin:2px 0">'+esc(nomeCx(e.n))+'</h3><p class="sub" style="margin:0 0 8px">Empresa · emissora de debênture · CNPJ '+emfCnpj(cnpj)+(e.s?' · '+esc(nomeCx(e.s)):'')+' · Situação: '+sel+'</p>';
  if(c){
    const P=typeof emPares==="function"?emPares(cnpj):null,LE=P&&typeof emParesLeitura==="function"?emParesLeitura(P):null;
    h+='<section class="panel"><div class="label">Saúde financeira (balanços na CVM)</div>'
      +'<div class="fnkpis">'+tecKp("Dívida líq./EBITDA",c.ebitda!=null&&c.ebitda<=0?"EBITDA neg.":emfFmt(c.lev,1,'x'),'anos de caixa que pagam a dívida')+tecKp("Cobertura de juros",emfFmt(c.cob,1,'x'),'EBITDA sobre a despesa financeira')+tecKp("Liquidez corrente",emfFmt(c.liq,2),'ativo sobre passivo de curto prazo')+tecKp("Dívida em 12 meses",emfFmt(c.cp,0,'%'),'da dívida total')+'</div>';
    if(c.alerta&&c.alerta.length)h+='<p style="margin:6px 0"><b class="neg">Alertas:</b> '+esc(c.alerta.join(", "))+'.</p>';
    if(LE&&LE.txt)h+='<p class="sub" style="margin:6px 0">'+LE.txt+'.</p>';
    if(P)h+='<div class="tablewrap" style="max-height:none"><table class="ctab"><thead><tr><th style="text-align:left">Indicador</th><th>Emissor</th><th>Mediana do setor ('+esc(nomeCx(P.s))+')</th></tr></thead><tbody>'
      +[["Dívida líquida / EBITDA","lev",1,"x",-1],["Cobertura de juros","cob",1,"x",1],["Liquidez corrente","liq",2,"",1],["Dívida em 12 meses","cp",0,"%",-1]].map(function(a){const n=a[0],k=a[1],d=a[2],u=a[3],bom=a[4],va=P.c[k],vb=P.p[k],cl=va==null||vb==null?'':(va-vb)*bom>0?'pos':(va-vb)*bom<0?'neg':'';return '<tr><td style="text-align:left">'+n+'</td><td class="'+cl+'"><b>'+emfFmt(va,d,u)+'</b></td><td>'+emfFmt(vb,d,u)+'</td></tr>'}).join("")+'</tbody></table></div>';
    h+='</section>';
    if(c.hist&&c.hist.length)h+='<section class="panel"><div class="label">Histórico anual</div><div class="tablewrap" style="max-height:none"><table class="ctab"><thead><tr><th style="text-align:left">Ano</th><th>Receita</th><th>EBITDA</th><th>Lucro</th><th>Dívida líq.</th><th>Dív./EBITDA</th></tr></thead><tbody>'
      +c.hist.map(r=>'<tr><td style="text-align:left">'+r.y+'</td><td>'+emfMoney(r.rec)+'</td><td>'+emfMoney(r.ebitda)+'</td><td>'+emfMoney(r.ll)+'</td><td>'+emfMoney(r.dl)+'</td><td>'+emfFmt(r.lev,1,'x')+'</td></tr>').join("")+'</tbody></table></div></section>';
  } else h+='<p class="sub">Sem balanço suficiente na CVM para a análise de indicadores.</p>';
  h+=emfDebs(e.deb);
  if(typeof empBlocos==="function"){try{const eb=empBlocos(cnpj);if(eb)h+=eb}catch(x){}}
  h+=emfOfertas(e.n);
  try{if(EM.d.geradoEm)h+='<p class="sub" style="font-size:.78rem;margin-top:8px">Fonte: CVM (cadastro de companhias abertas, DFP e ITR), coletado em '+fdate(Date.parse(EM.d.geradoEm))+'. Balanços trimestrais saem com semanas de atraso; use a data de cada período na tabela.</p>'}catch(x){}
  return h}
function emfGauge(v,vmax,zones){ // velocímetro semicircular; zones=[[limite,cor],...] crescentes; agulha em v
  const cx=90,cy=92,r=72,ang=p=>Math.PI*(1-Math.max(0,Math.min(1,p))),pt=p=>{const a=ang(p);return [cx+r*Math.cos(a),cy-r*Math.sin(a)]};
  let prev=0,arcs='';zones.forEach(z=>{const [x0,y0]=pt(prev/vmax),[x1,y1]=pt(Math.min(z[0],vmax)/vmax);arcs+='<path d="M'+x0.toFixed(1)+' '+y0.toFixed(1)+' A'+r+' '+r+' 0 0 1 '+x1.toFixed(1)+' '+y1.toFixed(1)+'" fill="none" stroke="'+z[1]+'" stroke-width="12"/>';prev=z[0]});
  let ndl='';if(v!=null&&isFinite(v)){const [nx,ny]=pt(Math.max(0,Math.min(1,v/vmax)));ndl='<line x1="'+cx+'" y1="'+cy+'" x2="'+nx.toFixed(1)+'" y2="'+ny.toFixed(1)+'" stroke="var(--ink)" stroke-width="2.5"/><circle cx="'+cx+'" cy="'+cy+'" r="4" fill="var(--ink)"/>'}
  return '<svg viewBox="0 0 180 124" width="160" style="max-width:100%;display:block;margin:0 auto">'+arcs+ndl+'<text x="'+cx+'" y="'+(cy+26)+'" text-anchor="middle" style="font-weight:700;font-size:18px" fill="var(--ink)">'+(v==null||!isFinite(v)?'—':fx(v,1)+'%')+'</text></svg>'}
function emfBancoRank(cod){ // posição por ativo e participação no sistema (entre os bancos da base)
  if(typeof BK==="undefined"||!BK.d)return null;const L=[];let tot=0;
  Object.entries(BK.d.b).forEach(([c,b])=>{const ds=Object.keys(b.h).sort(),u=ds.length?b.h[ds[ds.length-1]]:null,a=u&&u.ativo||0;if(a>0){L.push([c,a]);tot+=a}});
  L.sort((x,y)=>y[1]-x[1]);const pos=L.findIndex(x=>x[0]===cod);if(pos<0)return null;const mine=L[pos][1];
  return {pos:pos+1,n:L.length,share:tot>0?mine/tot*100:null}}
function emfBancoHtml(cod){
  if(typeof BK==="undefined"||!BK.d)return '<p class="sub">Carregando os dados dos bancos (IF.data)…</p>';
  const b=BK.d.b[cod];if(!b)return '<p class="sub">Banco não encontrado no IF.data.</p>';
  const c=typeof bkSaudeCalc==="function"?bkSaudeCalc(b):null;if(!c)return '<p class="sub">Sem dados suficientes do banco.</p>';
  const u=c.u,sel='<b style="color:'+BK_COR[c.nivel]+'">'+BK_NV[c.nivel]+'</b>',nome=(b.n||[])[0]||cod,dd=d=>d?d.slice(4)+"/"+d.slice(0,4):"—",rk=emfBancoRank(cod);
  const M=typeof bkMoney==="function"?bkMoney:emfMoney;
  let h='<h3 style="margin:2px 0">'+esc(nomeCx(nome))+'</h3><p class="sub" style="margin:0 0 8px">Banco · IF.data do Banco Central · data-base '+dd(c.d)+' · Situação: '+sel+(rk?' · '+rk.pos+'º de '+rk.n+' por ativo'+(rk.share!=null?' ('+fx(rk.share,2)+'% do sistema)':''):'')+'</p>';
  const GZ_HI=[[10.5,"#e23b2e"],[13,"#f5c518"],[25,"#2ca24f"]];   // Basileia: menor é pior (vermelho à esquerda)
  const GZ_IMO=[[30,"#2ca24f"],[50,"#f5c518"],[60,"#e23b2e"]];     // Imobilização: menor é melhor (verde à esquerda)
  h+='<section class="panel"><div class="label">Último balanço</div><div class="emfgz">'
    +'<div style="text-align:center"><div style="font-size:.78rem;color:var(--muted)">Índice de Basileia</div>'+emfGauge(u.basileia,25,GZ_HI)+'<div style="font-size:.74rem;color:var(--muted)">mínimo 10,5%</div></div>'
    +'<div style="text-align:center"><div style="font-size:.78rem;color:var(--muted)">Índice de Imobilização</div>'+emfGauge(u.imobilizacao,60,GZ_IMO)+'<div style="font-size:.74rem;color:var(--muted)">limite 50%</div></div>'
    +'</div><div class="fnkpis emfkp emfkp5">'+tecKp("Ativo total",M(u.ativo),'')+tecKp("Carteira de crédito",M(u.credito),'')+tecKp("Captações",M(u.captacoes),'')+tecKp("Patrimônio líquido",M(u.pl),'')+tecKp("Lucro líquido (período)",M(u.lucro),'')+'</div></section>';
  const alv=u.alavancagem>0?u.alavancagem:null; // 0 no IF.data = não informado (nenhum banco opera com alavancagem zero)
  h+='<section class="panel"><div class="label">Índices (Banco Central)</div><div class="fnkpis emfkp">'
    +tecKp("Basileia",emfFmt(u.basileia,1,'%'),'mínimo 10,5%',u.basileia!=null&&u.basileia<10.5?'neg':'')+tecKp("Capital principal",emfFmt(u.capital_principal,1,'%'),'núcleo do capital')+tecKp("Capital Nível I",emfFmt(u.nivel1,1,'%'),'')+tecKp("Alavancagem",emfFmt(alv,1,'%'),alv==null?'não informada':'mínimo 3%')+tecKp("Imobilização",emfFmt(u.imobilizacao,1,'%'),'quanto menor, melhor')+tecKp("Rentabilidade (ROE)",emfFmt(u.roe,1,'%'),'lucro anualizado sobre o patrimônio',u.roe<0?'neg':'')+tecKp("Crédito E a H",emfFmt(u.risco_eh,1,'%'),'carteira em risco alto')+'</div>';
  if(c.al&&c.al.length)h+='<p style="margin:6px 0"><b class="neg">Alertas:</b> '+esc(c.al.join(", "))+'.</p>';
  h+='</section>';
  const dt=d=>Date.parse(d.slice(0,4)+"-"+d.slice(4,6)+"-01T00:00:00Z");
  const ser=k=>c.ds.map(d=>{const r=b.h[d];return r&&r[k]!=null&&isFinite(r[k])?[dt(d),r[k]]:null}).filter(Boolean);
  const S=[["Basileia","basileia","var(--accent)",""],["Capital principal","capital_principal","var(--s2)",""],["Capital Nível I","nivel1","var(--s3)","6 5"],["Alavancagem","alavancagem","var(--muted)",""],["Imobilização","imobilizacao","var(--s4)",""]].map(a=>({lab:a[0],col:a[2],dash:a[3]||null,w:2.2,pts:ser(a[1]).filter(p=>a[1]!=="alavancagem"||p[1]>0)})).filter(s=>s.pts.length>=2);
  if(S.length&&typeof fxMulti==="function")h+='<section class="panel"><div class="label">Índices de capital no tempo (%)</div>'+fxMulti(S,{months:true,unit:"%",dots:true,lo0:true,w:620}).replace(/R\$ /g,"")+'<p class="sub" style="font-size:.8rem;margin:4px 0 0">Quando o capital principal é igual ao Nível I, as duas linhas se sobrepõem (Nível I tracejada).</p></section>';
  if(c.ds&&c.ds.length){
    const neg=v=>v!=null&&v<0?' class="neg"':'';
    const COL=[["Basileia","basileia",r=>'<td'+(r.basileia!=null&&r.basileia<10.5?' class="neg"':'')+'>'+emfFmt(r.basileia,1,'%')+'</td>'],["Cap. princ.","capital_principal",r=>'<td>'+emfFmt(r.capital_principal,1,'%')+'</td>'],["Nível I","nivel1",r=>'<td>'+emfFmt(r.nivel1,1,'%')+'</td>'],["ROE","roe",r=>'<td'+neg(r.roe)+'>'+emfFmt(r.roe,1,'%')+'</td>'],["Crédito E a H","risco_eh",r=>'<td>'+emfFmt(r.risco_eh,1,'%')+'</td>'],["Carteira","credito",r=>'<td>'+M(r.credito)+'</td>'],["Lucro","lucro",r=>'<td'+neg(r.lucro)+'>'+M(r.lucro)+'</td>']]
      .filter(a=>c.ds.some(d=>{const r=b.h[d];return r&&r[a[1]]!=null&&isFinite(r[a[1]])}));
    h+='<section class="panel"><div class="label">Evolução trimestral</div><div class="tablewrap" style="max-height:none"><table class="ctab"><thead><tr><th style="text-align:left">Data-base</th>'+COL.map(a=>'<th>'+a[0]+'</th>').join("")+'</tr></thead><tbody>'
      +c.ds.slice().reverse().map(d=>{const r=b.h[d]||{};return '<tr><td style="text-align:left">'+dd(d)+'</td>'+COL.map(a=>a[2](r)).join("")+'</tr>'}).join("")+'</tbody></table></div></section>'}
  h+='<section class="panel"><div class="label">Cobertura do FGC</div><p class="sub" style="margin:4px 0">Para CDB, LCI, LCA, LC e RDB deste banco, o FGC garante até R$ 250 mil por CPF por instituição (teto de R$ 1 milhão a cada 4 anos somando todas). Acima disso, ou em produtos sem FGC (como letras financeiras), o risco é o do próprio banco — use os indicadores acima.</p></section>';
  try{const base=(BK.d.datas&&BK.d.datas[0])||'';if(BK.d.geradoEm)h+='<p class="sub" style="font-size:.78rem;margin-top:8px">Fonte: Banco Central, IF.data'+(base?' · base de '+esc(String(base)):'')+' · coletado em '+fdate(Date.parse(BK.d.geradoEm))+'. O IF.data é semestral/trimestral e sai com atraso.</p>'}catch(x){}
  return h}
function emfRender(){
  const old=$("emfPop");if(old)old.remove();if(!EMF.id)return;
  const body=EMF.kind==="emp"?emfEmpHtml(EMF.id):EMF.kind==="banco"?emfBancoHtml(EMF.id):'';
  const res=emfBusca(EMF.q);
  const busca='<div class="field" style="margin:4px 0 8px"><label for="emfQ">Consultar outro emissor ou banco</label><input id="emfQ" value="'+esc(EMF.q)+'" autocomplete="off" placeholder="nome da empresa ou do banco"></div>'
    +(EMF.q.length>=2?(res.length?'<div class="fnchips" style="margin:-2px 0 10px">'+res.map(r=>'<button type="button" class="fnchip" data-emfsel="'+r.kind+'|'+esc(r.id)+'">'+(r.kind==="banco"?'🏦 ':'🏢 ')+esc(nomeCx(r.n))+'</button>').join("")+'</div>':'<p class="sub" style="margin:-2px 0 10px">Nada encontrado para "'+esc(EMF.q)+'".</p>'):'');
  const html='<div id="emfPop" style="position:fixed;inset:0;z-index:9998;background:rgba(0,0,0,.5);display:flex;align-items:flex-start;justify-content:center;padding:16px;overflow:auto"><div class="panel" role="dialog" aria-modal="true" style="max-width:720px;width:100%;margin:24px 0"><div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;margin-bottom:6px"><div class="label" style="font-size:1.05rem">Ficha do emissor</div><button type="button" class="link" data-emffecha="1" aria-label="Fechar" style="font-size:1.2rem;line-height:1">✕</button></div>'+busca+body+'</div></div>';
  document.body.insertAdjacentHTML("beforeend",html);
  const i=$("emfQ");if(i&&EMF.q){try{i.focus();i.setSelectionRange(i.value.length,i.value.length)}catch(e){}}
}
document.addEventListener("click",e=>{const g=s=>e.target.closest&&e.target.closest(s);let x;
  if((x=g("[data-emficha]"))){emfAbreEmp(x.dataset.emficha);return}
  if((x=g("[data-bkficha]"))){emfAbreBanco(x.dataset.bkficha);return}
  if((x=g("[data-emfsel]"))){const p=x.dataset.emfsel.split("|");if(p[0]==="banco")emfAbreBanco(p.slice(1).join("|"));else emfAbreEmp(p.slice(1).join("|"));return}
  if(g("[data-emffecha]")){emfFecha();return}
  if($("emfPop")&&e.target&&e.target.id==="emfPop"){emfFecha();return}
});
document.addEventListener("input",e=>{if(e.target&&e.target.id==="emfQ"){clearTimeout(EMF_T);EMF.q=e.target.value;emfRender()}});
