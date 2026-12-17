"""Saúde das fontes: junta, a cada poucas horas, a situação de cada robô e de cada fonte de dados.

Lê:
  - as execuções dos robôs no GitHub Actions (últimos 35 dias);
  - o estado que cada robô publica no seu ramo (site/data/status.json, ativos/estado.json,
    fundos/estado.json, eua/estado.json e macro/macro.json).
Guarda o histórico diário (60 dias) no ramo "saude", em saude.json, que o app mostra em Mercado › Resumo.

Uso: python scripts/saude.py SAIDA   (precisa de GITHUB_TOKEN e GITHUB_REPOSITORY e dos ramos de dados já buscados)
"""
import calendar
import datetime as dt
import json
import os
import re
import subprocess
import sys

import requests

REPO = os.environ.get("GITHUB_REPOSITORY", "wagneria206-app/dados-mercado")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
AGORA = dt.datetime.now(dt.timezone.utc)
HOJE = (AGORA - dt.timedelta(hours=3)).date().isoformat()  # dia em Brasília
DIAS_HIST = 60

ROBOS = [("atualizar.yml", "Mercado (taxas, curvas, dólar, inflação, crédito)"),
         ("intradiario.yml", "Tesouro Direto ao longo do dia"),
         ("fundos.yml", "Fundos de investimento (CVM)"),
         ("ativos.yml", "Bolsa (B3 e CVM)"),
         ("eua.yml", "Bolsa americana (SEC, Cboe, Nasdaq)"),
         ("macro.yml", "Economia (Focus, IBGE, BLS, Fed)"),
         ("checagem.yml", "Checagem automática do app")]

NOMES = {"cvm_ofertas": "CVM · ofertas públicas (Resolução 160)", "anbima_projecoes": "ANBIMA · projeções de IPCA e IGP-M", "anbima_cri_cra": "ANBIMA · CRI e CRA", "anbima_curva_hist": "ANBIMA · histórico das curvas", "anbima_curva_juros": "ANBIMA · curva de juros",
         "anbima_debentures": "ANBIMA · debêntures", "anbima_ima": "ANBIMA · índices IMA", "anbima_titulos_publicos": "ANBIMA · títulos públicos",
         "b3_futuros": "B3 · DI e dólar futuros", "bcb_cdi_selic": "Banco Central · CDI e Selic", "bcb_dolar_ptax": "Banco Central · dólar PTAX",
         "bcb_fluxo_estrangeiro": "Banco Central · capital estrangeiro", "bcb_ibge_inflacao": "Banco Central e IBGE · inflação detalhada",
         "credito_spreads": "Spreads de crédito (cálculo)", "cvm_catalogo_fundos": "CVM · catálogo de fundos", "cvm_cri_cra": "CVM · CRI e CRA",
         "dolar_fundamentos": "Dólar justo (BCB, BLS, Fed)", "fundosnet_termos": "B3 Fundos.NET · termos de emissão",
         "fundosnet_textos": "B3 Fundos.NET · documentos", "ibge_ipca": "IBGE · IPCA", "snd_catalogo_debentures": "SND · catálogo de debêntures",
         "tesouro_direto": "Tesouro Transparente · histórico", "tesouro_direto_site": "Tesouro Direto · preços do dia",
         "indices": "Cboe, Nasdaq e Tesouro dos EUA · índices e juros", "screener": "Nasdaq · cotações do dia", "sec_tickers": "SEC · lista de empresas",
         "empresas": "SEC · balanços das empresas", "focus": "Banco Central · Boletim Focus", "br": "IBGE e Banco Central · atividade, fiscal e crédito",
         "cm": "Tesouro Transparente · juros de prazo constante", "us": "BLS · inflação e emprego nos EUA", "fed": "Fed · projeções",
         "dxy": "Fed · índice do dólar", "brent": "EIA · petróleo Brent",
         "ativos": "B3 e CVM · cotações, proventos e balanços", "fundos": "CVM · cotas, cadastro e carteiras dos fundos"}
