/* ---------- Oportunidades do dia: renda fixa, renda variável e fundos numa leitura só, cada item com o porquê e o
   risco. Junta os motores que já existem (taxa do Tesouro contra a própria história, curva de juros, nota de crédito,
   saúde do emissor, Potencial WF das ações, insiders, opções, FIIs, Nota WF dos fundos) e acrescenta a escolha entre
   prefixado e IPCA+ (inflação implícita × Focus). Regras explícitas sobre dados oficiais; não é recomendação. */
const OD={fl:null,esp:0};
/* bases que chegam depois (emissores, insiders, opções): redesenha a tela quando chegarem */
function odSinal(){return [typeof cbSinal==="function"?cbSinal():"",!!(EM&&EM.d),!!(INS&&INS.d),!!(OP&&OP.d),!!OD.cat,!!FT.neg,!!FT.tx,!!OD.flOk,!!(EMP&&EMP.f)].join("|")}
function odEspera(){clearTimeout(odEspera.t);if(activeMod!=="opo")return;const s0=odSinal();
  odEspera.t=setTimeout(()=>{if(activeMod!=="opo")return;if(odSinal()!==s0){OD.tri=null;mkCalc()}else if(++OD.esp<120)odEspera()},1000)}
const odPct=v=>fx(v,0)+'%',odTx=(fam,v)=>(fam==="ipca"?'IPCA + ':fam==="selic"?'Selic + ':'')+fx(v,2)+'%';
/* ---- renda fixa */
/* prefixado × IPCA+ no prazo de 3 anos: inflação que o mercado embute na curva contra a projeção do Focus */
function odPreIpca(){
  let W=null;try{W=curvWins()}catch(e){}const w=W&&W[0];if(!w||!w.b||!w.b.pre||!w.b.ipca||!MC.d||!MC.d.focus)return null;
  const H=3,pre=nssY(w.b.pre,H),real=nssY(w.b.ipca,H),impl=((1+pre/100)/(1+real/100)-1)*100;
  const hoje=new Date(Date.parse(w.date+"T00:00:00Z")),foc=crFocusMedio(H,[hoje.getUTCFullYear(),hoje.getUTCMonth(),hoje.getUTCDate()]);if(foc==null||!isFinite(foc)||!isFinite(impl))return null;
  const dif=impl-foc,ano=hoje.getUTCFullYear()+H;
  if(Math.abs(dif)<0.25)return {lado:null,pre,real,impl,foc,dif,ano,dt:w.date};
  return {lado:dif>0?"pre":"ipca",pre,real,impl,foc,dif,ano,dt:w.date}}
