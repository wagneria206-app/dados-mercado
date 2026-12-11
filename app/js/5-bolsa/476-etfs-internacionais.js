/* ---------- ETFs: ranking por categoria, com nota e quartil (Brasil = ativos/idx.json; Internacional = eua/etf.json)
   Nota 0–100: retorno (12m e 36m) + retorno por unidade de risco (retorno ÷ volatilidade) + resiliência (perda máxima),
   comparada entre todos os ETFs do mesmo mercado. Quartil: posição dentro da categoria (1º = 25% melhores), como nos fundos.
   É estatística de histórico, não recomendação. */
const ETFI={d:null,load:null,err:null};
/* Taxa de administração (TER, % a.a.) dos ETFs americanos — valores públicos conhecidos das gestoras (aproximados; podem mudar) */
const ETF_TER={SPY:0.09,VOO:0.03,IVV:0.03,VTI:0.03,DIA:0.16,QQQ:0.20,XLK:0.09,VGT:0.09,SMH:0.35,SOXX:0.35,
  XLF:0.09,XLE:0.09,XLV:0.09,XLY:0.09,XLP:0.09,XLI:0.09,XLU:0.09,XLB:0.09,XLC:0.09,
  SCHD:0.06,VYM:0.06,VIG:0.06,DVY:0.38,NOBL:0.35,IWM:0.19,VB:0.05,IJR:0.06,
  VEA:0.03,VWO:0.07,EFA:0.33,EEM:0.70,VXUS:0.05,ACWI:0.32,IEMG:0.09,
  EWZ:0.59,FXI:0.74,MCHI:0.58,EWJ:0.50,INDA:0.62,EWG:0.50,
  AGG:0.03,BND:0.03,TLT:0.15,IEF:0.15,SHY:0.15,LQD:0.14,HYG:0.49,TIP:0.19,BIL:0.14,
  GLD:0.40,IAU:0.25,GLDM:0.10,SLV:0.50,DBC:0.85,USO:0.60,VNQ:0.13,SCHH:0.07,IYR:0.39,
  IBIT:0.25,FBTC:0.25,BITO:0.95};
