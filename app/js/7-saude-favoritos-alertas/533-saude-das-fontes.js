/* ---------- Mercado › Resumo: saúde das fontes (robô "Saúde das fontes", ramo saude) ---------- */
const SD={d:null,load:null,err:false};
function sdLoad(){if(SD.d||SD.load||SD.err)return;SD.load=fetch(DADOS_RAIZ+"saude/saude.json",{cache:"no-cache"}).then(r=>r.ok?r.json():Promise.reject()).then(j=>{SD.d=j;SD.load=null;try{fonteAviso(activeMod)}catch(e){}try{sdIcone()}catch(e){}}).catch(()=>{SD.err=true;SD.load=null})}
function sdFaixa(dias,hoje){const out=[],t0=Date.parse((hoje||new Date().toISOString().slice(0,10))+"T00:00:00Z");
  for(let k=29;k>=0;k--){const d=new Date(t0-k*DAY).toISOString().slice(0,10),v=dias&&dias[d];out.push('<i class="'+(v==="ok"?"ok":v==="falha"?"fa":v==="parcial"?"pa":"")+'" title="'+fdate(Date.parse(d+"T00:00:00Z"))+': '+(v==="ok"?"funcionou":v==="falha"?"falhou":v==="parcial"?"falhou e depois funcionou":"sem registro")+'"></i>')}
  return '<span class="sdfaixa" aria-label="últimos 30 dias">'+out.join("")+'</span>'}
const sdQuando=s=>{if(!s)return "—";const t=Date.parse(s);return isFinite(t)?new Date(t).toLocaleString("pt-BR",{dateStyle:"short",timeStyle:"short"}):"—"};
function saudeHtml(){
  const D=SD.d;const R=D.robos||[],F=D.fontes||[],ruins=F.filter(f=>!f.ok),rFal=R.filter(r=>r.ultimo&&!r.ultimo.ok);
  const pa=sdParado();
  let h='<h3>Saúde das fontes</h3>'+(pa?'<p class="sub"><b class="neg">Atenção:</b> '+sdParadoTxt(pa)+'. A situação abaixo é a da última atualização.</p>':'')+'<p class="sub">'+(ruins.length||rFal.length?'<b class="neg">Atenção:</b> '+[rFal.length?rFal.length+' robô'+(rFal.length>1?'s':'')+' com a última execução falhando':'',ruins.length?ruins.length+' fonte'+(ruins.length>1?'s':'')+' com problema':''].filter(Boolean).join(' e ')+'. O app continua mostrando os últimos dados válidos.':'<b class="pos">Tudo funcionando.</b> Todos os robôs rodaram e todas as fontes responderam na última leitura.')+' Cada quadradinho é um dia (verde: funcionou; vermelho: falhou; amarelo: falhou e depois funcionou). A conferência cruzada compara fontes diferentes que precisam contar a mesma história (por exemplo, o Ibovespa e o BOVA11), para pegar dado errado, e não só dado ausente.</p>';
  h+='<div class="tablewrap" style="max-height:none"><table class="ctab"><thead><tr><th style="text-align:left">Robô</th><th>Última execução</th><th class="c-ph">Últimos 30 dias</th><th class="c-sm">Execuções sem falha</th></tr></thead><tbody>'
    +R.map(r=>'<tr><td style="text-align:left">'+esc(r.nome)+'</td><td>'+(r.ultimo?'<span class="fnq '+(r.ultimo.ok?'fnq1':'fnq4')+'">'+(r.ultimo.ok?'ok':'falhou')+'</span> '+sdQuando(r.ultimo.em):'—')+'</td><td class="c-ph">'+sdFaixa(r.dias,D.hoje)+'</td><td class="c-sm">'+(r.n?fx(r.ok/r.n*100,0)+'% <small>('+r.ok+' de '+r.n+')</small>':'—')+'</td></tr>').join("")+'</tbody></table></div>';
  const G={};F.forEach(f=>{(G[f.grupo]=G[f.grupo]||[]).push(f)});
  h+='<details style="margin-top:10px"'+(ruins.length?' open':'')+'><summary>Fontes de dados ('+F.length+(ruins.length?', '+ruins.length+' com problema':', todas em dia')+')</summary><div class="tablewrap" style="max-height:none;margin-top:6px"><table class="ctab"><thead><tr><th style="text-align:left">Fonte</th><th>Situação</th><th class="c-sm">Última leitura</th><th class="c-ph">Últimos 30 dias</th></tr></thead><tbody>'
    +Object.keys(G).map(g=>'<tr><td colspan="4" style="text-align:left"><b>'+esc(g)+'</b></td></tr>'+G[g].map(f=>'<tr><td style="text-align:left">'+esc(f.nome)+(f.erro?'<small style="display:block;color:var(--loss)">'+esc(f.erro)+'</small>':f.detalhe?'<small style="display:block;color:var(--muted)">'+esc(f.detalhe)+'</small>':'')+'</td><td><span class="fnq '+(f.ok?'fnq1':'fnq4')+'">'+(f.ok?'em dia':/sem leitura/.test(f.erro||"")?'atrasada':'com problema')+'</span></td><td class="c-sm">'+sdQuando(f.em)+'</td><td class="c-ph">'+sdFaixa(f.dias,D.hoje)+'</td></tr>').join("")).join("")
    +'</tbody></table></div></details><p class="sub" style="font-size:.8rem">Painel atualizado em '+sdQuando(D.ts)+', a cada 3 horas. Quando um robô falha, ou uma fonte passa 2 dias com problema, um aviso é aberto no GitHub (chega por e-mail e no app do GitHub) e fecha sozinho quando tudo volta ao normal. As telas que usam uma fonte com problema mostram um aviso no topo. O histórico das fontes começou a ser registrado em 31/10/2026.</p>';
  return h;
}
/* aviso na própria tela quando uma fonte que ela usa está com problema ou atrasada */
const SD_TELA={rs:["bcb_cdi_selic","bcb_dolar_ptax","anbima_curva_juros","b3_futuros","indices","x_ibov","x_dolar","x_cdi"],ec:["focus","br","x_focus"],mu:["us","fed","dxy","brent","indices","cm"],
  ju:["anbima_curva_juros","anbima_curva_hist","b3_futuros","anbima_titulos_publicos","bcb_cdi_selic"],tx:["tesouro_direto","tesouro_direto_site","anbima_titulos_publicos"],cr:["anbima_debentures","anbima_cri_cra","credito_spreads","cvm_ofertas"],
  in:["ibge_ipca","bcb_ibge_inflacao","anbima_curva_juros"],ix:["anbima_ima"],fx:["bcb_dolar_ptax","b3_futuros","dolar_fundamentos","x_dolar"],
  fa:["fundos"],fr:["fundos"],fc:["fundos"],fg:["fundos"],aa:["ativos","x_ibov"],ar:["ativos"],ac:["ativos"],ag:["ativos"],au:["indices","screener","empresas","x_spx"],
  sp:["fundos","ativos","bcb_cdi_selic"],pub:["anbima_titulos_publicos","tesouro_direto_site","bcb_cdi_selic","ibge_ipca"],pc:["anbima_debentures","anbima_cri_cra","snd_catalogo_debentures"],bank:["bcb_cdi_selic","anbima_curva_juros"],fund:["fundos","bcb_cdi_selic"],sc:["anbima_titulos_publicos","anbima_curva_juros"],sim:["tesouro_direto_site","anbima_curva_juros"]};
