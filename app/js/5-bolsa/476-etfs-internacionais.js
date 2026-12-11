/* ---------- ETFs internacionais (EUA): ranking por categoria (robô eua → eua/etf.json) */
const ETFI={d:null,load:null,err:null};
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
function etfiCell(r,C,c){
  if(c==="t")return '<b>'+esc(r[C.t])+'</b><small>'+esc(r[C.nome]||"")+'</small>';
  if(c==="cat")return '<small>'+esc(r[C.cat]||"")+'</small>';
  if(c==="preco"){const v=r[C.preco];return v!=null?'US$ '+fx(v,2):'—';}
  if(c==="v12"){const v=r[C.v12];return v!=null?fx(v,2)+'%':'—';}
  return fnPct(r[C[c]]);
}
function atRkTableInt(){
  const t=$("atRkT");if(!t)return;const rk=AT.rk,D=ETFI.d;
  if(!D){
    if(ETFI.err)t.innerHTML='<p class="warn">Os ETFs internacionais ainda não estão disponíveis ('+esc(ETFI.err.message||ETFI.err)+'). O robô da Bolsa americana monta esta lista uma vez por dia; tente de novo mais tarde.</p>';
    else{t.innerHTML='<p class="sub">Carregando ETFs internacionais…</p>';etfiBoot();}
    return;
  }
  const C={};D.cols.forEach((n,k)=>C[n]=k);const cats=D.cats||[];
  const tx=fnNorm(rk.txt).split(/\s+/).filter(Boolean);
  let L=D.rows.filter(r=>{
    if(rk.setorI!==""&&String(cats.indexOf(r[C.cat]))!==String(rk.setorI))return false;
    if(tx.length){const sk=fnNorm(r[C.t]+" "+(r[C.nome]||"")+" "+(r[C.cat]||""));if(!tx.every(w=>sk.includes(w)))return false;}
    return true;});
  const k=C[rk.sort]!=null?C[rk.sort]:C.r12,d=rk.dir;
  L=L.slice().sort((a,b)=>{const x=a[k],y=b[k];if(x==null&&y==null)return 0;if(x==null)return 1;if(y==null)return -1;return typeof x==="string"?d*x.localeCompare(y):d*(x-y)});
  const cols=[["t","ETF"],["cat","Categoria"],["preco","Preço (US$)"],["r1m","1m"],["r6m","6m"],["ra","Ano"],["r12","12m"],["r36","36m"],["v12","Vol. 12m"],["dd","Perda máx."]];
  const cls=c=>["r1m","r6m","ra","r12","r36","v12","dd"].includes(c)?"c-ph":"";
  let h='<p class="sub" style="margin:8px 0 4px">'+fx(L.length,0)+' ETFs internacionais'+(D.dt?' · cotações até '+esc(D.dt):'')+'.</p><div class="tablewrap" style="max-height:none"><table class="ctab fnrk"><thead><tr><th>#</th>'+cols.map(([c,l])=>'<th data-atsort="'+c+'" class="'+cls(c)+'"'+(c==="t"||c==="cat"?' style="text-align:left"':'')+'>'+l+(rk.sort===c?(rk.dir<0?' ▾':' ▴'):'')+'</th>').join("")+'</tr></thead><tbody>';
  L.slice(0,rk.n).forEach((r,j)=>{h+='<tr><td><small>'+(j+1)+'</small></td>'+cols.map(([c])=>'<td class="'+cls(c)+(c==="t"||c==="cat"?' tw" style="text-align:left;min-width:120px':'')+'">'+etfiCell(r,C,c)+'</td>').join("")+'</tr>'});
  h+='</tbody></table></div>'+(L.length>rk.n?'<button type="button" class="btn sec" data-atmore="1" style="margin-top:10px">Mostrar mais 50</button>':'')+'<p class="sub" style="font-size:.8rem;margin-top:6px">ETFs listados nos EUA, por categoria. Retornos pela cotação (sem dividendos), em dólar; volatilidade anualizada e perda máxima (drawdown) pelo histórico diário. Fonte: Stooq (cotações com atraso). É um ranking de dados históricos, não recomendação — retorno passado não garante retorno futuro.</p>';
  t.innerHTML=h;
}