function etfiBoot(){
  if(ETFI.d||ETFI.load)return ETFI.load;ETFI.err=null;
  ETFI.load=euGet("etf.json").then(j=>{ETFI.d=j&&j.rows?j:{cols:[],cats:[],rows:[]};ETFI.load=null;
    if(activeMod==="ar"&&AT.rk.tipo==="ETF"&&AT.rk.etfm==="int")atRk();
  }).catch(e=>{ETFI.err=e;ETFI.load=null;
    if(activeMod==="ar"&&AT.rk.tipo==="ETF"&&AT.rk.etfm==="int")atRkTable();});
  return ETFI.load;
}
function etfiCatOpts(){
  const D=ETFI.d;if(!D){etfiBoot();return [];}
  const cats=D.cats||[],C={};D.cols.forEach((n,k)=>C[n]=k);const cnt=new Map();
  D.rows.forEach(r=>{const i=cats.indexOf(r[C.cat]);if(i>=0)cnt.set(i,(cnt.get(i)||0)+1)});
  return cats.map((n,i)=>[i,n+" ("+(cnt.get(i)||0)+")"]).filter(([i])=>cnt.get(i));
}
/* percentil (0..1) de um valor dentro de uma lista; maior valor = maior percentil (midrank para empates) */
function etfPct(vals){
  const s=vals.filter(x=>x!=null&&isFinite(x)).slice().sort((a,b)=>a-b);
  return v=>{if(v==null||!isFinite(v)||s.length<2)return s.length?0.5:null;
    let lo=0;while(lo<s.length&&s[lo]<v)lo++;let hi=lo;while(hi<s.length&&s[hi]===v)hi++;
    return ((lo+hi-1)/2)/(s.length-1)};
}
/* nota (percentis no mercado todo) e quartil (dentro da categoria) */
function etfScoreAndQuartile(recs){
  const rv=r=>(r.v12!=null&&r.v12>0&&r.r12!=null)?r.r12/r.v12:null;
  const pR12=etfPct(recs.map(r=>r.r12)),pR36=etfPct(recs.map(r=>r.r36)),pRA=etfPct(recs.map(rv)),pDD=etfPct(recs.map(r=>r.dd));
  recs.forEach(r=>{
    const parts=[],w=[];
    const a=pR12(r.r12),b=pR36(r.r36),ret=[a,b].filter(x=>x!=null);
    if(ret.length){parts.push(ret.reduce((s,x)=>s+x,0)/ret.length);w.push(0.45)}
    const ra=pRA(rv(r));if(ra!=null){parts.push(ra);w.push(0.35)}
    const dd=pDD(r.dd);if(dd!=null){parts.push(dd);w.push(0.20)}
    const sw=w.reduce((s,x)=>s+x,0);
    r.nota=sw>0?Math.round(parts.reduce((s,x,i)=>s+x*w[i],0)/sw*100):null;
  });
  const G=new Map();recs.forEach(r=>{(G.get(r.cat)||G.set(r.cat,[]).get(r.cat)).push(r)});
  G.forEach(L=>{const v=L.filter(r=>r.nota!=null).sort((a,b)=>b.nota-a.nota),n=v.length;
    L.forEach(r=>r.q=null);if(n>=4)v.forEach((r,i)=>{r.q=Math.min(4,Math.floor(i/n*4)+1)})});
}
/* Brasil: todos os ETFs do idx.json (campos já calculados pelo robô) */
function etfNormBr(){
  const I=AT.idx,C=AT.C;if(!I)return [];
  return I.rows.filter(r=>r[C.tipo]==="ETF").map(r=>({
    t:r[0],nome:r[1],catIdx:r[C.setor],cat:I.setores[r[C.setor]]||"Outros",moeda:"R$",
    preco:r[C.preco],r1m:r[C.r1m],r6m:null,ra:r[C.ra],r12:r[C.r12],r36:r[C.r36],
    v12:r[C.v12],dd:r[C.dd36],dy:r[C.dy],liq:r[C.liq]}));
}
/* Internacional: eua/etf.json */
function etfNormInt(){
  const D=ETFI.d;if(!D)return [];const C={};D.cols.forEach((n,k)=>C[n]=k);const cats=D.cats||[];
  return D.rows.map(r=>({
    t:r[C.t],nome:r[C.nome],catIdx:cats.indexOf(r[C.cat]),cat:r[C.cat],moeda:"US$",
    preco:r[C.preco],r1m:r[C.r1m],r6m:r[C.r6m],ra:r[C.ra],r12:r[C.r12],r36:r[C.r36],
    v12:r[C.v12],dd:r[C.dd],dy:null,liq:null,ter:ETF_TER[r[C.t]]!=null?ETF_TER[r[C.t]]:null}));
}
function etfQBadge(q){return q?'<span class="fnq fnq'+q+'">'+q+'º</span>':'—';}
function etfNota(n){return n==null?'—':'<b style="color:'+cbNotaCor(n)+'">'+n+'</b>';}
function etfRender(market){
  const t=$("atRkT");if(!t)return;const rk=AT.rk;
  let recs=market==="int"?etfNormInt():etfNormBr();
  if(!recs.length){
    if(market==="int"){
      if(ETFI.err)t.innerHTML='<p class="warn">Os ETFs internacionais ainda não estão disponíveis ('+esc(ETFI.err.message||ETFI.err)+'). O robô da Bolsa americana monta esta lista uma vez por dia; tente de novo mais tarde.</p>';
      else{t.innerHTML='<p class="sub">Carregando ETFs internacionais…</p>';etfiBoot();}
    }else t.innerHTML='<p class="sub">Nenhum ETF na base.</p>';
    return;
  }
  etfScoreAndQuartile(recs);
  const tx=fnNorm(rk.txt).split(/\s+/).filter(Boolean);
  const catSel=market==="int"?rk.setorI:rk.setor;
  let L=recs.filter(r=>{
    if(market==="int"){if(catSel!==""&&String(r.catIdx)!==String(catSel))return false;}
    else{if(catSel!==""&&r.catIdx!==+catSel)return false;if((r.liq||0)<+rk.liq)return false;}
    if(tx.length){const sk=fnNorm(r.t+" "+(r.nome||"")+" "+(r.cat||""));if(!tx.every(w=>sk.includes(w)))return false;}
    return true;});
  const key=rk.sort,d=rk.dir;
  L=L.sort((a,b)=>{const x=a[key],y=b[key];if(x==null&&y==null)return 0;if(x==null)return 1;if(y==null)return -1;return typeof x==="string"?d*x.localeCompare(y):d*(x-y)});
  const cols=market==="int"
    ?[["t","ETF"],["cat","Categoria"],["preco","Preço"],["ter","Taxa"],["r1m","1m"],["r6m","6m"],["ra","Ano"],["r12","12m"],["r36","36m"],["v12","Vol."],["dd","Perda máx."],["nota","Nota WF"],["q","Quartil"]]
    :[["t","ETF"],["cat","Categoria"],["preco","Preço"],["ra","Ano"],["r12","12m"],["r36","36m"],["dy","DY"],["v12","Vol."],["dd","Perda máx."],["nota","Nota WF"],["q","Quartil"]];
  const esq=c=>c==="t"||c==="cat";
  const cell=(r,c)=>{
    if(c==="t")return (market==="br"?'<button type="button" class="link fnnm" data-atopen="'+esc(r.t)+'">'+esc(r.t)+'</button>':'<b>'+esc(r.t)+'</b>')+'<small>'+esc(r.nome||"")+'</small>';
    if(c==="cat")return '<small>'+esc(r.cat||"")+'</small>';
    if(c==="preco")return r.preco!=null?r.moeda+' '+fx(r.preco,2):'—';
    if(c==="v12")return r.v12!=null?fx(r.v12,2)+'%':'—';
    if(c==="ter")return r.ter!=null?fx(r.ter,2)+'%':'—';
    if(c==="dy")return r.dy!=null?fx(r.dy,2)+'%':'—';
    if(c==="nota")return etfNota(r.nota);
    if(c==="q")return etfQBadge(r.q);
    return fnPct(r[c]);
  };
  let h='<p class="sub" style="margin:8px 0 4px">'+fx(L.length,0)+' ETFs'+(market==="int"&&ETFI.d&&ETFI.d.dt?' · cotações até '+esc(ETFI.d.dt):'')+'. Ordene pela coluna; a Nota e o Quartil apontam os destaques de cada categoria.</p><div class="tablewrap" style="max-height:none"><table class="ctab fnrk"><thead><tr><th>#</th>'
    +cols.map(([c,l])=>'<th data-atsort="'+c+'"'+(esq(c)?' style="text-align:left"':' class="c-ph"')+'>'+l+(rk.sort===c?(rk.dir<0?' ▾':' ▴'):'')+'</th>').join("")+(market==="br"?'<th></th>':'')+'</tr></thead><tbody>';
  L.slice(0,rk.n).forEach((r,j)=>{h+='<tr><td><small>'+(j+1)+'</small></td>'
    +cols.map(([c])=>'<td'+(esq(c)?' class="tw" style="text-align:left;min-width:120px"':' class="c-ph"')+'>'+cell(r,c)+'</td>').join("")
    +(market==="br"?'<td><button type="button" class="link" data-atcmp="'+esc(r.t)+'">'+(AT.cmp.includes(r.t)?'✓':'+')+'</button></td>':'')+'</tr>'});
  h+='</tbody></table></div>'+(L.length>rk.n?'<button type="button" class="btn sec" data-atmore="1" style="margin-top:10px">Mostrar mais 50</button>':'')
    +'<p class="sub" style="font-size:.8rem;margin-top:6px"><b>Nota WF (0–100):</b> combina retorno (12m e 36m), retorno por unidade de risco (retorno ÷ volatilidade) e perda máxima, comparada entre todos os ETFs '+(market==="int"?'internacionais':'brasileiros')+' (mesma escala da Nota WF de ações e fundos). <b>Quartil:</b> posição dentro da categoria (1º = 25% melhores), calculado quando a categoria tem ao menos 4 ETFs. '
    +(market==="int"?'<b>Taxa:</b> taxa de administração (TER) anual, valores públicos conhecidos de cada gestora (aproximados). <b>Retornos pela cotação, em dólar, sem os dividendos</b> — nas categorias de renda (renda fixa, dividendos) o retorno total é maior que o mostrado aqui. Fonte dos preços: Stooq (com atraso). ':'Retornos com proventos; DY = proventos de 12 meses ÷ cotação. Fonte: B3. ')
    +'É um ranking de dados históricos, não recomendação — retorno passado não garante retorno futuro.</p>';
  t.innerHTML=h;
}
function atRkTableInt(){etfRender("int");}
function atRkTableEtfBr(){etfRender("br");}

