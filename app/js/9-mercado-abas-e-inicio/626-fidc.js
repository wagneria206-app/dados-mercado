/* ---------- FIDC: fundos de investimento em direitos creditórios (CVM, informe mensal)
   A terceira perna do crédito privado, ao lado de debêntures e CRI/CRA. Mostra, por fundo, o patrimônio,
   o tamanho da carteira de direitos creditórios e a qualidade do crédito: inadimplência e provisão (PDD)
   sobre a carteira. Fonte: CVM, Informe Mensal de FIDC (formato por classe de cotas), lido pelo robô
   (data/fidc.json). Como um fundo pode ter mais de uma classe, os valores são somados por CNPJ. */
const FIDCS={d:null,load:null,err:null,f:{txt:"",qual:""}};
function fidcCnpj(c){c=String(c||"").padStart(14,"0");return c.slice(0,2)+"."+c.slice(2,5)+"."+c.slice(5,8)+"/"+c.slice(8,12)+"-"+c.slice(12)}
function fidcMediana(L){if(!L.length)return null;const s=L.slice().sort((a,b)=>a-b),m=s.length>>1;return s.length%2?s[m]:(s[m-1]+s[m])/2}
function fidcCarrega(){if(FIDCS.d||FIDCS.load)return;
  FIDCS.load=roboGet("fidc.json").then(j=>{FIDCS.d=j&&j.fundos?j:{fundos:{}};FIDCS.load=null;if(activeMod==="cr"&&$("fidcBox"))fidcTabela()})
    .catch(e=>{FIDCS.err=e;FIDCS.load=null;if(activeMod==="cr"&&$("fidcBox"))fidcTabela()})}
function fidcHtml(){fidcCarrega();if(FIDCS.d)setTimeout(fidcTabela,0);
  return '<span class="label">FIDC: fundos de crédito (CVM)</span><p class="sub" style="margin-top:4px">A terceira forma de investir em crédito privado, além de debêntures e CRI/CRA. Os números vêm do informe mensal que cada FIDC entrega à CVM: o tamanho (patrimônio), a carteira de direitos creditórios (os recebíveis) e a qualidade do crédito — inadimplência e provisão (PDD) sobre essa carteira.</p><div id="fidcBox"><p class="sub">Carregando os FIDCs da CVM…</p></div>'}
function fidcTabela(){const box=$("fidcBox");if(!box)return;
  if(!FIDCS.d){box.innerHTML=FIDCS.err?'<p class="sub">Os FIDCs aparecem aqui depois da próxima coleta mensal do robô.</p>':'<p class="sub">Carregando os FIDCs da CVM…</p>';return}
  const F=Object.values(FIDCS.d.fundos||{}),f=FIDCS.f,t=fnNorm(f.txt).split(/\s+/).filter(Boolean);
  const comp=FIDCS.d.competencia,compTxt=comp&&comp.length===6?comp.slice(4)+"/"+comp.slice(0,4):"";
  const L=F.filter(o=>t.every(w=>fnNorm((o.nome||"")+" "+o.cnpj).includes(w))&&(!f.qual||o.inad!=null)).sort((a,b)=>(b.pl||0)-(a.pl||0));
  const mi=fidcMediana(F.filter(o=>o.inad!=null).map(o=>o.inad));
  if(!$("fidcT")){
    box.innerHTML='<div class="fnfilt" style="margin-top:6px"><div class="field"><label for="fidcTxt">Nome ou CNPJ</label><input id="fidcTxt" data-fidctxt="1" value="'+esc(f.txt)+'" autocomplete="off" placeholder="ex.: agro, consignado, recebíveis"></div><div class="field"><label for="fidcQual">Mostrar</label><select id="fidcQual" data-fidcf="qual"><option value="">Todos os FIDCs</option><option value="1"'+(f.qual==="1"?" selected":"")+'>Só com inadimplência informada</option></select></div></div><div id="fidcT"></div>';
  }
  let h='<p class="sub" style="margin:8px 0 4px">'+fx(F.length,0)+' FIDCs'+(compTxt?' · informe de '+compTxt:'')+(mi!=null?' · inadimplência mediana '+fx(mi,1)+'%':'')+(L.length!==F.length?' · '+fx(L.length,0)+' no filtro':'')+(L.length>300?' (os 300 maiores abaixo)':'')+'.</p>';
  h+='<div class="tablewrap" style="max-height:none"><table class="ctab ordenavel"><thead><tr><th style="text-align:left">FIDC</th><th style="text-align:left">Estrutura</th><th>Patrimônio</th><th>Direitos creditórios</th><th>Inadimplência</th><th>Provisão (PDD)</th></tr></thead><tbody>'
    +L.slice(0,300).map(o=>{
      const inadC=o.inad!=null?(o.inad>=10?' class="warn"':o.inad>=5?' class="c-ph"':''):'';
      const estr=o.uni===true?'Classe única':o.uni===false?'Multiclasse':'—';
      return '<tr><td style="text-align:left" class="tw">'+esc(nomeCx(o.nome||"—")).slice(0,54)+'<small style="display:block;color:var(--muted)">'+fidcCnpj(o.cnpj)+'</small></td>'
        +'<td style="text-align:left"><small title="'+(o.uni===false?"Em geral com cotas sênior e subordinadas, que dão proteção à sênior":o.uni===true?"Uma única classe de cotas, sem subordinação":"")+'">'+estr+'</small></td>'
        +'<td data-ordem="'+(o.pl||0)+'">'+(o.pl?fnMoney(o.pl):'—')+'</td>'
        +'<td data-ordem="'+(o.dc||0)+'">'+(o.dc?fnMoney(o.dc):'—')+'</td>'
        +'<td data-ordem="'+(o.inad==null?-1:o.inad)+'"'+inadC+'>'+(o.inad!=null?fx(o.inad,1)+'%':'—')+'</td>'
        +'<td data-ordem="'+(o.pddPct==null?-1:o.pddPct)+'">'+(o.pddPct!=null?fx(o.pddPct,1)+'%':'—')+'</td></tr>'}).join("")
    +'</tbody></table></div>';
  h+='<p class="sub" style="font-size:.8rem;margin-top:6px">Fonte: CVM, Informe Mensal de FIDC, atualizado pelo robô uma vez por mês. Inadimplência e provisão (PDD) como percentual da carteira de direitos creditórios. Valores somados entre as classes do mesmo fundo. Estrutura: classe única (uma só classe de cotas) × multiclasse (em geral com cotas sênior e subordinadas, em que a subordinada absorve as primeiras perdas e protege a sênior). Inadimplência alta sinaliza mais risco — confira o regulamento e o relatório da gestora antes de investir. A cota de um FIDC em geral é destinada a investidores qualificados ou profissionais.</p>';
  $("fidcT").innerHTML=h}
document.addEventListener("change",e=>{const t=e.target;if(!t||!t.dataset||!t.dataset.fidcf)return;FIDCS.f[t.dataset.fidcf]=t.value;fidcTabela()});
let FIDC_T=0;document.addEventListener("input",e=>{const t=e.target;if(!t||!t.dataset||!t.dataset.fidctxt)return;FIDCS.f.txt=t.value;clearTimeout(FIDC_T);FIDC_T=setTimeout(fidcTabela,200)});
