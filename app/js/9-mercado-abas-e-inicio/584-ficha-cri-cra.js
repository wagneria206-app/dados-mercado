/* ---------- Ficha de CRI/CRA: estrutura e garantias (informe mensal da CVM), devedor do lastro (termo de
   securitização) e, quando o devedor é companhia aberta, a saúde financeira dele pela base de emissores.
   Abre num overlay a partir do código no buscador de crédito. */
const CCF = {cvm: null, dev: null, load: null, nomeIdx: null, id: null};
function ccfBoot() {
  if (CCF.cvm || CCF.load) return;
  if (typeof emBoot === "function") emBoot();
  CCF.load = Promise.all([roboGet("cri_cra_cvm.json").catch(() => null), roboGet("cri_cra_devedores.json").catch(() => null)])
    .then(([a, b]) => {CCF.cvm = (a && a.certificados) || {}; CCF.dev = (b && b.devedores) || {}; CCF.load = null; if (CCF.id) ccfRender();})
    .catch(() => {CCF.cvm = CCF.cvm || {}; CCF.dev = CCF.dev || {}; CCF.load = null; if (CCF.id) ccfRender();});
}
function ccfCnpj(c) {c = String(c || "").replace(/\D/g, ""); return c.length === 14 ? c.replace(/(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})/, "$1.$2.$3/$4-$5") : (c || "");}
// índice nome-normalizado -> cnpj, da base de emissores (para cruzar o devedor quando o termo não traz o CNPJ)
function ccfEmIdx() {
  if (CCF.nomeIdx) return CCF.nomeIdx;
  if (typeof EM === "undefined" || !EM.d || !EM.d.e) return null;
  const m = {}; for (const cnpj in EM.d.e) {const n = fnNorm(EM.d.e[cnpj].n || ""); if (n && !m[n]) m[n] = cnpj;} CCF.nomeIdx = m; return m;
}
function ccfAchaEmissor(nome, cnpj) {
  if (typeof EM === "undefined" || !EM.d || !EM.d.e) return null;
  if (cnpj && EM.d.e[cnpj]) return cnpj;
  const idx = ccfEmIdx(); if (!idx) return null;
  const nn = fnNorm(nome || ""); if (nn.length < 4) return null;
  if (idx[nn]) return idx[nn];
  for (const k in idx) if ((k.startsWith(nn) || nn.startsWith(k)) && Math.abs(k.length - nn.length) <= 10) return idx[k];
  return null;
}
function ccfHtml(cod) {
  if (CCF.load) return '<p class="sub">Carregando…</p>';
  const c = (CCF.cvm && CCF.cvm[cod]) || {}, d = (CCF.dev && CCF.dev[cod]) || {};
  const row = (a, b) => b ? '<div class="row"><dt>' + a + '</dt><dd>' + b + '</dd></div>' : '';
  if (!c.tipo && !c.lastro && !d.nome) return '<p class="sub" style="margin:8px 0">Ainda sem estrutura ou devedor para este papel. O robô preenche conforme lê os informes da CVM e os termos de securitização.</p>';
  let h = '';
  const prod = [
    row("Tipo de lastro", esc([c.lastro, c.detalheLastro].filter(Boolean).join(" · "))),
    row("Segmento", esc(c.segmento || c.cadeia || "")),
    row("Rating", c.agenciaRating ? esc(c.agenciaRating) + (c.dataRating ? ' <small style="color:var(--muted)">(' + esc(c.dataRating) + ')</small>' : '') : ''),
    row("Sobrecolateralização", /n[ãa]o se aplica/i.test(c.sobrecolateral || "") ? '' : esc(c.sobrecolateral || "")),
    row("Retenção de risco", esc(c.retencaoRisco || "")),
    row("Revolvência", esc(c.revolvencia || "")),
    row("Situação", esc(c.situacao || "")),
    row("Securitizadora", esc(nomeCx(c.securitizadora || ""))),
    row("Agente fiduciário", esc(nomeCx(c.agenteFiduciario || ""))),
  ].filter(Boolean).join("");
  if (prod) h += '<div class="label">Estrutura e garantias</div><dl class="pcdl">' + prod + '</dl>';
  if (c.outrasCaract) h += '<p class="sub" style="font-size:.82rem;margin:2px 0 0">' + esc(c.outrasCaract) + '</p>';

  h += '<div class="label" style="margin-top:12px">Devedor do lastro</div>';
  if (d.nome || d.cnpj) {
    h += '<p style="margin:4px 0"><b>' + esc(nomeCx(d.nome) || ccfCnpj(d.cnpj) || "—") + '</b>' + (d.cnpj ? ' <small style="color:var(--muted)">' + ccfCnpj(d.cnpj) + '</small>' : '') + '</p>';
    const ec = ccfAchaEmissor(d.nome, d.cnpj), e = ec && EM.d.e[ec], cc = e && (typeof emCalc === "function" ? emCalc(e) : null);
    if (cc) h += '<p style="margin:4px 0"><b style="color:' + EM_COR[cc.nivel] + '">' + EM_NV[cc.nivel] + '</b> · dívida líq./EBITDA ' + (cc.lev != null ? fx(cc.lev, 1) + 'x' : '—') + ' · cobertura de juros ' + (cc.cob != null ? fx(cc.cob, 1) + 'x' : '—') + ' · liquidez corrente ' + (cc.liq != null ? fx(cc.liq, 2) : '—') + (cc.alerta && cc.alerta.length ? '<br><small class="warn">' + esc(cc.alerta.join(", ")) + '</small>' : '') + '</p><p class="sub" style="font-size:.8rem">Balanço de ' + (cc.base ? fdate(Date.parse(cc.base + "T00:00:00Z")) : '—') + ' na CVM. Histórico em Mercado › Crédito › Saúde dos emissores.</p>';
    else h += '<p class="sub" style="font-size:.82rem">' + (d.cnpj || ccfAchaEmissor(d.nome, "") ? 'Devedor sem balanço na CVM (companhia fechada ou ainda não coletada).' : 'Devedor lido do termo; sem balanço público para cruzar automaticamente.') + '</p>';
  } else {
    h += '<p class="sub" style="font-size:.82rem;margin:4px 0">Ainda não extraído — lastro pulverizado (muitos devedores), termo escaneado, ou ainda na fila do robô.</p>';
  }
  h += '<p class="sub" style="font-size:.76rem;margin-top:10px">Estrutura e rating: informe mensal da CVM. Devedor: leitura automática do termo de securitização (Fundos.NET) — confirme no termo para decisões de investimento.</p>';
  return h;
}
function ccfRender() {
  const p = $("ccfBody"); if (p) p.innerHTML = ccfHtml(CCF.id);
}
function ccfAbre(cod) {
  CCF.id = String(cod || "");
  let o = $("ccfPop");
  if (!o) {
    o = document.createElement("div"); o.id = "ccfPop";
    o.setAttribute("style", "position:fixed;inset:0;z-index:9998;background:rgba(0,0,0,.5);display:flex;align-items:flex-start;justify-content:center;padding:16px;overflow:auto");
    o.innerHTML = '<div class="panel" style="max-width:560px;width:100%;margin:40px auto"><div style="display:flex;justify-content:space-between;align-items:center;gap:8px"><h3 style="margin:0">Ficha do papel · <span id="ccfCod"></span></h3><button type="button" class="btn sec" data-ccffecha="1" aria-label="Fechar">✕</button></div><div id="ccfBody" style="margin-top:8px"></div></div>';
    document.body.appendChild(o);
  }
  const cc = $("ccfCod"); if (cc) cc.textContent = CCF.id;
  ccfBoot(); ccfRender();
}
function ccfFecha() {const o = $("ccfPop"); if (o) o.remove(); CCF.id = null;}
document.addEventListener("click", e => {
  const a = e.target.closest && e.target.closest("[data-ccfabre]");
  if (a) {ccfAbre(a.dataset.ccfabre); return;}
  if (e.target.closest && e.target.closest("[data-ccffecha]")) {ccfFecha(); return;}
  const pop = $("ccfPop"); if (pop && e.target === pop) ccfFecha();
});
document.addEventListener("keydown", e => {if (e.key === "Escape" && $("ccfPop")) ccfFecha();});