LIMITE_H = 60  # (antigo) sem nova leitura há mais que isso (horas) = atrasada
# atraso da EXECUÇÃO medido em dias úteis (fim de semana e feriado não contam): até quantos dias úteis sem o robô rodar é normal
TOLERANCIA_DU = {"Mercado": 1, "Bolsa": 1, "Fundos": 1, "Bolsa americana": 2, "Economia": 2, "Bancos": 8, "Emissores": 8}   # bancos e emissores rodam semanalmente (domingo)
# frescor do DADO (não da execução): até quantos dias úteis o dado pode ficar sem AVANÇAR antes de acender alerta.
# Um robô pode rodar todo dia e mesmo assim publicar sempre o mesmo dado velho (a fonte não divulgou nada novo); isto pega isso.
_DADO_DIARIO = {"bcb_cdi_selic", "bcb_dolar_ptax", "anbima_curva_juros", "anbima_curva_hist", "b3_futuros",
                "tesouro_direto", "tesouro_direto_site", "anbima_debentures", "anbima_titulos_publicos", "anbima_ima"}
_DADO_TOL = {"fundos": 8, "ativos": 4, "bancos": 70, "focus": 6}


def tol_dado(fid):
    if fid in _DADO_TOL:
        return _DADO_TOL[fid]
    if fid in _DADO_DIARIO:
        return 4
    return 40   # mensais e desconhecidas: só acusa dado claramente morto, para não gerar alarme falso