function odRendaFixa(){
  const L=[];
  // 1) Tesouro Direto com taxa de compra entre as mais altas da história do título
  try{oppData().filter(o=>isFinite(o.pctl)&&o.pctl>=80&&o.n>=250&&o.fam!=="selic"&&o.mat>VAL+365*DAY).sort((a,b)=>b.pctl-a.pctl).slice(0,3).forEach(o=>{
    const vsA=isFinite(o.anb)?o.buy-o.anb:null;
    L.push({tipo:"Tesouro Direto",nome:o.name,link:'<button type="button" class="link" data-txgo="'+TX_KIND.indexOf(o.kind)+'|'+txMatFromKind(o.kind,o.d)+'">'+esc(o.name)+'</button>',taxa:odTx(o.fam,o.buy),sc:o.pctl,
      pq:['taxa de compra maior que em <b>'+odPct(o.pctl)+'</b> dos dias desde '+(isFinite(o.since)?new Date(o.since).getUTCFullYear():'o lançamento'),isFinite(o.avg)?'média dos últimos 12 meses: '+odTx(o.fam,o.avg):'',vsA!=null&&Math.abs(vsA)>=0.03?(vsA>0?'o Tesouro vende '+fx(vsA*100,0)+' centésimos acima da taxa de mercado (ANBIMA)':'o Tesouro vende '+fx(-vsA*100,0)+' centésimos abaixo da taxa de mercado (ANBIMA)'):''].filter(Boolean),
      risco:'se os juros subirem mais, o preço cai antes do vencimento; levado até o vencimento, rende a taxa contratada'})})}catch(e){}
  // 2) prefixado ou IPCA+ (a escolha do momento)
  const pi=odPreIpca();
  if(pi&&pi.lado)L.push({tipo:"Prefixado × IPCA+",nome:pi.lado==="pre"?"Prefixado até "+pi.ano:"IPCA+ até "+pi.ano,link:'<button type="button" class="link" data-mkgo="ju">'+(pi.lado==="pre"?"Prefixado até "+pi.ano:"IPCA+ até "+pi.ano)+'</button>',taxa:pi.lado==="pre"?fx(pi.pre,2)+'% a.a.':'IPCA + '+fx(pi.real,2)+'%',sc:Math.min(99,60+Math.abs(pi.dif)*40),
    pq:['o mercado embute inflação de <b>'+fx(pi.impl,2)+'%</b> ao ano até '+pi.ano+'; os economistas do Focus projetam <b>'+fx(pi.foc,2)+'%</b>'+(pi.lado==="pre"?' (parte da diferença é o prêmio que o mercado cobra pela incerteza da inflação)':''),pi.lado==="pre"?'se a inflação vier como o Focus, o prefixado rende cerca de '+fx(pi.dif,2)+' p.p. por ano a mais que o IPCA+ do mesmo prazo':'se a inflação vier como o Focus, o IPCA+ rende cerca de '+fx(-pi.dif,2)+' p.p. por ano a mais que o prefixado do mesmo prazo'],
    risco:pi.lado==="pre"?'se a inflação surpreender para cima, o prefixado perde para o IPCA+ (que protege do IPCA)':'se a inflação ficar abaixo do Focus, o prefixado teria rendido mais'});
  // 3) melhor ponto da curva (carrego e rolagem)
  try{const w=curvWins()[0],P=crRoll(w.b.pre,CR_PZ).filter(x=>x.T>=2&&x.col!=null).sort((a,b)=>b.col-a.col)[0],R=crRoll(w.b.ipca,CR_PZR).filter(x=>x.T>=2&&x.col!=null).sort((a,b)=>b.col-a.col)[0];
    const y=new Date(VAL).getUTCFullYear();
    if(P)L.push({tipo:"Curva de juros",nome:"Prefixado de "+P.T+" anos ("+(y+P.T)+")",link:'<button type="button" class="link" data-mkgo="ju">Prefixado de '+P.T+' anos ('+(y+P.T)+')</button>',taxa:fx(P.yT*100,2)+'% a.a.',sc:55,
      pq:['rende '+fx(P.ret*100,2)+'% em 12 meses se a curva ficar parada (carrego mais a rolagem para prazos menores)','a taxa pode subir até '+fx(P.col,2)+' p.p. antes de render menos que o título de 1 ano: é o ponto da curva com mais folga'],risco:'alta forte dos juros acima dessa folga'});
    if(R)L.push({tipo:"Curva de juros",nome:"IPCA+ de "+R.T+" anos ("+(y+R.T)+")",link:'<button type="button" class="link" data-mkgo="ju">IPCA+ de '+R.T+' anos ('+(y+R.T)+')</button>',taxa:'IPCA + '+fx(R.yT*100,2)+'%',sc:55,
      pq:['juro real de '+fx(R.yT*100,2)+'% ao ano','a taxa pode subir até '+fx(R.col,2)+' p.p. antes de render menos que o IPCA+ de 1 ano'],risco:'alta forte dos juros reais acima dessa folga'})}catch(e){}
  // 4) crédito privado: triagem de taxa, garantia e saúde do emissor (odTriagem)
  const T=odTriagem();if(T)T.ok.slice(0,4).forEach(x=>L.push(odCredItem(x)));
  return L}
