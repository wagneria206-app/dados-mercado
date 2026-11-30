/* ---------- Parecer WF do título (debêntures): junta, numa leitura só, o que a ficha mostra espalhado: quanto o papel
   paga contra os pares, garantia, rating, saúde do emissor, liquidez no secundário, tendência da taxa e prazo. */
/* avaliação de uma debênture: d (linha de cbCredNota) e f (ficha do SND). A mesma regra serve ao parecer da ficha e à
   triagem de todas as debêntures (Oportunidades). Devolve os pontos a favor (F), contra (X) e neutros (N) e o veredito. */
function prAvalia(d,f,code){f=f||{};const F=[],X=[],N=[];
  if(d.dif!=null){if(d.est)X.push('paga '+fx(d.dif,1)+' p.p. acima de papéis parecidos: o mercado cobra como risco alto de calote');else if(d.dif>=0.3)F.push('paga '+fx(d.dif,2)+' p.p. acima de papéis parecidos'+(d.dif>1.5?' (prêmio alto: entenda o motivo antes)':''));else if(d.dif<=-0.3)X.push('paga '+fx(-d.dif,2)+' p.p. abaixo de papéis parecidos');else N.push('paga em linha com papéis parecidos')}
  const g=ftGar(f.garantia);if(g){if(g[2]==="pos")F.push(g[0].toLowerCase()+': '+g[1]);else if(g[2]==="neg")X.push(g[0].toLowerCase()+': '+g[1]);else N.push(g[0].toLowerCase())}else N.push('garantia não informada na ficha do SND');
  if(d.nt!=null){if(d.nt<=4)F.push('rating '+esc(d.ntxt)+' em escala nacional (grau alto)');else if(d.nt>=11)X.push('rating '+esc(d.ntxt)+', abaixo do grau de investimento');else N.push('rating '+esc(d.ntxt))}else N.push('sem rating nas carteiras dos fundos (CVM)');
  let saude=null;try{if(f.cnpj&&typeof EM!=="undefined"&&EM.d&&EM.d.e[f.cnpj]){const c=emCalc(EM.d.e[f.cnpj]);if(c){saude=c;if(c.nivel===1)F.push('emissor com balanço saudável'+(c.lev!=null?' (dívida líquida de '+fx(c.lev,1)+' vezes o EBITDA)':''));else if(c.nivel===3)X.push('emissor com balanço frágil'+(c.alerta.length?': '+esc(c.alerta[0]):''));else N.push('balanço do emissor em nível de atenção')}}}catch(e){}
  if(!saude)N.push('balanço do emissor ainda não coletado');
  try{if(f.cnpj&&typeof emPares==='function'){const pr=emParesLeitura(emPares(String(f.cnpj).replace(/\D/g,'')));if(pr){if(pr.lado==='pos')F.push('melhor que os pares do setor: '+pr.txt);else if(pr.lado==='neg')X.push('pior que os pares do setor: '+pr.txt);else N.push('em linha com os pares do setor: '+pr.txt)}}}catch(e){}
  try{empBoot();if(f.cnpj)empAlertas(f.cnpj,'emissor').forEach(a=>{if(a.nv<=2)X.push(a.tit.replace(/^emissor: /,'')+' ('+a.det+')')})}catch(e){}
  if(FT.neg){const n=FT.neg.p[code];if(n&&n[2]>=20)F.push('negocia com frequência no secundário ('+fx(n[0],0)+' negócios em 90 dias)');else if(n&&n[2]>=5)N.push('liquidez moderada no secundário');else X.push((n?'pouca liquidez':'nenhum negócio em 90 dias')+': sair antes do vencimento pode exigir desconto')}
  const H=FT.tx&&FT.tx[code];if(H&&H.length>=5){const dt=H[H.length-1][1]-H[0][1];if(dt>=0.5)X.push('a taxa subiu '+fx(dt,2)+' p.p. desde '+fdate(Date.parse(H[0][0]+"T00:00:00Z"))+': o risco percebido aumentou');else if(dt<=-0.5)F.push('a taxa caiu '+fx(-dt,2)+' p.p. desde '+fdate(Date.parse(H[0][0]+"T00:00:00Z"))+': o risco percebido diminuiu')}
  if(d.isento)F.push('incentivada: isenta de IR para pessoa física');if(d.dur>7)X.push('prazo médio longo ('+fx(d.dur,1)+' anos): o preço oscila muito com os juros');
  // o catálogo grava resgateAntecipado como verdadeiro/falso (antes era texto do SND): aceita os dois
  if(f.resgateAntecipado===true||(typeof f.resgateAntecipado==="string"&&/sim|permit|total|parcial/i.test(f.resgateAntecipado)&&!/n[aã]o/i.test(f.resgateAntecipado)))N.push('o emissor pode resgatar antes do vencimento');
  const nf=F.length,nx=X.length,ver=d.est?'Papel em estresse: só para quem conhece a fundo a situação do emissor.':nx===0&&nf>=3?'Conjunto favorável: paga bem pelo risco e não há ponto de atenção nos dados disponíveis.':nf>nx+1?'Mais pontos a favor do que contra.':nx>nf+1?'Mais pontos de atenção do que a favor: o prêmio precisa compensar.':'Equilibrado: a decisão depende do peso que você dá a cada ponto.';
  return {F,X,N,ver,saude,nf,nx}}
function prTitulo(P,code){
  if(!P||P.type!=="DEB")return "";code=String(code||"").toUpperCase();if(!CRB.L){crbCarrega();return ""}
  const L=cbCredNota(),d=L&&L.find(o=>o.cod===code);if(!d)return "";const f=P.ficha||{},{F,X,N,ver}=prAvalia(d,f,code);
  const falta=N.filter(x=>/não informada|sem rating|ainda não coletado/.test(x)).length,li=(A,c,s)=>A.map(x=>'<li style="margin:3px 0"><b style="color:'+c+'">'+s+'</b> '+x.charAt(0).toUpperCase()+x.slice(1)+'</li>').join("");
  const item=esc(JSON.stringify({t:"s",k:"cr:"+code,rf:d.rf,x:d.tx,isento:d.isento?1:0,n:(code+" · "+String(d.nome||"").slice(0,40)),tipo:"Debênture"}));
  return '<div class="label" style="margin-top:12px">Parecer WF do título</div><div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:6px 0"><b style="font-size:1.7rem;line-height:1;color:'+cbNotaCor(d.est?0:d.nota)+'">'+(d.est?'estresse':d.nota+'<small style="font-size:.85rem;color:var(--muted)">/100</small>')+'</b><p style="margin:0;flex:1;min-width:200px"><b>'+ver+'</b></p></div>'
    +'<ul style="margin:0;padding-left:4px;list-style:none;line-height:1.45">'+li(F,"var(--gain)","+")+li(X,"var(--loss)","−")+li(N,"var(--muted)","•")+'</ul>'
    +(falta?'<p class="sub" style="font-size:.82rem;margin:6px 0 0"><b>Informação incompleta:</b> '+falta+' de 3 dados do emissor (garantia, rating, balanço) não estão disponíveis. O parecer se apoia mais no preço do que nos fundamentos.</p>':'')
    +'<p style="margin:8px 0 0"><button type="button" class="btn sec" data-wsim=\''+item+'\'>E se eu incluir na carteira?</button></p>'}