def pascoa(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mes = (h + l_ - 7 * m + 114) // 31
    return dt.date(y, mes, (h + l_ - 7 * m + 114) % 31 + 1)


def feriado(d):
    """Feriados nacionais com expediente fechado no Banco Central (fixos, Carnaval, Paixão e Corpus Christi)."""
    if (d.month, d.day) in ((1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 25)):
        return True
    p = pascoa(d.year)
    return d in (p - dt.timedelta(days=48), p - dt.timedelta(days=47), p - dt.timedelta(days=2), p + dt.timedelta(days=60))


def dias_uteis(a, b):
    """Dias úteis depois de a até b (inclusive), sem fins de semana e feriados nacionais."""
    n, d = 0, a
    while d < b:
        d += dt.timedelta(days=1)
        if d.weekday() < 5 and not feriado(d):
            n += 1
    return n


def focus_esperado(agora_brt):
    """Data da pesquisa Focus que já deveria estar no app: a sexta-feira cuja divulgação (8h25 do primeiro dia útil
    seguinte) mais a coleta do robô (9h20, com folga até 10h30) já passou."""
    sexta = agora_brt.date() - dt.timedelta(days=(agora_brt.weekday() - 4) % 7)
    while True:
        pub = sexta + dt.timedelta(days=1)
        while pub.weekday() >= 5 or feriado(pub):
            pub += dt.timedelta(days=1)
        if agora_brt >= dt.datetime.combine(pub, dt.time(10, 30), tzinfo=agora_brt.tzinfo):
            return sexta
        sexta -= dt.timedelta(days=7)


def show(ref, caminho):
    try:
        return json.loads(subprocess.run(["git", "show", f"origin/{ref}:{caminho}"], capture_output=True, check=True).stdout)
    except Exception:  # noqa: BLE001
        return None


def erro_de_verdade(v):
    if not isinstance(v, str):
        return False
    if re.fullmatch(r"(?i)\s*sem dados ainda\s*", v):
        return False   # trimestre ainda não publicado (bancos/emissores) — é estado pendente normal, não falha
    return bool(re.search(r"(?i)erro|error|http|timeout|timed out|falh|exception|refused|recus|sem dados|não", v))


def fontes():
    out = []
    st = show("site", "data/status.json") or {}
    for k, v in (st.get("fontes") or {}).items():
        out.append({"id": k, "grupo": "Mercado", "ok": bool(v.get("ok")), "em": v.get("em"), "data": v.get("data"),
                    "erro": (v.get("erro") or v.get("motivo") or "")[:200] if not v.get("ok") else ""})
    for ref, arq, grupo, chave_ts in (("ativos", "estado.json", "Bolsa", "geradoEm"), ("fundos", "estado.json", "Fundos", "geradoEm"),
                                      ("bancos", "estado.json", "Bancos", "geradoEm"), ("emissores", "estado.json", "Emissores", "geradoEm")):
        e = show(ref, arq) or {}
        diag = {k: v for k, v in (e.get("diag") or {}).items() if erro_de_verdade(v)}
        ent = {"id": ref, "grupo": grupo, "ok": not diag, "em": e.get(chave_ts),
               "erro": "; ".join(f"{k}: {v}" for k, v in list(diag.items())[:3])[:300]}
        try:   # data do dado mais recente, para medir frescor (não só execução); defensivo: qualquer erro só pula a checagem
            if ref == "fundos":
                cal = (show("fundos", "cal.json") or {}).get("d") or []
                ent["data"] = cal[-1] if cal else None
            elif ref == "bancos":
                ds = e.get("datas") or []
                ent["data"] = max(ds) if ds else None
        except Exception:  # noqa: BLE001
            pass
        out.append(ent)
    e = show("eua", "estado.json") or {}
    diag = e.get("diag") or {}
    for k in ("indices", "screener", "sec_tickers", "empresas"):
        v = diag.get(k)
        if k == "empresas" and isinstance(v, dict):
            v = f"{len(v)} empresas com erro" if len(v) > 20 else ""
        out.append({"id": k, "grupo": "Bolsa americana", "ok": not v, "em": e.get("ts"), "erro": str(v or "")[:200]})
    m = show("macro", "macro.json") or {}
    diag = m.get("diag") or {}
    for k in ("focus", "br", "cm", "us", "fed", "dxy", "brent"):
        v = diag.get(k)
        out.append({"id": k, "grupo": "Economia", "ok": not v and bool(m.get(k)), "em": m.get("ts"), "erro": str(v or "")[:200]})
    for f in out:
        f["nome"] = NOMES.get(f["id"], f["id"])
        try:
            em = dt.datetime.fromisoformat(str(f["em"]).replace("Z", "+00:00"))
            if em.tzinfo is None:
                em = em.replace(tzinfo=dt.timezone.utc)
            horas = (AGORA - em).total_seconds() / 3600
        except Exception:  # noqa: BLE001
            horas = None
        du = dias_uteis(em.astimezone(dt.timezone(dt.timedelta(hours=-3))).date(), dt.date.fromisoformat(HOJE)) if horas is not None else None
        if f["ok"] and (du is None or (du > TOLERANCIA_DU.get(f["grupo"], 1) and horas > 30)):
            f["ok"] = False
            f["erro"] = "sem leitura nova " + (f"há {du} dias úteis" if du is not None else "registrada")
        try:   # frescor do próprio dado: o robô rodou, mas o dado parou de avançar? (defensivo: erro aqui só pula a checagem)
            dd = str(f.get("data") or "")[:10]
            if f["ok"] and len(dd) >= 7:
                data_d = dt.date.fromisoformat(dd if len(dd) == 10 else dd[:7] + "-28")
                hoje_d = dt.date.fromisoformat(HOJE)
                ddu = dias_uteis(data_d, hoje_d)
                if data_d < hoje_d and ddu > tol_dado(f["id"]):
                    f["ok"] = False
                    f["erro"] = f"dado parado em {data_d.strftime('%d/%m/%Y')} (há {ddu} dias úteis sem avançar)"
        except Exception:  # noqa: BLE001
            pass
    return out


MESES_FUT = "FGHJKMNQUVXZ"


def conferencias():
    """Conferência cruzada: fontes diferentes precisam contar a mesma história. Pega dado errado, não só ausente."""
    out = []

    def add(id_, nome, ok, detalhe):
        out.append({"id": id_, "grupo": "Conferência cruzada", "nome": nome, "ok": bool(ok), "em": AGORA.isoformat(timespec="seconds"),
                    "erro": "" if ok else detalhe, "detalhe": detalhe})
    idx = show("ativos", "idx.json") or {}
    C = {n: i for i, n in enumerate(idx.get("cols", []))}
    linha = {r[0]: r for r in idx.get("rows", [])}
    cal = (show("ativos", "cal.json") or {}).get("d") or []
    bench = (show("ativos", "bench.json") or {}).get("d") or {}
    # 1) Ibovespa (índice da B3) × BOVA11 (ETF que o replica): variação do dia
    try:
        ib = [v for v in bench.get("ibov", []) if v]
        d_ib = (ib[-1] / ib[-2] - 1) * 100
        d_bova = linha["BOVA11"][C["d1"]]
        dif = abs(d_ib - d_bova)
        add("x_ibov", "Ibovespa (B3) × BOVA11", dif <= 0.8, f"variação do dia: índice {d_ib:+.2f}%, ETF {d_bova:+.2f}% (diferença de {dif:.2f} ponto)")
    except Exception as e:  # noqa: BLE001
        add("x_ibov", "Ibovespa (B3) × BOVA11", False, f"não deu para conferir: {e}")
    # 2) Dólar PTAX (Banco Central) × 1º vencimento do dólar futuro (B3), no mesmo dia
    try:
        merc = show("site", "data/mercado.json") or {}
        fut = show("site", "data/dolar_futuro.json") or {}
        dia = merc["dolar"]["data"]
        ptax = float(merc["dolar"]["venda"])
        L = fut["dias"].get(dia) or fut["dias"][max(fut["dias"])]
        venc = lambda c: (2000 + int(c[1:3]), MESES_FUT.index(c[0]))  # noqa: E731
        # o 1º vencimento liquida pela PTAX do fim do mês (fica igual a ela); a conferência usa o 2º, que embute só o juro de ~1 mês
        segundo = sorted(L, key=lambda r: venc(r[0]))[1]
        dif = (float(segundo[1]) / ptax - 1) * 100
        add("x_dolar", "Dólar PTAX × dólar futuro (B3)", -0.5 <= dif <= 3, f"PTAX R$ {ptax:.4f} e vencimento {segundo[0]} R$ {float(segundo[1]):.4f}: diferença de {dif:+.2f}%")
    except Exception as e:  # noqa: BLE001
        add("x_dolar", "Dólar PTAX × dólar futuro (B3)", False, f"não deu para conferir: {e}")
    # 3) S&P 500 (Cboe) × dólar (PTAX) × IVVB11 (ETF do S&P 500 em reais): retorno de cerca de 1 mês
    try:
        I = show("eua", "indices.json") or {}
        dmap = dict(zip(I["d"], I["s"]["spx"]))
        # mesma janela que o robô da Bolsa usa no "1 mês" do IVVB11: da data do ETF até o mesmo dia do mês anterior
        dt_fim = linha["IVVB11"][C["data"]] if "data" in C else idx["dt"]
        f0 = dt.date.fromisoformat(dt_fim)
        a, m = (f0.year, f0.month - 1) if f0.month > 1 else (f0.year - 1, 12)
        dt_ini = dt.date(a, m, min(f0.day, calendar.monthrange(a, m)[1])).isoformat()
        em = lambda D, d: D[max(k for k in D if k <= d and D[k])]  # noqa: E731
        usd = {c: v for c, v in zip(cal, bench.get("usd", [])) if v}
        spx_r = em(dmap, dt_fim) / em(dmap, dt_ini) - 1
        usd_r = em(usd, dt_fim) / em(usd, dt_ini) - 1
        esperado = ((1 + spx_r) * (1 + usd_r) - 1) * 100
        r1m = linha["IVVB11"][C["r1m"]]
        dif = abs(esperado - r1m)
        add("x_spx", "S&P 500 × dólar × IVVB11", dif <= 3, f"1 mês: S&P 500 em reais {esperado:+.2f}%, IVVB11 {r1m:+.2f}% (diferença de {dif:.2f} ponto)")
    except Exception as e:  # noqa: BLE001
        add("x_spx", "S&P 500 × dólar × IVVB11", False, f"não deu para conferir: {e}")
    # 4) CDI × Selic (Banco Central): o CDI anda cerca de 0,10 ponto abaixo da Selic
    try:
        merc = show("site", "data/mercado.json") or {}
        c = merc["cdiDaily"]
        cdi = ((1 + c[max(c)] / 100) ** 252 - 1) * 100
        sel = float(merc["selicOver"])
        add("x_cdi", "CDI × Selic", abs(sel - cdi) <= 0.25, f"Selic {sel:.2f}% e CDI {cdi:.2f}% ao ano")
    except Exception as e:  # noqa: BLE001
        add("x_cdi", "CDI × Selic", False, f"não deu para conferir: {e}")
    # 5) Focus recente: o Banco Central publica às 8h25 do primeiro dia útil da semana (segunda, ou terça depois de feriado),
    #    com a pesquisa da sexta anterior; o robô de economia coleta às 9h20. Só é atraso depois desse horário.
    try:
        m = show("macro", "macro.json") or {}
        d = m["focus"]["selic"]["data"]
        esperado = focus_esperado(AGORA - dt.timedelta(hours=3))
        ok = d >= esperado.isoformat()
        add("x_focus", "Boletim Focus em dia", ok, f"última pesquisa de {d}" + ("" if ok else f"; esperada a de {esperado.isoformat()}"))
    except Exception as e:  # noqa: BLE001
        add("x_focus", "Boletim Focus em dia", False, f"não deu para conferir: {e}")
    return out


def auditoria():
    """Auditoria dos valores: cada número precisa estar numa faixa plausível e sem saltos sem explicação.
    Pega dado corrompido na fonte (vírgula no lugar errado, unidade trocada, série deslocada), não só ausente."""
    out = []

    def add(id_, nome, problemas, detalhe_ok):
        ok = not problemas
        det = detalhe_ok if ok else "; ".join(problemas[:8]) + (f" (e mais {len(problemas) - 8})" if len(problemas) > 8 else "")
        out.append({"id": id_, "grupo": "Auditoria dos valores", "nome": nome, "ok": ok, "em": AGORA.isoformat(timespec="seconds"),
                    "erro": "" if ok else det, "detalhe": det})

    def faixa(v, lo, hi):
        return v is not None and lo <= float(v) <= hi

    merc = show("site", "data/mercado.json") or {}
    # 1) juros, câmbio e inflação do dia dentro de faixas plausíveis
    try:
        P = []
        if not faixa(merc.get("selicOver"), 1, 40):
            P.append(f"Selic {merc.get('selicOver')}%")
        c = merc.get("cdiDaily") or {}
        for d in sorted(c)[-30:]:
            if not faixa(c[d], 0.003, 0.15):
                P.append(f"CDI diário de {d}: {c[d]}%")
        dol = (merc.get("dolar") or {})
        v, va = float(dol.get("venda") or 0), float((dol.get("anterior") or {}).get("venda") or 0)
        if not faixa(v, 2, 15):
            P.append(f"dólar PTAX R$ {v}")
        elif va and abs(v / va - 1) > 0.06:
            P.append(f"dólar PTAX variou {(v / va - 1) * 100:+.1f}% em um dia")
        for k, lo, hi in (("curvePre", 2, 40), ("curveIpca", -2, 20), ("inflacaoImplicita", -1, 20)):
            for du_, tx in merc.get(k) or []:
                if not faixa(tx, lo, hi):
                    P.append(f"{k} em {du_} dias úteis: {tx}%")
        add("a_juros", "Juros, CDI, dólar e curvas em faixas plausíveis", P, "Selic, CDI, PTAX e curvas pré, IPCA+ e implícita dentro das faixas")
    except Exception as e:  # noqa: BLE001
        add("a_juros", "Juros, CDI, dólar e curvas em faixas plausíveis", [f"não deu para conferir: {e}"], "")
    # 2) Tesouro Direto: taxas e preços coerentes
    try:
        P = []
        for r in (merc.get("td") or {}).get("ALL", []):
            tipo, venc, tx, pu = r[0], r[1], r[2], r[3]
            if tx is not None and not faixa(tx, -1, 30):
                P.append(f"{tipo} {venc}: taxa {tx}%")
            if pu is not None and not faixa(pu, 1, 1e6):
                P.append(f"{tipo} {venc}: preço R$ {pu}")
        add("a_td", "Tesouro Direto: taxas e preços", P, f"{len((merc.get('td') or {}).get('ALL', []))} títulos dentro das faixas")
    except Exception as e:  # noqa: BLE001
        add("a_td", "Tesouro Direto: taxas e preços", [f"não deu para conferir: {e}"], "")
    # 3) DI futuro: taxas plausíveis e sem salto grande de um dia para o outro no mesmo vencimento
    try:
        di = (show("site", "data/di_futuro.json") or {}).get("dias") or {}
        ks = sorted(di)
        P = []
        if ks:
            u = {r[0]: r[3] for r in di[ks[-1]]}
            a = {r[0]: r[3] for r in di[ks[-2]]} if len(ks) > 1 else {}
            jan = sorted((c, t) for c, t in u.items() if c.startswith("F") and t is not None)
            iguais = len(jan) - len({t for _, t in jan})
            if iguais >= 2:
                P.append(f"{iguais + 1} vencimentos de janeiro com a mesma taxa: provável erro de leitura da B3")
            for cod, tx in u.items():
                if tx is not None and not faixa(tx, 1, 40):
                    P.append(f"DI {cod}: {tx}%")
                elif tx is not None and a.get(cod) is not None and abs(tx - a[cod]) > 1.5:
                    P.append(f"DI {cod}: {a[cod]}% → {tx}% em um pregão")
        add("a_di", "DI futuro: taxas e variação do dia", P, f"{len(di.get(ks[-1], [])) if ks else 0} vencimentos de {ks[-1] if ks else '—'} sem salto acima de 1,5 ponto")
    except Exception as e:  # noqa: BLE001
        add("a_di", "DI futuro: taxas e variação do dia", [f"não deu para conferir: {e}"], "")
    # 4) indicadores mensais da economia em faixas históricas
    try:
        br = ((show("macro", "macro.json") or {}).get("br")) or {}
        P = []
        for k, lo, hi, nome in (("ipca", -2, 4, "IPCA do mês"), ("desemp", 2, 25, "desemprego"), ("dbgg", 30, 130, "dívida bruta (% do PIB)"),
                                ("inad", 0, 15, "inadimplência"), ("pib_aa", -15, 15, "PIB (variação anual)")):
            for d, v in (br.get(k) or [])[-6:]:
                if not faixa(v, lo, hi):
                    P.append(f"{nome} de {d}: {v}")
        add("a_macro", "Economia: IPCA, desemprego, dívida, crédito e PIB", P, "últimos 6 valores de cada série dentro das faixas históricas")
    except Exception as e:  # noqa: BLE001
        add("a_macro", "Economia: IPCA, desemprego, dívida, crédito e PIB", [f"não deu para conferir: {e}"], "")
    # 5) Bolsa: variação do dia extrema em ativo líquido (sem desdobramento registrado) e P/VP absurdo em FII
    try:
        idx = show("ativos", "idx.json") or {}
        C = {n: i for i, n in enumerate(idx.get("cols", []))}
        P, n, extremos = [], 0, 0
        for r in idx.get("rows", []):
            if r[C["tipo"]] == "Tesouro Direto" or (r[C["liq"]] or 0) < 1e6:
                continue
            n += 1
            d1 = r[C["d1"]]
            # Variação do dia só é sinal de ERRO quando tem tamanho de desdobramento não ajustado (>80%).
            # Entre 30% e 80% costuma ser volatilidade real de small cap (ex.: AZEV3) — não acusa sozinho;
            # só vira problema se MUITOS ativos saltarem no mesmo dia (cheira a erro de data/desdobramento sistêmico).
            if d1 is not None and abs(d1) > 80:
                P.append(f"{r[0]}: {d1:+.1f}% no dia")
            elif d1 is not None and abs(d1) > 30:
                extremos += 1
            if r[C["preco"]] is not None and not faixa(r[C["preco"]], 0.01, 1e6):
                P.append(f"{r[0]}: preço {r[C['preco']]}")
            if r[C["tipo"]] in ("FII", "Fiagro", "FI-Infra") and r[C["pvp"]] is not None and not faixa(r[C["pvp"]], 0.15, 4):
                P.append(f"{r[0]}: P/VP {r[C['pvp']]}")
            if r[C["tipo"]] in ("FII", "Fiagro", "FI-Infra") and r[C["dy"]] is not None and r[C["dy"]] > 40:   # ações podem ter dividendo extraordinário
                P.append(f"{r[0]}: rendimento de {r[C['dy']]:.0f}% em 12 meses")
        if extremos >= 5:
            P.append(f"{extremos} ativos líquidos com variação acima de 30% no dia (possível erro de data ou desdobramento)")
        add("a_bolsa", "Bolsa: preços, variação do dia, P/VP e rendimento", P, f"{n} ativos com liquidez acima de R$ 1 milhão por dia conferidos")
    except Exception as e:  # noqa: BLE001
        add("a_bolsa", "Bolsa: preços, variação do dia, P/VP e rendimento", [f"não deu para conferir: {e}"], "")
    # 6) Fundos: rentabilidade de 12 meses e patrimônio plausíveis nos fundos grandes
    try:
        idx = show("fundos", "idx.json") or {}
        C = {n: i for i, n in enumerate(idx.get("cols", []))}
        P, n = [], 0
        for r in idx.get("rows", []):
            if (r[C["pl"]] or 0) < 1e8:
                continue
            n += 1
            r12 = r[C["r12"]]
            if r12 is not None and not faixa(r12, -80, 300):
                P.append(f"{r[1][:40]}: {r12:+.0f}% em 12 meses")
        add("a_fundos", "Fundos: rentabilidade de 12 meses", P, f"{n} fundos com patrimônio acima de R$ 100 milhões conferidos")
    except Exception as e:  # noqa: BLE001
        add("a_fundos", "Fundos: rentabilidade de 12 meses", [f"não deu para conferir: {e}"], "")
    return out


def avisos(F, hist):
    """Abre um aviso no GitHub (que chega por e-mail e no app do GitHub) quando uma fonte passa 2 dias seguidos
    com problema, e fecha quando ela volta."""
    if not TOKEN:
        return
    h = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"}
    base = f"https://api.github.com/repos/{REPO}/issues"
    ontem = (dt.date.fromisoformat(HOJE) - dt.timedelta(days=1)).isoformat()
    try:
        abertos = {i["title"]: i["number"] for i in requests.get(base, params={"state": "open", "labels": "fonte-fora", "per_page": 100}, headers=h, timeout=60).json()}
    except Exception:  # noqa: BLE001
        return
    for f in F:
        tit = f"Fonte com problema: {f['nome']}"
        d = hist.get(f["id"], {})
        ruim = not f["ok"] and d.get(ontem) in ("falha", "parcial")
        if ruim and tit not in abertos:
            corpo = (f"A fonte **{f['nome']}** ({f['grupo']}) está com problema há pelo menos 2 dias.\n\nÚltima mensagem: {f.get('erro') or '—'}\n\n"
                     "O app continua mostrando os últimos dados válidos. Este aviso fecha sozinho quando a fonte voltar.")
            requests.post(base, headers=h, timeout=60, json={"title": tit, "body": corpo, "labels": ["fonte-fora"]})
        elif f["ok"] and tit in abertos:
            n = abertos[tit]
            requests.post(f"{base}/{n}/comments", headers=h, timeout=60, json={"body": f"Voltou a funcionar em {HOJE}."})
            requests.patch(f"{base}/{n}", headers=h, timeout=60, json={"state": "closed"})


NOMES_SERVIDOR = {"atualizar": "Mercado (taxas, curvas, dólar, inflação, crédito)", "rapido": "Tesouro Direto e mercado ao longo do dia",
                  "ativos": "Bolsa (B3 e CVM)", "fundos": "Fundos (CVM)", "eua": "Bolsa americana", "macro": "Economia",
                  "insiders": "Insiders (CVM)", "empresas": "Fatos relevantes e resultados trimestrais (CVM)", "bancos": "Bancos (IF.data)", "emissores": "Emissores de debêntures (CVM)",
                  "aluguel": "Aluguel de ações (B3)", "opcoes": "Opções (B3)", "saude": "Saúde das fontes"}


def execucoes_servidor(pasta):
    """Execuções no servidor próprio: uma linha por execução em execucoes.tsv (data UTC, robô, código de saída, segundos)."""
    p = os.path.join(pasta, "execucoes.tsv")
    if not os.path.exists(p):
        return []
    desde = (AGORA - dt.timedelta(days=35)).isoformat()
    por = {}
    with open(p, encoding="utf-8") as f:
        for L in f:
            x = L.rstrip("\n").split("\t")
            if len(x) < 3 or x[0] < desde[:19]:
                continue
            por.setdefault(x[1], []).append((x[0], x[2] == "0"))
    out = []
    for robo, L in sorted(por.items()):
        L.sort(reverse=True)
        dias = {}
        for em, ok in L:
            d = (dt.datetime.fromisoformat(em.replace("Z", "+00:00")) - dt.timedelta(hours=3)).date().isoformat()
            a = dias.setdefault(d, [0, 0])
            a[0 if ok else 1] += 1
        u_ok = next((em for em, ok in L if ok), None)
        u_fa = next((em for em, ok in L if not ok), None)
        out.append({"id": robo, "nome": NOMES_SERVIDOR.get(robo, robo), "n": len(L), "ok": sum(1 for _, ok in L if ok),
                    "ultimo": {"em": L[0][0], "ok": L[0][1], "url": ""}, "ultimo_ok": u_ok,
                    "ultima_falha": {"em": u_fa, "url": ""} if u_fa else None,
                    "dias": {d: ("ok" if a[1] == 0 else "falha" if a[0] == 0 else "parcial") for d, a in dias.items()}})
    return out


def execucoes():
    if os.environ.get("WF_LOGS"):
        return execucoes_servidor(os.environ["WF_LOGS"])
    if not TOKEN:
        return []
    h = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"}
    desde = (AGORA - dt.timedelta(days=35)).date().isoformat()
    out = []
    for wf, nome in ROBOS:
        runs, pg = [], 1
        while pg <= 5:
            r = requests.get(f"https://api.github.com/repos/{REPO}/actions/workflows/{wf}/runs",
                             params={"per_page": 100, "page": pg, "created": f">={desde}", "branch": "main"}, headers=h, timeout=60)
            if r.status_code != 200:
                break
            L = r.json().get("workflow_runs", [])
            runs += [x for x in L if x.get("event") in ("schedule", "workflow_dispatch", "push")]
            if len(L) < 100:
                break
            pg += 1
        dias = {}
        for x in runs:
            if x.get("status") != "completed":
                continue
            d = (dt.datetime.fromisoformat(x["created_at"].replace("Z", "+00:00")) - dt.timedelta(hours=3)).date().isoformat()
            c = x.get("conclusion")
            if c not in ("success", "failure", "timed_out", "startup_failure"):
                continue
            ok = c == "success"
            a = dias.get(d, [0, 0])
            a[0 if ok else 1] += 1
            dias[d] = a
        feitos = [x for x in runs if x.get("status") == "completed" and x.get("conclusion") in ("success", "failure", "timed_out", "startup_failure")]
        ult = feitos[0] if feitos else None
        ult_ok = next((x for x in feitos if x["conclusion"] == "success"), None)
        ult_fa = next((x for x in feitos if x["conclusion"] != "success"), None)
        n = len(feitos)
        out.append({"id": wf, "nome": nome, "n": n, "ok": sum(1 for x in feitos if x["conclusion"] == "success"),
                    "ultimo": {"em": ult["created_at"], "ok": ult["conclusion"] == "success", "url": ult["html_url"]} if ult else None,
                    "ultimo_ok": ult_ok["created_at"] if ult_ok else None,
                    "ultima_falha": {"em": ult_fa["created_at"], "url": ult_fa["html_url"]} if ult_fa else None,
                    "dias": {d: ("ok" if a[1] == 0 else "falha" if a[0] == 0 else "parcial") for d, a in dias.items()}})
    return out


def main(sai):
    os.makedirs(sai, exist_ok=True)
    velho = show("saude", "saude.json") or {}
    hist = velho.get("hist") or {}
    F = fontes() + conferencias() + auditoria()
    corte = (AGORA - dt.timedelta(days=DIAS_HIST)).date().isoformat()
    for f in F:
        h = hist.setdefault(f["id"], {})
        anterior = h.get(HOJE)
        # no mesmo dia, uma falha não é apagada por um sucesso posterior: vira "parcial"
        novo = "ok" if f["ok"] else "falha"
        h[HOJE] = novo if anterior in (None, novo) else "parcial"
        for d in [d for d in h if d < corte]:
            del h[d]
        f["dias"] = h
        f["falhas30"] = sum(1 for d, v in h.items() if v != "ok" and d >= (AGORA - dt.timedelta(days=30)).date().isoformat())
    try:
        avisos(F, hist)
    except Exception as e:  # noqa: BLE001
        print("avisos:", e)
    R = execucoes() or velho.get("robos") or []
    out = {"ts": AGORA.isoformat(timespec="seconds"), "hoje": HOJE, "robos": R, "fontes": F, "hist": hist,
           "fonte": "GitHub Actions (execuções dos robôs) e o estado publicado por cada robô"}
    with open(os.path.join(sai, "saude.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    ruins = [f["nome"] for f in F if not f["ok"]]
    print(f"{len(R)} robôs, {len(F)} fontes; com problema agora: {ruins or 'nenhuma'}")
    for f in F:   # o motivo fica no registro da execução, para a análise depois
        if not f["ok"]:
            print("  -", f["nome"], "→", f.get("erro") or f.get("detalhe") or "")


if __name__ == "__main__":
    main(sys.argv[1])