/* ---- triagem do crédito privado: as três perguntas de cada debênture (paga bem? tem garantia? o emissor aguenta?),
   com a mesma regra do Parecer WF da ficha (prAvalia). Garantia e CNPJ vêm do catálogo do SND; o balanço, da CVM. */
function odCat(){if(OD.cat||OD.catLoad)return OD.cat;OD.catLoad=roboGet("catalogo_debentures.json").then(j=>{OD.cat=j&&j.papers?j:{papers:{}};OD.catLoad=null;if(activeMod==="opo")mkCalc()}).catch(()=>{OD.cat={papers:{}};OD.catLoad=null});return null}
function odTriagem(){
  const L=cbCredNota();if(!L)return null;const cat=odCat();try{ftLoad()}catch(e){}try{empBoot()}catch(e){}if(typeof EM==="object"&&!EM.d)emBoot();if(!cat)return null;
  const key=[L.length,!!(EM&&EM.d),!!FT.neg,!!FT.tx,!!(EMP&&EMP.f)].join("|");if(OD.tri&&OD.triK===key)return OD.tri;
  const ok=[],arm=[],sem=[];let n=0,gReal=0,eOk=0;
  L.forEach(d=>{if(d.dur<0.5)return;n++;const f=(cat.papers[d.cod]||{}).ficha||{},a=prAvalia(d,f,d.cod),g=ftGar(f.garantia),e=a.saude;if(g&&g[2]==="pos")gReal++;if(e&&e.nivel===1)eOk++;
    const pr=f.cnpj&&typeof emPares==="function"?emParesLeitura(emPares(f.cnpj)):null;let fatos=false;try{fatos=!!(f.cnpj&&empAlertas(f.cnpj,'emissor').some(o=>o.nv<=2))}catch(z){}
    // as três perguntas: 1) paga bem (acima dos pares, sem spread de estresse); 2) a garantia não é quirografária nem subordinada;
    // 3) o emissor não está frágil, não é pior que os pares do setor, o rating não é especulativo e não há fato relevante grave
    const p1=!d.est&&d.dif!=null&&d.dif>=0.3,p2=!(g&&g[2]==="neg"),p3=!(e&&e.nivel===3)&&!(pr&&pr.lado==="neg")&&!(d.nt!=null&&d.nt>=11)&&!fatos;
    const comp=(g&&g[2]==="pos"?1:0)+(e&&e.nivel===1?1:0)+(pr&&pr.lado==="pos"?1:0)+(d.nt!=null&&d.nt<=4?1:0),falta=(g?0:1)+(e?0:1);
    const x=Object.assign({},d,{a,g,e,f,pr,comp,falta});
    if(p1&&p2&&p3)ok.push(x);
    else if(d.dif!=null&&d.dif>=0.5&&(d.est||!p2||(e&&e.nivel===3)||(pr&&pr.lado==="neg")))arm.push(x);
    if(!g&&!e)sem.push(x)});
  // primeiro os de informação completa e mais pontos fortes (garantia real, emissor confortável, melhor que os pares, rating alto)
  ok.sort((p,q)=>p.falta-q.falta||q.comp-p.comp||q.nota-p.nota);arm.sort((p,q)=>q.dif-p.dif);
  OD.tri={ok,arm,n,gReal,eOk,sem:sem.length};OD.triK=key;return OD.tri}
