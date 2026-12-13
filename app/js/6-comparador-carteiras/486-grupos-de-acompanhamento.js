/* ---------- Grupos de acompanhamento (watchlists): listas nomeadas de fundos (kind "f") ou ativos de bolsa (kind "a")
   que o usuário acompanha (por cliente, por tese). Abrir um grupo carrega a lista no comparador correspondente.
   Ficam neste aparelho (localStorage "grupos") e entram na cópia criptografada de Ajustes (syncLocal/syncApply/
   syncMerge), como os favoritos. Cada grupo guarda até CMP_MAX itens. */
const GR={L:[]};
try{const g=JSON.parse(localStorage.getItem("grupos")||"[]");if(Array.isArray(g))GR.L=g.filter(x=>x&&x.id&&(x.kind==="f"||x.kind==="a")&&Array.isArray(x.l)).slice(0,100)}catch(e){}
function grSave(){try{localStorage.setItem("grupos",JSON.stringify(GR.L))}catch(e){}if(typeof syncMark==="function")setTimeout(syncMark,0)}
function grDoKind(kind){return GR.L.filter(g=>g.kind===kind)}
function grCria(kind,nome,lista){const g={id:"g"+Date.now().toString(36)+Math.random().toString(36).slice(2,5),nome:String(nome||"").slice(0,50),kind,l:(lista||[]).filter(x=>typeof x==="string").slice(0,CMP_MAX)};GR.L.unshift(g);grSave();return g}
function grApaga(id){const i=GR.L.findIndex(g=>g.id===id);if(i<0)return;GR.L.splice(i,1);if(typeof SYNC==="object"&&SYNC.del)SYNC.del["g|"+id]=1;grSave()}
/* abre um grupo: carrega a lista dele no comparador do seu tipo e, se já estamos na tela, re-renderiza */
function grAbre(id){const g=GR.L.find(x=>x.id===id);if(!g)return;const L=g.l.slice(0,CMP_MAX);
  if(g.kind==="f"){FN.cmp=L;fnSave();if(activeMod==="fc")cmpRender("f")}
  else{AT.cmp=L;atSave();if(activeMod==="ac")cmpRender("a")}}
/* um item está em quais grupos deste tipo (para o menu de adicionar, fase seguinte) */
function grDoItem(kind,chave){return GR.L.filter(g=>g.kind===kind&&g.l.includes(chave))}
function grToggleItem(id,chave){const g=GR.L.find(x=>x.id===id);if(!g)return;const i=g.l.indexOf(chave);if(i>=0)g.l.splice(i,1);else{if(g.l.length>=CMP_MAX){if(typeof alertLite==="function")alertLite("Um grupo guarda até "+CMP_MAX+" itens.");return}g.l.push(chave)}grSave()}
function grHtml(kind){const L=grDoKind(kind),noun=kind==="f"?"fundos":"ativos";
  return '<details class="nota" style="margin:8px 0"><summary>Grupos de acompanhamento ('+L.length+')</summary>'
    +'<p class="sub" style="font-size:.8rem;margin:6px 0">Listas que você acompanha (por cliente, por tese). Abrir um grupo carrega os '+noun+' aqui no comparador. Ficam neste aparelho e na cópia criptografada (Ajustes), como os favoritos.</p>'
    +(L.length?'<div class="fnchips">'+L.map(g=>'<span class="fnchip"><button type="button" class="link" data-grabre="'+g.id+'">'+esc(g.nome)+' ('+g.l.length+')</button> <button type="button" class="fnx" data-grapaga="'+g.id+'" aria-label="Apagar grupo">×</button></span>').join("")+'</div>':'<p class="sub" style="font-size:.8rem">Nenhum grupo salvo ainda.</p>')
    +'<div class="debq" style="margin-top:8px"><div class="field"><label for="grNome_'+kind+'">Salvar a seleção atual como grupo</label><input id="grNome_'+kind+'" maxlength="50" placeholder="ex.: Cliente X — renda fixa" autocomplete="off"></div><button type="button" class="btn sec" data-grsalva="'+kind+'">Salvar grupo</button></div>'
    +'</details>'}