/* ---------- FIIs/Fiagros/FI-Infra: nota (0–100) e quartil por segmento (mesmo padrão dos fundos e ETFs)
   Nota equilibrada: retorno total 12m (30%), retorno por unidade de risco (20%), DY (20%), perda máxima (15%),
   P/VP (15%, extremos clampados para não premiar fundo descontado por problema). Calculada entre todos os fundos listados.
   Quartil: posição no segmento (1º = 25% melhores), quando o segmento tem ao menos 8 fundos. */
let AT_FIIQN=-1;
function atFiiScore(){
  const I=AT.idx,C=AT.C;if(!I||AT_FIIQN===I.rows.length)return;
  if(C.nota==null){C.nota=I.cols.length;C.q=I.cols.length+1}
  const F=I.rows.filter(r=>AT_FUNDO.has(r[C.tipo]));
  const rv=r=>(r[C.v12]!=null&&r[C.v12]>0&&r[C.r12]!=null)?r[C.r12]/r[C.v12]:null;
  const clampPvp=v=>v==null?null:-Math.min(1.3,Math.max(0.6,v));   // menor P/VP = melhor; extremos clampados
  const pR12=etfPct(F.map(r=>r[C.r12])),pRA=etfPct(F.map(rv)),pDY=etfPct(F.map(r=>r[C.dy])),pDD=etfPct(F.map(r=>r[C.dd36])),pPVP=etfPct(F.map(r=>clampPvp(r[C.pvp])));
  I.rows.forEach(r=>{r[C.nota]=null;r[C.q]=null});
  F.forEach(r=>{const parts=[],w=[];
    const a=pR12(r[C.r12]);if(a!=null){parts.push(a);w.push(0.30)}
    const b=pRA(rv(r));if(b!=null){parts.push(b);w.push(0.20)}
    const c=pDY(r[C.dy]);if(c!=null){parts.push(c);w.push(0.20)}
    const d=pDD(r[C.dd36]);if(d!=null){parts.push(d);w.push(0.15)}
    const e=pPVP(clampPvp(r[C.pvp]));if(e!=null){parts.push(e);w.push(0.15)}
    const sw=w.reduce((s,x)=>s+x,0);r[C.nota]=sw>0?Math.round(parts.reduce((s,x,i)=>s+x*w[i],0)/sw*100):null;});
  const G=new Map();F.forEach(r=>{const g=r[C.setor];(G.get(g)||G.set(g,[]).get(g)).push(r)});
  G.forEach(L=>{const v=L.filter(r=>r[C.nota]!=null).sort((a,b)=>b[C.nota]-a[C.nota]),n=v.length;if(n>=8)v.forEach((r,i)=>{r[C.q]=Math.min(4,Math.floor(i/n*4)+1)})});
  // ETFs brasileiros: mesma Nota WF do ranking (retorno 12m/36m, retorno/risco e perda máxima), guardada no índice para o cérebro
  const E=I.rows.filter(r=>r[C.tipo]==="ETF");
  if(E.length>=4){const rvE=r=>(r[C.v12]>0&&r[C.r12]!=null)?r[C.r12]/r[C.v12]:null;
    const eR12=etfPct(E.map(r=>r[C.r12])),eR36=etfPct(E.map(r=>r[C.r36])),eRA=etfPct(E.map(rvE)),eDD=etfPct(E.map(r=>r[C.dd36]));
    E.forEach(r=>{const parts=[],w=[];const a=eR12(r[C.r12]),b=eR36(r[C.r36]),ret=[a,b].filter(x=>x!=null);
      if(ret.length){parts.push(ret.reduce((s,x)=>s+x,0)/ret.length);w.push(0.45)}
      const rr=eRA(rvE(r));if(rr!=null){parts.push(rr);w.push(0.35)}
      const dd=eDD(r[C.dd36]);if(dd!=null){parts.push(dd);w.push(0.20)}
      const sw=w.reduce((s,x)=>s+x,0);r[C.nota]=sw>0?Math.round(parts.reduce((s,x,i)=>s+x*w[i],0)/sw*100):null})}
  AT_FIIQN=I.rows.length;
}
/* Nota WF de um fundo listado (FII/Fiagro/FI-Infra) ou ETF brasileiro pelo código (para o cérebro e a análise de carteira); null se não aplicável ou sem base */
function cbFiiNota(t){if(typeof AT!=="object"||!AT.idx)return null;try{atFiiScore()}catch(e){return null}const C=AT.C,r=typeof atRow==="function"&&atRow(t);return r&&C.nota!=null&&(AT_FUNDO.has(r[C.tipo])||r[C.tipo]==="ETF")&&r[C.nota]!=null?r[C.nota]:null}
/* linha da Nota WF de um FII/ETF para a barra de sinais da página do ativo (nota colorida + quartil na categoria) */
function cbFiiNotaLinha(t){const n=cbFiiNota(t);if(n==null)return null;const C=AT.C,r=typeof atRow==="function"&&atRow(t),q=r&&C.q!=null?r[C.q]:null;return '<b style="color:'+cbNotaCor(n)+'">'+n+'/100</b>'+(q?' · '+q+'º quartil da categoria':'')}