function odCredItem(x){const pq=x.a.F.slice(0,4);
  if(x.isento&&x.rf==="ipca"){const t=VAL+x.dur*365.25*DAY,i=implAt(t),ir=irRate(Math.max(181,(parseDate(x.venc)-VAL)/DAY));if(isFinite(i)){const nom=(1+x.tx/100)*(1+i/100)-1,eq=((1+nom/(1-ir))/(1+i/100)-1)*100;pq.push('equivale a cerca de IPCA + '+fx(eq,2)+'% num título tributado')}}
  return {tipo:"Crédito privado",nome:x.cod,link:'<button type="button" class="link" data-crcalc="'+esc(x.cod)+'">'+esc(x.cod)+'</button><small style="display:block;color:var(--muted)">'+esc(x.nome).slice(0,40)+'</small>',taxa:(x.rf==="ipca"?'IPCA + ':'CDI + ')+fx(x.tx,2)+'%',sc:x.nota,
    pq:pq.concat(x.falta?['<span style="color:var(--warn)">'+(x.g?'':'garantia não informada')+(x.g||x.e?'':' e ')+(x.e?'':'balanço do emissor não disponível')+'</span>']:[]),risco:x.a.X.concat(x.a.N.filter(t=>!/em linha|não informada|ainda não coletado|sem rating/.test(t))).slice(0,2).concat(['sem FGC: se o emissor não pagar, a perda é do investidor']).join('; ')}}
function odTriagemHtml(){const T=odTriagem();if(!T)return '<p class="sub">'+(OD.catLoad||!CRB.L?'Carregando o catálogo de debêntures, as garantias e os balanços dos emissores…':'Triagem indisponível agora.')+'</p>';
  const lin=x=>{const g=x.g?'<b class="'+(x.g[2]==="pos"?'pos':x.g[2]==="neg"?'neg':'')+'">'+esc(x.g[0])+'</b>':'<span style="color:var(--muted)">não informada</span>',e=x.e?'<b style="color:'+EM_COR[x.e.nivel]+'">'+EM_NV[x.e.nivel]+'</b>'+(x.e.lev!=null?' <small>('+fx(x.e.lev,1)+'x EBITDA'+(()=>{const P=x.f.cnpj&&typeof emPares==="function"?emPares(x.f.cnpj):null;return P&&P.p.lev!=null?'; setor '+fx(P.p.lev,1)+'x':''})()+')</small>':''):'<span style="color:var(--muted)">sem balanço</span>';
    return '<tr><td style="text-align:left"><button type="button" class="link" data-crcalc="'+esc(x.cod)+'">'+esc(x.cod)+'</button>'+(x.isento?' <small>isenta</small>':'')+'<small style="display:block;color:var(--muted)">'+esc(x.nome).slice(0,34)+'</small></td><td>'+(x.rf==="ipca"?'IPCA + ':'CDI + ')+fx(x.tx,2)+'%<small style="display:block" class="'+(x.dif>=0?'pos':'neg')+'">'+(x.dif>=0?'+':'−')+fx(Math.abs(x.dif),2)+' p.p. vs pares</small></td><td style="text-align:left"><small>'+g+'</small></td><td style="text-align:left"><small>'+e+(x.ntxt?'<span style="display:block">rating '+esc(x.ntxt)+'</span>':'')+'</small></td><td>'+fx(x.dur,1)+' a</td></tr>'};
  const tab=(L,cap)=>L.length?'<div class="tablewrap" style="max-height:none"><table class="ctab" data-ordok="1"><thead><tr><th style="text-align:left">Debênture</th><th>1. Paga bem?</th><th style="text-align:left">2. Garantia</th><th style="text-align:left">3. Emissor (e pares do setor)</th><th>Prazo médio</th></tr></thead><tbody>'+L.slice(0,cap).map(lin).join("")+'</tbody></table></div>':'';
  return '<p class="sub"><b>'+T.n+'</b> debêntures com taxa da ANBIMA avaliadas nas três perguntas: <b>'+T.ok.length+'</b> passam nas três (pagam acima de papéis parecidos sem spread de estresse; garantia não quirografária nem subordinada; emissor sem balanço frágil, não pior que os pares do setor, sem rating especulativo e sem fato relevante grave). Primeiro, as de informação completa e mais pontos fortes. '+T.gReal+' têm garantia real; '+T.eOk+' têm emissor com balanço confortável.'+(T.sem?' Em '+T.sem+' faltam a garantia e o balanço: nelas, a avaliação fica só no preço.':'')+'</p>'
    +tab(T.ok,15)
    +(T.arm.length?'<div class="label" style="margin-top:10px;color:var(--loss)">Pagam muito, mas com motivo: as armadilhas</div><p class="sub" style="margin:2px 0 6px">Taxa bem acima dos pares junto com spread de estresse, sem garantia (quirografária ou subordinada) ou emissor com balanço frágil. A taxa alta é o preço desse risco.</p>'+tab(T.arm,8):'')}