/* servidor parado: o painel de saúde é refeito a cada 3 horas; sem atualização há mais de 9 horas, nada está sendo coletado */
const SD_PARADO_H=9;
function sdParado(){const D=SD.d;if(!D||!D.ts)return null;const t=Date.parse(D.ts);if(!isFinite(t))return null;const h=(Date.now()-t)/3600000;return h>SD_PARADO_H?{h,t}:null}
function sdParadoTxt(p){return 'Os dados não são atualizados desde <b>'+sdQuando(new Date(p.t).toISOString())+'</b> ('+(p.h>=48?fx(p.h/24,0)+' dias':fx(p.h,0)+' horas')+'): o servidor de coleta pode estar desligado ou sem internet'}
function fonteAviso(m){const el=$("fonteAviso");if(!el)return;sdLoad();const D=SD.d;
  const pa=sdParado();if(pa){el.innerHTML='<b>Atenção:</b> '+sdParadoTxt(pa)+'. A tela mostra os últimos dados válidos. <button type="button" class="link" data-saude="1">Ver a saúde das fontes ›</button>';el.hidden=false;return}
  if(!D||!SD_TELA[m]){el.hidden=true;return}
  const L=(D.fontes||[]).filter(f=>SD_TELA[m].includes(f.id)&&!f.ok);if(!L.length){el.hidden=true;return}
  el.innerHTML='<b>Atenção:</b> '+L.map(f=>esc(f.nome)+' <small>('+esc(String(f.erro||"com problema").slice(0,90))+')</small>').join("; ")+'. A tela mostra os últimos dados válidos. <button type="button" class="link" data-saude="1">Ver a saúde das fontes ›</button>';el.hidden=false}
// o atalho [data-saude] abre a janela de saúde: 534-saude-no-cabecalho.js