/* menu "adicionar a grupo", chamado do ranking e da página de um fundo/ativo (data-gradd="kind|chave", data-graddn=nome) */
let GR_MENU=null;
function grMenuAbre(kind,chave,nome){GR_MENU={kind,chave,nome:String(nome||chave).slice(0,60)};grMenuRender()}
function grMenuFecha(){const el=$("grPop");if(el)el.remove();GR_MENU=null}
function grMenuRender(){const old=$("grPop");if(old)old.remove();if(!GR_MENU)return;const L=grDoKind(GR_MENU.kind),ch=GR_MENU.chave;
  const chips=L.length?L.map(g=>{const on=g.l.includes(ch);return '<button type="button" class="fnchip" data-grtog="'+g.id+'" style="cursor:pointer'+(on?';font-weight:700':'')+'">'+(on?'✓ ':'+ ')+esc(g.nome)+' ('+g.l.length+')</button>'}).join(""):'<p class="sub" style="font-size:.82rem;margin:0">Nenhum grupo ainda. Crie o primeiro abaixo.</p>';
  const html='<div id="grPop" style="position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,.45);display:flex;align-items:center;justify-content:center;padding:16px"><div class="panel" role="dialog" style="max-width:380px;width:100%;max-height:80vh;overflow:auto"><div class="label">Adicionar a grupo</div><p class="sub" style="font-size:.82rem;margin:4px 0 10px">'+esc(GR_MENU.nome)+'</p><div class="fnchips">'+chips+'</div><div class="debq" style="margin-top:10px"><div class="field"><label for="grPopNome">Novo grupo</label><input id="grPopNome" maxlength="50" placeholder="ex.: Cliente X" autocomplete="off"></div><button type="button" class="btn sec" data-grnovo="1">Criar e adicionar</button></div><div style="margin-top:10px"><button type="button" class="link" data-grpopfecha="1">Fechar</button></div></div></div>';
  document.body.insertAdjacentHTML("beforeend",html)}
document.addEventListener("click",e=>{const g=s=>e.target.closest&&e.target.closest(s);let x;
  if((x=g("[data-grabre]"))){grAbre(x.dataset.grabre);return}
  if((x=g("[data-grapaga]"))){grApaga(x.dataset.grapaga);const k=activeMod==="fc"?"f":activeMod==="ac"?"a":null;if(k)cmpRender(k);return}
  if((x=g("[data-grsalva]"))){const kind=x.dataset.grsalva,inp=$("grNome_"+kind),nome=(inp&&inp.value.trim())||("Grupo "+(grDoKind(kind).length+1)),lista=(kind==="f"?FN.cmp:AT.cmp).slice(0,CMP_MAX);
    if(!lista.length){if(typeof alertLite==="function")alertLite("Adicione itens ao comparador antes de salvar o grupo.");return}
    grCria(kind,nome,lista);if(activeMod==="fc"||activeMod==="ac")cmpRender(kind);return}
  if((x=g("[data-gradd]"))){const p=x.dataset.gradd.split("|");grMenuAbre(p[0],p.slice(1).join("|"),x.dataset.graddn);return}
  if((x=g("[data-grtog]"))){if(GR_MENU)grToggleItem(x.dataset.grtog,GR_MENU.chave);grMenuRender();return}
  if((x=g("[data-grnovo]"))){if(GR_MENU){const inp=$("grPopNome"),nome=(inp&&inp.value.trim())||("Grupo "+(grDoKind(GR_MENU.kind).length+1));grCria(GR_MENU.kind,nome,[GR_MENU.chave]);grMenuRender()}return}
  if((x=g("[data-grpopfecha]"))){grMenuFecha();return}
  if($("grPop")&&e.target&&e.target.id==="grPop"){grMenuFecha();return}
});