/* ---- renda variável */
function odRendaVariavel(A){
  const L=[],C=AT.C,ok=A?A.L.filter(x=>!x.fl.length):[];
  // 1) ações com mais Potencial WF
  ok.slice(0,3).forEach(x=>L.push({tipo:"Ação",nome:x.t,link:'<button type="button" class="link" data-atopen="'+x.t+'"><b>'+x.t+'</b></button><small style="display:block;color:var(--muted)">'+esc(x.s)+'</small>',taxa:'Potencial '+x.pot,sc:x.pot,
    pq:[odMotivoAcao(x)],risco:x.nz?'lucro dos últimos 12 meses acima do padrão: confira os balanços':'o desconto pode refletir piora do negócio que ainda não chegou ao lucro'}));
  // 2) insiders comprando em ação com potencial
  try{if(typeof INS==="object"){if(!INS.d)insBoot();else{const pot=new Map(ok.map(x=>[x.t,x]));const I=[];Object.entries(INS.d.cias).forEach(([cnpj,c])=>{const s=insSaldo(c,2,["ctl","cons","dir"]);if(s.s<1e6)return;const r=insTicker(cnpj);const x=r&&pot.get(r[0]);if(x&&x.pot>=55)I.push({x,s})});
    I.sort((a,b)=>b.s.s-a.s.s).slice(0,2).forEach(({x,s})=>L.push({tipo:"Ação · insiders",nome:x.t,link:'<button type="button" class="link" data-atopen="'+x.t+'"><b>'+x.t+'</b></button>',taxa:'Potencial '+x.pot,sc:x.pot+5,
      pq:['controladores, conselheiros e diretores <b>compraram '+fnMoney(s.s)+'</b> a mais do que venderam nos 2 meses mais recentes informados à CVM','Potencial WF de '+x.pot+': '+odMotivoAcao(x)],risco:'compras de insiders podem ter motivo societário (controle, plano de remuneração); não garantem alta'}))}}}catch(e){}
  // 3) opções caras em ação de qualidade: renda com venda coberta
  try{if(typeof OP==="object"){if(!OP.d)opBoot();else{const V=[];ok.forEach(x=>{if(x.P.qual<60)return;const H=OP.d.t[x.t];if(!H||H.length<40)return;const iv=h=>h[1]!=null&&h[2]!=null?(h[1]+h[2])/2:h[1]!=null?h[1]:h[2];const u=iv(H[H.length-1]);if(u==null)return;
      const s=H.map(iv).filter(v=>v!=null),rk=s.filter(v=>v<u).length/s.length*100;if(rk>=85)V.push({x,u,rk,n:s.length})});
    V.sort((a,b)=>b.rk-a.rk).slice(0,2).forEach(({x,u,rk,n})=>L.push({tipo:"Ação · opções",nome:x.t,link:'<button type="button" class="link" data-atopen="'+x.t+'"><b>'+x.t+'</b></button>',taxa:'vol. implícita '+fx(u,0)+'%',sc:rk,
      pq:['opções <b>caras</b>: volatilidade implícita maior que em '+odPct(rk)+' dos '+n+' pregões guardados','ação de qualidade ('+fx(x.P.qual,0)+'/100): quem já tem a ação pode vender CALL coberta e receber um prêmio alto; quem quer comprar pode vender PUT com o dinheiro reservado'],risco:'a venda coberta limita o ganho se a ação disparar; a PUT obriga a comprar se a ação cair'}))}}}catch(e){}
  // 4) qualidade em queda forte na semana (possível exagero)
  try{ok.filter(x=>{const r=atRow(x.t),v=r&&r[C.v12],r5=r&&r[C.r5];return x.P.qual>=60&&v>0&&r5!=null&&r5/(v/Math.sqrt(52))<=-2}).slice(0,2).forEach(x=>{const r=atRow(x.t);
    L.push({tipo:"Ação · queda forte",nome:x.t,link:'<button type="button" class="link" data-atopen="'+x.t+'"><b>'+x.t+'</b></button>',taxa:fx(r[C.r5],1)+'% na semana',sc:50,
      pq:['caiu '+fx(-r[C.r5],1)+'% na semana, mais de 2 vezes a oscilação normal dela, mesmo sendo de qualidade alta ('+fx(x.P.qual,0)+'/100)'],risco:'pode ser notícia ruim de verdade: confira os fatos relevantes antes'})})}catch(e){}
  // 5) FIIs com desconto e rendimento dentro do padrão
  try{const F=AT.idx.rows.filter(r=>r[C.tipo]==="FII"&&(r[C.liq]||0)>=2e6&&r[C.dy]>0&&r[C.dy]<20&&r[C.pvp]>=0.5&&r[C.pvp]<0.95).sort((a,b)=>(b[C.dy]/b[C.pvp])-(a[C.dy]/a[C.pvp])).slice(0,10);
    const falta=F.filter(r=>!AT.files.has(r[0])).map(r=>r[0]);if(falta.length&&!OD.fl){OD.fl=Promise.all(falta.map(t=>atFile(t).catch(()=>null))).then(()=>{OD.flOk=true})}
    let n=0;F.forEach(r=>{if(n>=3)return;const pv=prProv(AT.files.get(r[0]));if(pv&&pv.atip)return;const cdi=MK.inf&&MK.inf.selic_meta?MK.inf.selic_meta.valor:null;
      L.push({tipo:"FII",nome:r[0],link:'<button type="button" class="link" data-atopen="'+r[0]+'"><b>'+r[0]+'</b></button><small style="display:block;color:var(--muted)">'+esc(nomeCx(r[1]||"")).slice(0,34)+'</small>',taxa:fx(r[C.dy],1)+'% em 12m',sc:Math.min(90,r[C.dy]/r[C.pvp]*5),
        pq:['rendimento de <b>'+fx(r[C.dy],1)+'%</b> nos últimos 12 meses, isento de IR (equivale a '+fx(r[C.dy]/0.85,1)+'% num investimento tributado a 15%)'+(cdi?'; Selic em '+fx(cdi,2)+'%':''),'cota a '+fx(r[C.pvp],2)+' vez o patrimônio: '+fx((1-r[C.pvp])*100,0)+'% de desconto',pv?'rendimento dentro do padrão dos 4 anos anteriores ('+fx(pv.dyp,1)+'%)':'padrão de rendimento ainda carregando'],
        risco:'desconto grande pode refletir vacância, inadimplência ou problema nos recebíveis: leia o relatório gerencial'});n++})}catch(e){}
  return L}
function odMotivoAcao(x){const m=[];if(x.hist!=null&&x.hist>=70)m.push('P/L de '+fx(x.pl,1)+', abaixo da própria mediana de 5 anos'+(x.up!=null&&x.up>0?' (se voltasse a ela, +'+fx(x.up,0)+'% no preço)':''));if(x.P.valor>=70)m.push('barata contra o setor');if(x.P.qual>=70)m.push('alta qualidade');if(x.P.mom>=70)m.push('em tendência de alta');if(x.P.risco>=70)m.push('oscila pouco');if(x.dy>=7)m.push('proventos de '+fx(x.dy,1)+'% em 12 meses');return m.slice(0,3).join('; ')||'conjunto equilibrado de valor, qualidade e momento'}
/* ---- fundos: o melhor de cada categoria grande, consistente e com custo razoável */
function odFundos(){
  if(typeof FN!=="object"||!FN.idx)return null;const N=cbFnNota();if(!N)return null;try{fnQuartis()}catch(e){}
  const I=FN.idx,C=FN.C,R=new Map(I.rows.map(r=>[r[0],r])),cdi=I.cdi12,G=new Map();
  N.forEach(x=>{(G.get(x.a)||G.set(x.a,[]).get(x.a)).push(x)});
  const med=a=>{const v=a.filter(y=>y!=null&&isFinite(y)).sort((p,q)=>p-q);return v.length?v[v.length>>1]:null};
  const L=[];G.forEach((xs,a)=>{if(xs.length<30)return;const rs=xs.map(x=>R.get(x.c)).filter(Boolean),m12=med(rs.map(r=>r[C.r12])),mtx=med(rs.map(r=>r[C.tadm]));
    const b=xs.filter(x=>{const r=R.get(x.c);return r&&x.cot>=500&&x.nota>=80&&(C.q36==null||r[C.q36]===1||r[C.q36]===2)}).sort((p,q)=>q.nota-p.nota)[0];if(!b)return;const r=R.get(b.c),cat=I.anbima[a]||"";
    const pq=['Nota WF <b>'+b.nota+'</b> entre '+b.np+' fundos de '+esc(cat)];
    if(r[C.r12]!=null)pq.push('12 meses: <b>'+fx(r[C.r12],1)+'%</b>'+(cdi>0?' ('+fx(r[C.r12]/cdi*100,0)+'% do CDI)':'')+(m12!=null?', contra '+fx(m12,1)+'% da mediana da categoria':''));
    if(C.q36!=null&&r[C.q36]===1)pq.push('no 1º quartil da categoria em 36 meses: consistência, não só um ano bom');
    if(r[C.tadm]!=null&&mtx!=null)pq.push('taxa de administração de '+fx(r[C.tadm],2)+'% '+(r[C.tadm]<mtx?'(abaixo':'(acima')+' da mediana de '+fx(mtx,2)+'%)');
    const rv=/a[çc][õo]es|multimercado|cambial|internacional/i.test(cat);
    L.push({tipo:"Fundo · "+cat.split(" ")[0],nome:nomeCx(b.n),link:'<button type="button" class="link" data-cbfn="'+b.c+'">'+esc(nomeCx(String(b.n))).slice(0,48)+'</button><small style="display:block;color:var(--muted)">'+esc(cat)+'</small>',taxa:r[C.r12]!=null?fx(r[C.r12],1)+'% em 12m':'—',sc:b.nota,np:b.np,
      pq,risco:rv?'oscila com a Bolsa, o câmbio ou as apostas do gestor; resultado passado não se repete':'confira o prazo de resgate e o risco de crédito da carteira na lâmina'})});
  return L.sort((p,q)=>q.np-p.np).slice(0,8).sort((p,q)=>q.sc-p.sc)}
/* ---- tela */
function odTabela(L,vazio){if(!L||!L.length)return '<p class="sub">'+(vazio||'Nenhum sinal forte nos dados de hoje.')+'</p>';
  return '<div class="tablewrap" style="max-height:none"><table class="ctab"><thead><tr><th style="text-align:left">Onde</th><th style="text-align:left">Tipo</th><th>Taxa ou sinal</th></tr></thead><tbody>'
    +L.map(x=>'<tr class="opoLn"><td style="text-align:left">'+x.link+'</td><td style="text-align:left"><small><b>'+esc(x.tipo)+'</b></small></td><td><b>'+x.taxa+'</b></td></tr><tr class="opoPq"><td colspan="3" style="text-align:left;white-space:normal"><small style="display:block;line-height:1.45;white-space:normal"><b>Por quê:</b> '+x.pq.join('; ')+'.<br><b style="color:var(--warn)">Risco:</b> '+x.risco+'.</small></td></tr>').join("")+'</tbody></table></div>'}
function odHtml(A){
  OD.esp=0;const RF=odRendaFixa(),RV=odRendaVariavel(A),FD=odFundos(),out=[];
  // destaques: o primeiro de cada frente
  const D=[RF.find(x=>x.tipo==="Tesouro Direto")||RF[0],RF.find(x=>x.tipo==="Prefixado × IPCA+"),RF.find(x=>x.tipo==="Crédito privado"),RV.find(x=>x.tipo==="Ação"),RV.find(x=>x.tipo==="FII"),FD&&FD[0]].filter(Boolean);
  const dts=[AT.idx&&AT.idx.dt?'Bolsa '+fdate(Date.parse(String(AT.idx.dt).slice(0,10)+"T00:00:00Z")):'',CRB.ref?'crédito '+fdate(Date.parse(CRB.ref+"T00:00:00Z")):'',typeof FN==="object"&&FN.idx&&FN.idx.dt?'fundos '+fdate(Date.parse(String(FN.idx.dt).slice(0,10)+"T00:00:00Z")):''].filter(Boolean).join(' · ');
  out.push('<h3>Destaques do dia</h3><p class="sub">O melhor sinal de cada frente nos dados de hoje'+(dts?' ('+dts+')':'')+'. Toque no nome para abrir a ficha.</p>'
    +(D.length?'<ul class="odl" style="margin:6px 0 0;padding-left:18px;line-height:1.5">'+D.map(x=>'<li><b>'+esc(x.tipo)+':</b> '+x.link.replace(/<small[\s\S]*?<\/small>/g,'')+' · '+x.taxa+'<small style="display:block;color:var(--muted)">'+x.pq[0]+'</small></li>').join("")+'</ul>':'<p class="sub">Carregando os dados…</p>'));
  out.push('<h3>Renda fixa</h3><p class="sub">Tesouro com taxa historicamente alta, a escolha entre prefixado e IPCA+, o ponto da curva com mais folga e o crédito privado que passa nas três perguntas: paga bem, tem garantia e o emissor aguenta (detalhes na triagem abaixo).</p>'+odTabela(RF,CRB.L?'':'Carregando as taxas de crédito…'));
  out.push('<h3>Crédito privado: taxa, garantia e emissor</h3>'+odTriagemHtml());
  const pi=odPreIpca();if(pi&&!pi.lado)out.push('<p class="sub" style="margin-top:6px"><b>Prefixado × IPCA+:</b> empate. O mercado embute '+fx(pi.impl,2)+'% de inflação ao ano até '+pi.ano+' e o Focus projeta '+fx(pi.foc,2)+'%: a escolha depende da proteção que você quer contra a inflação.</p>');
  out.push('<h3>Renda variável: sinais do dia</h3><p class="sub">As ações de maior Potencial WF (lista completa abaixo), insiders comprando, opções caras em ações de qualidade, quedas fora do normal e FIIs com desconto e rendimento dentro do padrão.</p>'+odTabela(RV,AT.idx?'':'Carregando a Bolsa…'));
  out.push('<h3>Fundos</h3><p class="sub">O fundo de maior Nota WF em cada categoria ANBIMA grande (mais de 30 fundos), entre os abertos ao público com 500 cotistas ou mais, nota de 80 para cima e consistência nos 36 meses (1º ou 2º quartil).</p>'+odTabela(FD,typeof FN==="object"&&FN.idx?'Nenhum fundo passou nos filtros hoje.':'Carregando a base de fundos da CVM…'));
  setTimeout(odEspera,0);return out}
