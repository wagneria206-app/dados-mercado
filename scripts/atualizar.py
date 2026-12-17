#!/usr/bin/env python3
# VERSAO: 2026-10-27 (limpeza: só o que o app Mercado e Títulos usa)
"""
Robô de dados de mercado.

Busca dados públicos oficiais e grava arquivos JSON na pasta data/:
  data/mercado.json       retrato do dia, no mesmo formato que o app usa (market/current)
  data/td_historico.json  preços e taxas do Tesouro Direto dos últimos 90 dias úteis
  data/debentures.json    taxas indicativas ANBIMA de todas as debêntures
  data/catalogo_debentures.json  características e agenda de todas as debêntures (SND),
                          no formato de papel do app, com a taxa ANBIMA do dia
  data/fundos_catalogo.json todos os fundos da CVM (nome, tipo, cotas recentes)
  data/cri_cra_cvm.json   dados de todos os CRIs e CRAs do informe mensal da CVM (último mês)
  data/fidc.json          FIDCs do informe mensal da CVM: patrimônio, cotistas, inadimplência, provisão e subordinação
  data/termos/indice.json link do termo de securitização (Fundos.NET) de cada CRI e CRA
  data/cri_cra_anbima.json taxas indicativas e PU da ANBIMA de todos os CRIs e CRAs precificados
  data/cri_cra_cronogramas.json cronograma de pagamentos lido de cada termo de securitização
  data/fundos/XX.json, data/fundos_hist/ cotas dos fundos (dias recentes e fins de mês)
  data/dolar.json          dólar PTAX do Banco Central: fechamento diário desde 1995 e boletins do dia
  data/dolar_futuro.json   dólar futuro da B3: ajuste de cada vencimento do DOL, dia a dia (400 dias)
  data/dolar_fundamentos.json inflação dos EUA, dólar global, commodities, juros dos EUA e risco-país (mensal)
  data/di_futuro.json      juros futuros da B3: PU de ajuste de cada vencimento do DI1, dia a dia
  data/inflacao.json       meta da Selic, IPCA, núcleos, serviços, livres, monitorados, grupos e IPCA-15
  data/ima.json            índices IMA da ANBIMA e histórico do número-índice
  data/credito_hist.json   spread das debêntures DI+ e IPCA+ (mediana e quartis), dia a dia
  data/titulos_hist.json   taxas indicativas da ANBIMA dos títulos públicos, dia a dia
  data/curvas_hist.json    ETTJ da ANBIMA dia a dia (parâmetros), últimos 400 dias
  data/taxas_hist.json     60 dias de taxas ANBIMA (títulos públicos, debêntures, CRI/CRA)
  data/termos/textos.json  situação da extração de cada documento
  data/status.json        resultado de cada fonte (ok / erro) e horário
  data/diag/              amostras das respostas de cada fonte, para conferência

Cada fonte roda separada: se uma falhar, as outras continuam e o valor
anterior daquela fonte é mantido. O script termina com erro (código 1)
quando alguma fonte falha, para o GitHub avisar por e-mail.
"""
import csv
import glob
import datetime as dt
import io
import json
import os
import re
import sys
import time
import traceback
import unicodedata
import zipfile

import requests

csv.field_size_limit(2**31 - 1)   # arquivos da CVM com campos de texto muito longos (o padrão do Python é 128 KB)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cronograma  # noqa: E402
import devedor  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, "data")
BRT = dt.timezone(dt.timedelta(hours=-3))
AGORA = dt.datetime.now(BRT)
HOJE = AGORA.date()

S = requests.Session()
S.headers.update({
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept": "text/html,application/json,text/csv,text/plain,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
})

STATUS = {}
ANBIMA_DEB = {}          # taxas ANBIMA do dia, por código (preenchido por anbima_debentures)
ANBIMA_DEB_DATA = [None]
TD_TRANSPARENTE_FALHOU = [None]

URL_TD = ("https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3"
          "/resource/796d2059-14e9-44e3-80c9-2d9e30b405c1/download/PrecoTaxaTesouroDireto.csv")
URL_ANBIMA_PUB = "https://www.anbima.com.br/informacoes/merc-sec/arqs/ms{:%y%m%d}.txt"
URL_ANBIMA_DEB = "https://www.anbima.com.br/informacoes/merc-sec-debentures/arqs/db{:%y%m%d}.txt"
URL_SGS = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{}/dados?formato=json&dataInicial={}&dataFinal={}"
URL_SIDRA_IPCA = "https://apisidra.ibge.gov.br/values/t/1737/n1/all/v/2266/p/last%2024"
URL_CVM = "https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/inf_diario_fi_{}.zip"


# ---------------------------------------------------------------- utilidades

def diag(nome, url, r=None, erro=None):
    """Guarda uma amostra da resposta em data/diag/ para conferência."""
    try:
        os.makedirs(os.path.join(DADOS, "diag"), exist_ok=True)
        linhas = [f"url: {url}", f"em: {AGORA.isoformat(timespec='seconds')}"]
        if r is not None:
            linhas += [f"status: {r.status_code}", f"tipo: {r.headers.get('content-type', '')}",
                       f"bytes: {len(r.content)}", "", texto(r)[:6000]]
        if erro is not None:
            linhas += [f"erro: {erro}"]
        with open(os.path.join(DADOS, "diag", nome + ".txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(linhas))
    except Exception:  # noqa: BLE001
        pass


def baixar(url, tentativas=3, aceita_404=False, timeout=120, dados=None, headers=None):
    ultimo = None
    for i in range(tentativas):
        try:
            if dados is not None:
                r = S.post(url, data=dados, timeout=timeout, headers=headers)
            else:
                r = S.get(url, timeout=timeout, headers=headers)
            if r.status_code == 404 and aceita_404:
                return None
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            ultimo = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"falha ao baixar {url}: {ultimo}")


def texto(r):
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return r.content.decode(enc)
        except UnicodeDecodeError:
            continue
    return r.content.decode("latin-1", errors="replace")


def num(s):
    if s is None:
        return None
    s = str(s).strip()
    if s in ("", "-", "--", "N/D", "n/d"):
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def data_dmy(s):
    s = s.strip()
    try:
        return dt.datetime.strptime(s, "%d/%m/%Y").date().isoformat()
    except ValueError:
        return None


def data_ymd(s):
    s = s.strip()
    for f in ("%Y%m%d", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(s, f).date().isoformat()
        except ValueError:
            continue
    return None


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().lower()


def dias_recentes(n):
    """Dias corridos de hoje para trás, só segunda a sexta."""
    d = HOJE
    saida = []
    while len(saida) < n:
        if d.weekday() < 5:
            saida.append(d)
        d -= dt.timedelta(days=1)
    return saida


def ler_json(nome, padrao):
    caminho = os.path.join(DADOS, nome)
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return padrao


def hist_taxas(papeis, ref_padrao):
    """Guarda as taxas indicativas dos últimos 60 dias úteis por código (painel Mercado: variação em 5 e 30 dias)."""
    h = ler_json("taxas_hist.json", {})
    for cod, v in papeis.items():
        tx, d = v.get("taxa"), v.get("data") or ref_padrao
        if tx is None or not d:
            continue
        L = [x for x in h.get(cod, []) if x[0] != d] + [[d, tx]]
        h[cod] = sorted(L)[-60:]
    gravar_json("taxas_hist.json", h)


def _sem_carimbo(o):
    if isinstance(o, dict):
        return {k: _sem_carimbo(v) for k, v in o.items() if k not in ("geradoEm",)}
    return o


def gravar_json(nome, obj):
    caminho = os.path.join(DADOS, nome)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    try:
        with open(caminho, encoding="utf-8") as f:
            if _sem_carimbo(json.load(f)) == _sem_carimbo(obj):
                return          # conteúdo igual: não gera alteração no repositório
    except Exception:  # noqa: BLE001
        pass
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    os.replace(tmp, caminho)


FALHAS_TOLERADAS = 3   # falhas seguidas de uma fonte antes de o robô acusar falha (a fonte continua marcada com problema)
# Fontes secundárias: continuam vermelhas na Saúde das fontes (você vê que caíram), mas NÃO fazem o robô
# acusar falha (não disparam o alarme de serviço). Só entram aqui fontes que NÃO alimentam preço/taxa/curva
# e cuja origem é reconhecidamente instável. Decisões são tomadas sobre os números, então o padrão é sempre
# alarmar: só rebaixe uma fonte aqui quando a defasagem dela não afeta nenhuma conta de decisão.
#   snd_negocios: liquidez/negócios do secundário (SND/debentures.com.br, que cai com frequência).
FONTES_NAO_CRITICAS = {"snd_negocios"}
_ANTERIOR = None


def anterior(nome):
    """Situação da fonte na execução anterior (status.json publicado), para contar falhas seguidas."""
    global _ANTERIOR
    if _ANTERIOR is None:
        try:
            _ANTERIOR = (ler_json("status.json", {}) or {}).get("fontes") or {}
        except Exception:  # noqa: BLE001
            _ANTERIOR = {}
    return _ANTERIOR.get(nome) or {}


def fonte(nome):
    """Decorador: roda a fonte isolada e registra ok/erro em STATUS.
    Falha passageira (site fora do ar, resposta vazia, HTML no lugar do arquivo) ganha uma segunda tentativa depois de 45 s;
    se continuar falhando, a fonte fica marcada com problema e o app segue com o último dado válido. O robô só acusa falha
    quando a mesma fonte falha várias execuções seguidas (FALHAS_TOLERADAS), o que indica mudança de verdade na fonte."""
    def deco(func):
        def rodar(*a, **k):
            inicio = time.time()
            for tentativa in (1, 2):
                try:
                    info = func(*a, **k) or {}
                    STATUS[nome] = {"ok": True, "em": AGORA.isoformat(timespec="seconds"),
                                    "segundos": round(time.time() - inicio, 1), **info}
                    if tentativa > 1:
                        STATUS[nome]["segunda_tentativa"] = True
                    print(f"[ok]   {nome}: {info}")
                    return
                except Exception as e:  # noqa: BLE001
                    erro = e
                    traceback.print_exc()
                    if tentativa == 1 and time.time() - inicio < 240:
                        print(f"[aviso] {nome}: {e} — nova tentativa em 45 s")
                        time.sleep(45)
                        continue
                    break
            ant = anterior(nome)
            seguidas = (int(ant.get("seguidas") or 1) + 1) if ant and not ant.get("ok", True) else 1
            STATUS[nome] = {"ok": False, "em": AGORA.isoformat(timespec="seconds"), "erro": str(erro)[:500], "seguidas": seguidas}
            print(f"[ERRO] {nome} ({seguidas}ª falha seguida): {erro}")
        return rodar
    return deco


def falhas_graves():
    """Fontes que falharam várias execuções seguidas: só elas fazem o robô acusar falha.
    Fontes secundárias (FONTES_NAO_CRITICAS) ficam de fora: seguem marcadas na Saúde das fontes,
    mas não derrubam o robô."""
    return [k for k, v in STATUS.items()
            if k not in FONTES_NAO_CRITICAS
            and not v.get("ok", True) and int(v.get("seguidas") or 1) >= FALHAS_TOLERADAS]


# ---------------------------------------------------------------- Tesouro Direto

TD_TIPOS = {
    "tesouro selic": "LFT",
    "tesouro prefixado": "LTN",
    "tesouro prefixado com juros semestrais": "NTNF",
    "tesouro ipca+": "NTNBP",
    "tesouro ipca+ com juros semestrais": "NTNB",
    "tesouro renda+ aposentadoria extra": "RENDA",
    "tesouro educa+": "EDUCA",
    "tesouro igpm+ com juros semestrais": "IGPM",
}


def td_vencimento(tipo, venc):
    # O app identifica RendA+ e Educa+ pelo ano de início dos pagamentos (AAAA-01-15).
    if tipo == "RENDA":
        return f"{int(venc[:4]) - 19}-01-15"
    if tipo == "EDUCA":
        return f"{int(venc[:4]) - 4}-01-15"
    return venc


URLS_TD = [URL_TD, URL_TD.replace("PrecoTaxaTesouroDireto.csv", "precotaxatesourodireto.csv")]


@fonte("tesouro_direto")
def tesouro_direto(mercado):
    txt, ultimo = None, None
    for url in URLS_TD:
        try:
            r = baixar(url, timeout=300)
            t = texto(r)
            if t.lstrip()[:1] != "<" and ";" in t[:500]:
                txt = t
                break
            diag("tesouro_transparente", url, r)
            ultimo = "o site devolveu uma página em vez do arquivo CSV"
        except Exception as e:  # noqa: BLE001
            ultimo = str(e)
    if txt is None:
        TD_TRANSPARENTE_FALHOU[0] = ultimo
        return {"aviso": f"Tesouro Transparente indisponível ({ultimo}); usado o site do Tesouro Direto"}
    linhas = csv.reader(io.StringIO(txt), delimiter=";")
    cab = [norm(c) for c in next(linhas)]

    def col(*nomes):
        for n in nomes:
            if n in cab:
                return cab.index(n)
        raise RuntimeError(f"coluna não encontrada: {nomes} em {cab}")

    c_tipo = col("tipo titulo")
    c_venc = col("data vencimento")
    c_base = col("data base")
    c_tc = col("taxa compra manha")
    c_tv = col("taxa venda manha")
    c_pv = col("pu venda manha")

    por_dia = {}
    for L in linhas:
        if len(L) <= max(c_tipo, c_venc, c_base, c_tc, c_tv, c_pv):
            continue
        tipo = TD_TIPOS.get(norm(L[c_tipo]))
        venc = data_dmy(L[c_venc])
        base = data_dmy(L[c_base])
        if not tipo or not venc or not base:
            continue
        tv, pv, tc = num(L[c_tv]), num(L[c_pv]), num(L[c_tc])
        if tv is None:
            continue
        por_dia.setdefault(base, []).append(
            [tipo, td_vencimento(tipo, venc), tv, pv or 0, tc if tc else None])

    if not por_dia:
        raise RuntimeError("CSV do Tesouro veio sem linhas válidas")
    datas = sorted(por_dia)[-90:]
    ultima = datas[-1]
    mercado["td"] = {"source": "Tesouro Transparente (Tesouro Nacional)",
                     "date": ultima, "ALL": sorted(por_dia[ultima])}
    gravar_json("td_historico.json", {d: sorted(por_dia[d]) for d in datas})
    return {"data": ultima, "titulos": len(por_dia[ultima])}


# ---------------------------------------------------------------- ANBIMA: títulos públicos

ANBIMA_PUB = {"LTN": "LTN", "NTN-F": "NTNF", "NTN-B": "NTNB", "LFT": "LFT"}


def ler_arroba(txt):
    return [L.split("@") for L in txt.splitlines() if "@" in L]


@fonte("anbima_titulos_publicos")
def anbima_publicos(mercado):
    for dia in dias_recentes(8):
        r = baixar(URL_ANBIMA_PUB.format(dia), aceita_404=True)
        if r is None or len(r.content) < 500 or r.content.lstrip()[:1] == b"<":
            continue
        linhas = ler_arroba(texto(r))
        cab_i = next((i for i, L in enumerate(linhas) if norm(L[0]).startswith("titulo")), None)
        if cab_i is None:
            continue
        cab = [norm(c) for c in linhas[cab_i]]
        c_venc = next(i for i, c in enumerate(cab) if "vencimento" in c)
        c_tx = next(i for i, c in enumerate(cab) if "indicativ" in c and "interv" not in c)
        c_pu = cab.index("pu")
        saida = {k: [] for k in ANBIMA_PUB.values()}
        for L in linhas[cab_i + 1:]:
            k = ANBIMA_PUB.get(L[0].strip().upper())
            if not k or len(L) <= max(c_venc, c_tx, c_pu):
                continue
            venc, tx, pu = data_ymd(L[c_venc]), num(L[c_tx]), num(L[c_pu])
            if venc and tx is not None:
                saida[k].append([venc, tx, pu or 0])
        if not any(saida.values()):
            continue
        for k in saida:
            saida[k].sort()
        mercado["anbima"] = saida
        mercado["refDate"] = dia.isoformat()
        return {"data": dia.isoformat(), "titulos": sum(len(v) for v in saida.values())}
    raise RuntimeError("nenhum arquivo ANBIMA de títulos públicos nos últimos 8 dias úteis")


# ---------------------------------------------------------------- ANBIMA: debêntures

@fonte("anbima_debentures")
def anbima_debentures():
    for dia in dias_recentes(8):
        r = baixar(URL_ANBIMA_DEB.format(dia), aceita_404=True)
        if r is None or len(r.content) < 500 or r.content.lstrip()[:1] == b"<":
            continue
        linhas = ler_arroba(texto(r))
        papeis = {}
        cab = None
        for L in linhas:
            n = [norm(c) for c in L]
            if any(c.startswith("codigo") for c in n) and any("taxa indicativa" in c for c in n):
                cab = n
                continue
            if cab is None:
                continue
            codigo = L[0].strip().upper()
            if not re.fullmatch(r"[A-Z0-9]{4,14}", codigo):
                continue

            def campo(chave, excluir=None):
                for i, c in enumerate(cab):
                    if chave in c and (excluir is None or excluir not in c) and i < len(L):
                        return L[i].strip()
                return ""

            papeis[codigo] = {
                "nome": campo("nome"),
                "venc": data_ymd(campo("venc")) if campo("venc") else None,
                "indice": campo("indice"),
                "taxa": num(campo("taxa indicativa")),
                "pu": num(campo("pu", excluir="par")),
                "puPar": num(campo("pu par")),
                "duration": num(campo("duration")),
            }
        if papeis:
            ANBIMA_DEB.update(papeis)
            ANBIMA_DEB_DATA[0] = dia.isoformat()
            gravar_json("debentures.json", {"refDate": dia.isoformat(),
                                            "source": "ANBIMA – taxas indicativas de debêntures",
                                            "papers": papeis})
            hist_taxas(papeis, dia.isoformat())
            return {"data": dia.isoformat(), "papeis": len(papeis)}
    raise RuntimeError("nenhum arquivo ANBIMA de debêntures nos últimos 8 dias úteis")


# ---------------------------------------------------------------- Banco Central (SGS)

def sgs(serie, dias):
    """Série do SGS do Banco Central. Tenta o período por datas e, se a API falhar, os últimos N valores."""
    ini = (HOJE - dt.timedelta(days=dias)).strftime("%d/%m/%Y")
    fim = HOJE.strftime("%d/%m/%Y")
    n = max(30, int(dias * 0.75))
    urls = [URL_SGS.format(serie, ini, fim),
            f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{serie}/dados/ultimos/{min(n, 20)}?formato=json"]
    ultimo = None
    for tentativa in range(3):
        for url in urls:
            try:
                # O firewall do Banco Central recusa identificação de navegador vinda de servidores;
                # com a identificação simples de robô ele responde normalmente.
                r = requests.get(url, timeout=90, headers={"User-Agent": "robo-dados-mercado/1.0 (GitHub Actions)",
                                                           "Accept": "application/json"})
                corpo = r.content.strip()
                if r.status_code == 200 and corpo[:1] == b"[":
                    return [(data_dmy(x["data"]), num(x["valor"])) for x in r.json() if num(x["valor"]) is not None]
                diag(f"bcb_sgs_{serie}", url, r)
                ultimo = f"HTTP {r.status_code}, resposta não é JSON"
            except Exception as e:  # noqa: BLE001
                ultimo = str(e)
        time.sleep(10 * (tentativa + 1))
    raise RuntimeError(f"SGS {serie}: {ultimo}")


@fonte("bcb_cdi_selic")
def bcb(mercado):
    try:
        cdi = sgs(12, 180)          # CDI diário, % ao dia
        selic = sgs(1178, 30)       # Selic over anualizada, % a.a.
        selic_m = sgs(4390, 800)    # Selic acumulada no mês, %
    except Exception as e:  # noqa: BLE001
        # A API do Banco Central às vezes fica fora do ar. Se os dados guardados são recentes,
        # seguimos com eles e só avisamos; se estão velhos, é erro de verdade.
        ult = max((mercado.get("cdiDaily") or {"": 0}).keys())
        if ult and ult >= (HOJE - dt.timedelta(days=5)).isoformat():
            return {"aviso": f"API do Banco Central indisponível agora; mantidos os dados até {ult}", "detalhe": str(e)[:200]}
        raise
    if not cdi or not selic:
        raise RuntimeError("séries do Banco Central vieram vazias")
    mercado["cdiDaily"] = {d: v for d, v in cdi if d}
    mercado["selicOver"] = selic[-1][1]
    if selic_m:
        mercado["selicMonthly"] = {d[:4] + d[5:7]: v for d, v in selic_m if d}
    return {"cdi_ate": cdi[-1][0], "selic_over": selic[-1][1]}


# ---------------------------------------------------------------- IBGE (IPCA número-índice)

@fonte("ibge_ipca")
def ipca(mercado):
    try:
        r = baixar(URL_SIDRA_IPCA)
        dados = r.json()[1:]
    except Exception as e:  # noqa: BLE001
        # fonte reserva: variação mensal do IPCA no SGS do Banco Central (série 433), encadeada sobre o último número-índice
        base = dict(mercado.get("ipca") or {})
        if not base:
            raise
        ult = max(base)
        for d, v in sgs(433, 120):
            per = d[:4] + d[5:7]
            ant = f"{int(per[:4]) - (per[4:] == '01')}{12 if per[4:] == '01' else int(per[4:]) - 1:02d}"
            if per > ult and ant in base and v is not None:
                base[per] = round(base[ant] * (1 + v / 100), 2)
                ult = per
        mercado["ipca"] = base
        return {"ultimo_mes": max(base), "reserva": f"SIDRA fora do ar ({str(e)[:80]}); IPCA do SGS encadeado ao último número-índice"}
    saida = {}
    for x in dados:
        periodo = next((v for k, v in x.items() if k.endswith("C") and re.fullmatch(r"\d{6}", str(v))), None)
        val = num(x.get("V"))
        if periodo and val:
            saida[periodo] = val
    if not saida:
        raise RuntimeError("SIDRA sem valores de IPCA")
    mercado["ipca"] = saida
    return {"ultimo_mes": max(saida)}


# ---------------------------------------------------------------- CVM (cotas de fundos)

# ---------------------------------------------------------------- Tesouro Direto: site oficial (dados do dia)

URL_TD_JSON = "https://www.tesourodireto.com.br/json/br/com/b3/tesourodireto/service/api/treasurybondsinfo.json"
URL_TD_CSV_RESGATAR = "https://www.tesourodireto.com.br/documents/d/guest/rendimento-resgatar-csv?download=true"
URL_TD_CSV_INVESTIR = "https://www.tesourodireto.com.br/documents/d/guest/rendimento-investir-csv?download=true"


def td_tipo_por_nome(nome):
    n = norm(nome)
    if n.startswith("tesouro selic"):
        return "LFT"
    if n.startswith("tesouro prefixado com juros"):
        return "NTNF"
    if n.startswith("tesouro prefixado"):
        return "LTN"
    if n.startswith("tesouro ipca+ com juros"):
        return "NTNB"
    if n.startswith("tesouro ipca+"):
        return "NTNBP"
    if n.startswith("tesouro renda+") or n.startswith("tesouro renda"):
        return "RENDA"
    if n.startswith("tesouro educa"):
        return "EDUCA"
    return None


def td_do_json():
    r = baixar(URL_TD_JSON, tentativas=2, headers={"Referer": "https://www.tesourodireto.com.br/titulos/precos-e-taxas.htm"})
    diag("tesouro_direto_json", URL_TD_JSON, r)
    resp = r.json().get("response", {})
    data = (resp.get("TrsrBondMkt", {}).get("qtnDtTm") or "")[:10]
    linhas = []
    for item in resp.get("TrsrBdTradgList", []):
        b = item.get("TrsrBd", {})
        tipo = td_tipo_por_nome(b.get("nm", ""))
        venc = (b.get("mtrtyDt") or "")[:10]
        if not tipo or not venc:
            continue
        venda, pu, compra = b.get("anulRedRate"), b.get("untrRedVal"), b.get("anulInvstmtRate")
        if venda in (None, 0) and compra in (None, 0):
            continue
        linhas.append([tipo, td_vencimento(tipo, venc), venda if venda else compra, pu or 0, compra or None])
    return data, linhas


def td_dos_csv():
    """Planilhas de rentabilidade do site do Tesouro Direto (formato conferido pela amostra em data/diag)."""
    tabelas = {}
    for nome, url in (("resgatar", URL_TD_CSV_RESGATAR), ("investir", URL_TD_CSV_INVESTIR)):
        r = baixar(url, tentativas=2)
        diag("tesouro_direto_csv_" + nome, url, r)
        txt = texto(r)
        sep = ";" if txt.count(";") > txt.count(",") else ","
        linhas = list(csv.reader(io.StringIO(txt), delimiter=sep))
        # O site manda o cabeçalho com acentos quebrados ("T\ufffdtulo", "Pre\ufffdo"):
        # normaliza trocando o caractere inválido por "i"/"c" conforme a palavra.
        def ncab(c):
            c = norm(c.replace("\ufffd", "#"))
            return c.replace("t#tulo", "titulo").replace("pre#o", "preco").replace("unit#rio", "unitario").replace("#", "")
        cab_i = next((i for i, L in enumerate(linhas) if any("titulo" in ncab(c) for c in L)), None)
        if cab_i is None:
            raise RuntimeError(f"CSV {nome}: cabeçalho não encontrado")
        cab = [ncab(c) for c in linhas[cab_i]]
        c_nome = next(i for i, c in enumerate(cab) if "titulo" in c)
        c_taxa = next((i for i, c in enumerate(cab) if i != c_nome and ("rendimento" in c or "rentabilidade" in c or "taxa" in c)), None)
        c_pu = next((i for i, c in enumerate(cab) if "preco" in c or "pu" == c), None)
        c_venc = next((i for i, c in enumerate(cab) if "vencimento" in c), None)
        dados = {}
        for L in linhas[cab_i + 1:]:
            if len(L) <= c_nome:
                continue
            tipo = td_tipo_por_nome(L[c_nome])
            if not tipo:
                continue
            venc = None
            if c_venc is not None and c_venc < len(L):
                venc = data_dmy(L[c_venc]) or data_ymd(L[c_venc])
            if not venc:
                m = re.search(r"(20\d\d)", L[c_nome])
                venc = m and f"{m.group(1)}-01-01"
            taxa_txt = L[c_taxa] if c_taxa is not None and c_taxa < len(L) else ""
            m = re.search(r"(-?\d+[.,]\d+)\s*%?\s*$", taxa_txt.strip())
            taxa = num(m.group(1)) if m else num(taxa_txt)
            pu = num(re.sub(r"[^\d,.-]", "", L[c_pu])) if c_pu is not None and c_pu < len(L) else None
            if venc and taxa is not None:
                dados[(tipo, td_vencimento(tipo, venc))] = (taxa, pu)
        tabelas[nome] = dados
    linhas = []
    for chave, (taxa, pu) in tabelas.get("resgatar", {}).items():
        compra = tabelas.get("investir", {}).get(chave, (None, None))[0]
        linhas.append([chave[0], chave[1], taxa, pu or 0, compra])
    return HOJE.isoformat(), linhas


@fonte("tesouro_direto_site")
def tesouro_direto_site(mercado):
    """Tenta o site oficial do Tesouro Direto, que costuma estar no dia. Se falhar, vale o Tesouro Transparente."""
    erros = []
    for nome, func in (("json", td_do_json), ("csv", td_dos_csv)):
        try:
            data, linhas = func()
            if 1 <= len(linhas) < 10 and nome == "csv":
                # negociação suspensa (dias de volatilidade): o site publica só alguns títulos.
                # Atualiza os que vieram e marca os demais como suspensos, com a hora da última cotação.
                td = mercado.get("td") or {}
                velho = {(r[0], r[1]): r for r in td.get("ALL", [])}
                for r in linhas:
                    velho[(r[0], r[1])] = r
                tipos_ok = sorted({r[0] for r in linhas})
                tipos_todos = sorted({k[0] for k in velho})
                td["ALL"] = sorted(velho.values())
                ant = td.get("suspenso") if (td.get("suspenso") or {}).get("data") == HOJE.isoformat() else {}
                td["suspenso"] = {"desde": ant.get("desde") or AGORA.strftime("%H:%M"),
                                  "data": HOJE.isoformat(), "disponiveis": tipos_ok,
                                  "suspensos": [k for k in tipos_todos if k not in tipos_ok],
                                  "ultimaCompleta": td.get("ultimaCompleta") or td.get("coletadoEm")}
                td["date"] = data or HOJE.isoformat()
                mercado["td"] = td
                return {"via": "csv-parcial", "data": td["date"], "titulos": len(linhas),
                        "aviso": "Tesouro Direto com negociação suspensa para " + ", ".join(td["suspenso"]["suspensos"])}
            if len(linhas) >= 10:
                linhas.sort()
                mercado["td"] = {"source": "Tesouro Direto (site oficial)", "date": data or HOJE.isoformat(), "ALL": linhas,
                                 "ultimaCompleta": AGORA.isoformat(timespec="seconds")}
                hist = ler_json("td_historico.json", {})
                hist[mercado["td"]["date"]] = linhas
                gravar_json("td_historico.json", {d: hist[d] for d in sorted(hist)[-90:]})
                return {"via": nome, "data": mercado["td"]["date"], "titulos": len(linhas)}
            erros.append(f"{nome}: só {len(linhas)} títulos")
        except Exception as e:  # noqa: BLE001
            erros.append(f"{nome}: {str(e)[:200]}")
    if TD_TRANSPARENTE_FALHOU[0]:
        raise RuntimeError("nenhuma fonte do Tesouro Direto respondeu: " + "; ".join(erros))
    # Não é erro grave: o Tesouro Transparente já preencheu os dados.
    return {"aviso": "site do Tesouro Direto indisponível; mantidos os dados do Tesouro Transparente", "detalhe": erros}


# ---------------------------------------------------------------- ANBIMA: curva de juros (ETTJ)

URL_ETTJ = "https://www.anbima.com.br/informacoes/est-termo/CZ-down.asp"


@fonte("anbima_curva_juros")
def anbima_curva(mercado):
    for dia in dias_recentes(6):
        r = baixar(URL_ETTJ, dados={"Idioma": "PT", "Dt_Ref": dia.strftime("%d/%m/%Y"), "saida": "csv"})
        txt = texto(r)
        if dia == dias_recentes(1)[0] or "vertice" in norm(txt):
            diag("anbima_curva_juros", URL_ETTJ + " (POST " + dia.isoformat() + ")", r)
        curva_pre, curva_ipca, implicita = [], [], []
        for L in txt.splitlines():
            p = [c.strip() for c in L.split(";")]
            if len(p) < 3 or not re.fullmatch(r"[\d.]+", p[0]):
                continue
            du = int(p[0].replace(".", ""))
            ipca_r, pre_r = num(p[1]), num(p[2])
            if pre_r and 2 < pre_r < 40:
                curva_pre.append([du, pre_r])
            if ipca_r is not None and -5 < ipca_r < 20:
                curva_ipca.append([du, ipca_r])
            if len(p) > 3 and num(p[3]) is not None:
                implicita.append([du, num(p[3])])
        if len(curva_pre) >= 5:
            b = ettj_parametros(txt, dia)
            if b:
                h = ler_json("curvas_hist.json", {"fonte": "ANBIMA – ETTJ (parâmetros Nelson-Siegel-Svensson)", "dias": {}})
                h["dias"][dia.isoformat()] = b
                gravar_json("curvas_hist.json", h)
            mercado["curvePre"] = curva_pre
            mercado["curveIpca"] = curva_ipca
            mercado["inflacaoImplicita"] = implicita
            mercado["curveDate"] = dia.isoformat()
            return {"data": dia.isoformat(), "vertices": len(curva_pre)}
    raise RuntimeError("curva de juros ANBIMA não encontrada nos últimos 6 dias úteis")


def ettj_parametros(txt, dia=None):
    """Parâmetros da ETTJ (beta1..beta4, lambda1, lambda2) das curvas prefixada e IPCA, como a ANBIMA publica.
    Com dia, só aceita a resposta se a data de referência impressa no arquivo for esse dia."""
    out = {}
    if dia is not None:
        m = re.match(r"\s*(\d{2})/(\d{2})/(\d{4})", txt or "")
        if not m or dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1))) != dia:
            return None
    for L in txt.splitlines():
        p = [c.strip() for c in L.split(";")]
        nome = norm(p[0]) if p else ""
        if nome in ("prefixados", "ipca") and len(p) >= 7:
            try:
                v = [float(x.replace(",", ".")) for x in p[1:7]]
            except ValueError:
                continue
            out["pre" if nome == "prefixados" else "ipca"] = [round(x, 12) for x in v]
    return out if len(out) == 2 else None


@fonte("anbima_curva_hist")
def anbima_curva_hist():
    """
    Histórico diário da ETTJ (só os 12 parâmetros por dia; o app recalcula a curva com a fórmula da ANBIMA).
    Busca primeiro as datas que o app compara (1 dia, 1 semana, 1 mês e 1 ano atrás) e depois completa,
    aos poucos, todos os dias úteis dos últimos 400 dias. Feriado ou dia sem curva fica marcado como vazio.
    """
    h = ler_json("curvas_hist.json", {"fonte": "ANBIMA – ETTJ (parâmetros Nelson-Siegel-Svensson)", "dias": {}})
    dias = h.setdefault("dias", {})
    vazios = h.setdefault("vazios", {})

    def uteis_antes(d, n=6):
        out = []
        while len(out) < n:
            if d.weekday() < 5:
                out.append(d)
            d -= dt.timedelta(days=1)
        return out
    alvo = []
    for back in (1, 7, 30, 365):
        alvo += uteis_antes(HOJE - dt.timedelta(days=back))
    alvo += [HOJE - dt.timedelta(days=k) for k in range(1, 401)]
    vistos, fila = set(), []
    for d in alvo:
        k = d.isoformat()
        if d.weekday() >= 5 or k in vistos or k in dias or vazios.get(k, 0) >= 2:
            continue
        vistos.add(k)
        fila.append(d)
    limite, novos, sem = time.time() + 4 * 60, 0, 0
    for d in fila[:80]:
        if time.time() > limite:
            break
        k = d.isoformat()
        try:
            r = baixar(URL_ETTJ, dados={"Idioma": "PT", "Dt_Ref": d.strftime("%d/%m/%Y"), "saida": "csv"}, tentativas=2, timeout=60)
            b = ettj_parametros(texto(r), d)
        except Exception:  # noqa: BLE001
            b = None
        if b:
            dias[k] = b
            vazios.pop(k, None)
            novos += 1
        else:
            vazios[k] = vazios.get(k, 0) + 1
            sem += 1
    corte = (HOJE - dt.timedelta(days=420)).isoformat()
    h["dias"] = {k: v for k, v in sorted(dias.items()) if k >= corte}
    h["vazios"] = {k: v for k, v in sorted(vazios.items()) if k >= corte}
    gravar_json("curvas_hist.json", h)
    if fila and not h["dias"]:
        raise RuntimeError("a ANBIMA não devolveu nenhuma curva histórica")
    return {"dias": len(h["dias"]), "novos_agora": novos, "sem_curva_agora": sem,
            "mais_antigo": min(h["dias"]) if h["dias"] else None, "faltam": max(0, len(fila) - novos - sem)}



# ---------------------------------------------------------------- Banco Central: dólar (PTAX)

URL_PTAX = "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
UA_BCB = {"User-Agent": "robo-dados-mercado/1.0 (GitHub Actions)", "Accept": "application/json"}


def olinda(caminho):
    ultimo = None
    for tentativa in range(3):
        try:
            r = requests.get(URL_PTAX + caminho, timeout=120, headers=UA_BCB)
            if r.status_code == 200 and r.content.strip()[:1] == b"{":
                return r.json().get("value", [])
            diag("bcb_ptax", URL_PTAX + caminho, r)
            ultimo = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            ultimo = str(e)
        time.sleep(5 * (tentativa + 1))
    raise RuntimeError(f"PTAX: {ultimo}")


def ptax_boletins(dolar):
    """Boletins do dia (abertura, intermediários e fechamento); se hoje ainda não tem, o último dia útil."""
    for d in dias_recentes(5):
        L = olinda("CotacaoMoedaDia(moeda=@moeda,dataCotacao=@dataCotacao)?@moeda='USD'&@dataCotacao='"
                   + d.strftime("%m-%d-%Y") + "'&$format=json")
        if L:
            bol = [{"hora": x["dataHoraCotacao"][11:16], "tipo": x.get("tipoBoletim", ""),
                    "compra": x["cotacaoCompra"], "venda": x["cotacaoVenda"]} for x in L]
            dolar["boletins"] = {"data": d.isoformat(), "lista": bol}
            fech = [b for b in bol if norm(b["tipo"]).startswith("fech")]
            if fech:   # o fechamento do dia entra na série assim que sai
                ser = dict((r[0], r) for r in dolar.get("serie", []))
                ser[d.isoformat()] = [d.isoformat(), fech[-1]["compra"], fech[-1]["venda"]]
                dolar["serie"] = [ser[k] for k in sorted(ser)]
            return len(bol)
    return 0


def dolar_resumo(dolar):
    """Resumo pequeno para o mercado.json (barra do app): último fechamento, o anterior e o último boletim."""
    ser = dolar.get("serie") or []
    out = {}
    if ser:
        out = {"data": ser[-1][0], "compra": ser[-1][1], "venda": ser[-1][2]}
        if len(ser) > 1:
            out["anterior"] = {"data": ser[-2][0], "venda": ser[-2][2]}
    b = dolar.get("boletins") or {}
    if b.get("lista"):
        u = b["lista"][-1]
        out["boletim"] = {"data": b["data"], "hora": u["hora"], "tipo": u["tipo"], "compra": u["compra"], "venda": u["venda"]}
    return out


@fonte("bcb_dolar_ptax")
def bcb_dolar(mercado):
    """
    Dólar PTAX do Banco Central: série diária de fechamento (compra e venda) desde 1995 e os boletins do dia.
    Na primeira vez baixa tudo; depois, só os últimos 40 dias (o Banco Central pode corrigir dias recentes).
    """
    dolar = ler_json("dolar.json", {})
    ser = dict((r[0], r) for r in dolar.get("serie", []))
    ini = dt.date(1995, 1, 2) if len(ser) < 5000 else HOJE - dt.timedelta(days=40)
    reserva = None
    try:
        L = olinda("CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)?@dataInicial='"
                   + ini.strftime("%m-%d-%Y") + "'&@dataFinalCotacao='" + HOJE.strftime("%m-%d-%Y")
                   + "'&$format=json&$select=cotacaoCompra,cotacaoVenda,dataHoraCotacao")
        for x in L:
            d = x["dataHoraCotacao"][:10]
            if x.get("cotacaoVenda"):
                ser[d] = [d, x["cotacaoCompra"], x["cotacaoVenda"]]
    except Exception as e:  # noqa: BLE001
        # fonte reserva: as mesmas cotações PTAX publicadas no SGS do Banco Central (séries 1 = venda e 10813 = compra)
        if len(ser) < 5000:
            raise
        venda, compra = dict(sgs(1, 40)), dict(sgs(10813, 40))
        for d, v in venda.items():
            if d and v and compra.get(d):
                ser[d] = [d, compra[d], v]
        reserva = f"API PTAX fora do ar ({str(e)[:80]}); usada a série PTAX do SGS"
    if len(ser) < 5000:
        raise RuntimeError(f"PTAX: série incompleta ({len(ser)} dias)")
    dolar = {"fonte": "Banco Central do Brasil – PTAX (fechamento: média dos 4 boletins do dia)",
             "serie": [ser[k] for k in sorted(ser)], "boletins": dolar.get("boletins")}
    n = ptax_boletins(dolar)
    dolar["atualizadoEm"] = AGORA.isoformat(timespec="seconds")
    gravar_json("dolar.json", dolar)
    mercado["dolar"] = dolar_resumo(dolar)
    info = {"dias": len(dolar["serie"]), "ultimo": dolar["serie"][-1], "boletins_hoje": n}
    if reserva:
        info["reserva"] = reserva
    return info



# ---------------------------------------------------------------- B3: dólar futuro (preços de ajuste)

URL_B3_ARQ = "https://arquivos.b3.com.br/api/download"
HDR_B3 = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Accept": "application/json, text/plain, */*",
          "Referer": "https://arquivos.b3.com.br/"}
_B3S = None


def b3_sessao():
    """Sessão com os cookies do site de arquivos da B3 (sem eles a B3 costuma devolver uma página de erro)."""
    global _B3S
    if _B3S is None:
        _B3S = requests.Session()
        _B3S.headers.update(HDR_B3)
        try:
            _B3S.get("https://arquivos.b3.com.br/", timeout=(10, 30))
        except Exception:  # noqa: BLE001
            pass
    return _B3S


def b3_ajustes(dia, timeout=(10, 90), tentativas=2):
    """
    Preços de ajuste do dia pelo arquivo consolidado de negócios da B3 (TradeInformationConsolidatedFile):
    {"DOL": [[vencimento, ajuste R$/US$, None]], "DI1": [[vencimento, PU de ajuste, None, taxa de ajuste % a.a.]]}.
    Sem arquivo para a data (feriado ou fim de semana) devolve listas vazias.
    """
    sess, ultimo = b3_sessao(), None
    for t in range(tentativas):
        try:
            r = sess.get(URL_B3_ARQ + "/requestname", params={"fileName": "TradeInformationConsolidatedFile", "date": dia.isoformat()},
                         timeout=timeout)
            if "json" not in r.headers.get("Content-Type", "").lower():
                raise RuntimeError(f"resposta não JSON ({r.status_code})")
            url = (r.json() or {}).get("redirectUrl") or ""
            if "token=" not in url:
                return {"DOL": [], "DI1": []}          # não há arquivo para o dia
            r2 = sess.get(URL_B3_ARQ, params={"token": url.split("token=")[-1]}, timeout=timeout)
            c = r2.content or b""
            if b"TckrSymb" not in c[:3000]:
                raise RuntimeError(f"arquivo sem o cabeçalho esperado ({len(c)} bytes)")
            break
        except Exception as e:  # noqa: BLE001
            ultimo = e
            time.sleep(3 * (t + 1))
    else:
        raise RuntimeError(f"B3 {dia}: {ultimo}")
    linhas = c.decode("latin-1").splitlines()
    cab_i = next(k for k, L in enumerate(linhas[:5]) if "TckrSymb" in L)
    cab = [x.strip() for x in linhas[cab_i].split(";")]
    ix = {n: cab.index(n) for n in ("RptDt", "TckrSymb", "AdjstdQt", "AdjstdQtTax", "FinInstrmQty") if n in cab}
    out = {"DOL": [], "DI1": []}
    for L in linhas[cab_i + 1:]:
        p = L.split(";")
        if len(p) < len(cab) - 1:
            continue
        m = re.fullmatch(r"(DOL|DI1)([FGHJKMNQUVXZ]\d{2})", p[ix["TckrSymb"]].strip())
        if not m:
            continue
        if "RptDt" in ix and p[ix["RptDt"]][:10] not in (dia.isoformat(), dia.strftime("%d/%m/%Y")):
            continue
        aj = num(p[ix["AdjstdQt"]]) if "AdjstdQt" in ix else None
        if not aj:
            continue
        if m.group(1) == "DOL":
            out["DOL"].append([m.group(2), round(aj / 1000 if aj > 100 else aj, 6), None])
        else:
            tx = num(p[ix["AdjstdQtTax"]]) if "AdjstdQtTax" in ix else None
            out["DI1"].append([m.group(2), round(aj, 2), None, tx])
    return out


@fonte("b3_futuros")
def b3_futuros(max_novos=90, timeout=(10, 90), tentativas=2):
    """
    Dólar futuro (DOL) e juros futuros (DI1) da B3: preço de ajuste de todos os vencimentos, dia a dia (até 400 dias),
    pelo arquivo consolidado diário da B3.
    """
    arqs = {"DOL": "dolar_futuro.json", "DI1": "di_futuro.json"}
    fontes = {"DOL": "B3 – arquivo consolidado de negócios: preço de ajuste do DOL (R$ por US$)",
              "DI1": "B3 – arquivo consolidado de negócios: PU e taxa de ajuste do DI1 (valor de face R$ 100.000)"}
    H = {k: ler_json(a, {"fonte": fontes[k], "dias": {}, "vazios": {}}) for k, a in arqs.items()}
    for k, h in H.items():
        if "consolidado" not in h.get("fonte", ""):      # arquivos da página antiga da B3: recomeça
            h.update({"fonte": fontes[k], "dias": {}, "vazios": {}})
        h.setdefault("dias", {})
        h.setdefault("vazios", {})
    feito = lambda k: k in H["DOL"]["dias"] and k in H["DI1"]["dias"]
    vaz = H["DOL"]["vazios"]
    fila = [HOJE - dt.timedelta(days=k) for k in range(0, 401)]
    fila = [d for d in fila if d.weekday() < 5 and not feito(d.isoformat()) and vaz.get(d.isoformat(), 0) < 2]
    limite, novos, sem = time.time() + 3 * 60, 0, 0
    for d in fila[:max_novos]:
        if time.time() > limite:
            break
        k = d.isoformat()
        try:
            A = b3_ajustes(d, timeout=timeout, tentativas=tentativas)
        except Exception:  # noqa: BLE001
            A = {"DOL": [], "DI1": []}
        if A["DOL"] or A["DI1"]:
            for c in ("DOL", "DI1"):
                if A[c]:
                    H[c]["dias"][k] = A[c]
            vaz.pop(k, None)
            novos += 1
        else:
            vaz[k] = vaz.get(k, 0) + 1
            sem += 1
    corte = (HOJE - dt.timedelta(days=420)).isoformat()
    res = {"novos_agora": novos, "sem_dado_agora": sem}
    for c, h in H.items():
        dias = h["dias"]
        ks = sorted(dias)
        susp = 0
        for a, b in zip(ks, ks[1:]):
            pa = {x[0]: x[1] for x in dias[a]}
            tol = 0.0006 if c == "DOL" else 0.6
            ok = [abs(x[2] - pa[x[0]]) < tol for x in dias[b] if x[2] and x[0] in pa]
            if ok and not any(ok) and (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days <= 4:
                susp += 1
        h["dias"] = {k: v for k, v in sorted(dias.items()) if k >= corte}
        h["vazios"] = {k: v for k, v in sorted(vaz.items()) if k >= corte}
        h["atualizadoEm"] = AGORA.isoformat(timespec="seconds")
        gravar_json(arqs[c], h)
        res[c] = {"dias": len(h["dias"]), "ultimo": max(h["dias"]) if h["dias"] else None, "nao_batem": susp}
        if susp > 3:
            raise RuntimeError(f"{c}: {susp} dias não batem com o ajuste do dia anterior (a página pode ter ignorado a data)")
    if not H["DOL"]["dias"] and not H["DI1"]["dias"]:
        raise RuntimeError("a B3 não devolveu preços de ajuste")
    return res


# ---------------------------------------------------------------- Fundamentos do dólar (para o "dólar justo")

URL_FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
URL_IPEA = "http://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='{}')"
FRED_SERIES = {
    "cpi_eua": "CPIAUCNS",        # inflação ao consumidor dos EUA (CPI-U, sem ajuste sazonal), mensal
    "dolar_global": "DTWEXBGS",   # índice amplo do dólar contra 26 moedas (Federal Reserve), diário
    "commodities": "PALLFNFINDEXM",  # índice global de preços de commodities (FMI), mensal
    "juro_eua": "SOFR",           # juro overnight dos EUA (SOFR), diário
    "juro_real_eua_10a": "DFII10",   # juro real de 10 anos dos EUA (TIPS), diário
    "treasury_2a": "DGS2",        # Treasury de 2 anos, diário
    "treasury_10a": "DGS10",      # Treasury de 10 anos, diário
    "fed_funds": "DFF",           # juro efetivo do Fed (fed funds), diário
}


def fred(serie):
    r = baixar(URL_FRED.format(serie), tentativas=2, timeout=(10, 40))
    out = {}
    for L in texto(r).splitlines()[1:]:
        p = L.split(",")
        if len(p) == 2 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", p[0]):
            try:
                out[p[0]] = float(p[1])
            except ValueError:
                pass          # "." = sem valor no dia
    if len(out) < 20:
        diag("fred_" + serie, URL_FRED.format(serie), r)
        raise RuntimeError(f"FRED {serie}: resposta sem dados")
    return out


def mensal(d, como="media"):
    """Série diária -> mensal (média do mês ou último valor)."""
    g = {}
    for k in sorted(d):
        g.setdefault(k[:7], []).append(d[k])
    return {m: round(sum(v) / len(v), 6) if como == "media" else v[-1] for m, v in g.items()}


URL_BLS = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
URL_UST = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{ano}/all?type={tipo}&field_tdr_date_value={ano}&page&_format=csv"
URL_NYFED = "https://markets.newyorkfed.org/api/rates/{}/last/{}.json"
DXY_PESOS = {"EUR": -0.576, "JPY": 0.136, "GBP": -0.119, "CAD": 0.091, "SEK": 0.042, "CHF": 0.036}   # fórmula pública do índice DXY (ICE)
UA_WEB = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}


def bls_cpi():
    """CPI-U dos EUA (sem ajuste sazonal, CUUR0000SA0) mensal desde 1995, pela API pública do BLS (até 10 anos por pedido)."""
    out = {}
    for a in range(1995, HOJE.year + 1, 10):
        r = requests.post(URL_BLS, json={"seriesid": ["CUUR0000SA0"], "startyear": str(a), "endyear": str(min(a + 9, HOJE.year))},
                          timeout=(10, 60), headers=UA_WEB)
        J = r.json()
        for x in (J.get("Results", {}).get("series") or [{}])[0].get("data", []):
            if x.get("period", "").startswith("M") and x["period"] != "M13" and num(x.get("value", "")) is not None:
                out[f"{x['year']}-{x['period'][1:]}"] = num(x["value"])
        time.sleep(1)
    if len(out) < 300:
        raise RuntimeError(f"BLS: só {len(out)} meses")
    return out


def cpi_eua_com_reserva(falhas):
    """CPI-U dos EUA: BLS; se o BLS recusar (limite diário de consultas), o FRED (Fed de St. Louis, mesma série do BLS);
    se os dois falharem, a última série já coletada, enquanto não tiver mais de 75 dias. Devolve (série, fonte)."""
    try:
        return bls_cpi(), "BLS"
    except Exception as e:  # noqa: BLE001
        falhas.append(f"cpi_eua (BLS): {str(e)[:120]}")
    try:
        d = {k[:7]: v for k, v in fred("CPIAUCNS").items()}
        if len(d) >= 300:
            return d, "FRED (CPIAUCNS, mesma série do BLS)"
        falhas.append(f"cpi_eua (FRED): só {len(d)} meses")
    except Exception as e:  # noqa: BLE001
        falhas.append(f"cpi_eua (FRED): {str(e)[:120]}")
    ant = (ler_json("dolar_fundamentos.json", {}).get("mensal") or {}).get("cpi_eua") or {}
    if ant and (HOJE - dt.date.fromisoformat(max(ant) + "-01")).days <= 75:
        return ant, "última coleta guardada (BLS e FRED fora do ar)"
    return None, None


def tesouro_eua(tipo, cols):
    """Taxas diárias do Tesouro americano (ano atual e anterior): {nome: {data: taxa}}."""
    out = {c: {} for c in cols.values()}
    for ano in (HOJE.year - 1, HOJE.year):
        r = requests.get(URL_UST.format(ano=ano, tipo=tipo), timeout=(10, 60), headers=UA_WEB)
        L = list(csv.reader(io.StringIO(r.text)))
        if not L:
            continue
        cab = [c.strip() for c in L[0]]
        for row in L[1:]:
            d = data_ymd(row[0]) if "-" in row[0] else None
            if not d:
                try:
                    m_, d_, y_ = row[0].split("/")
                    d = f"{y_}-{int(m_):02d}-{int(d_):02d}"
                except ValueError:
                    continue
            for c, nome in cols.items():
                if c in cab and row[cab.index(c)].strip():
                    try:
                        out[nome][d] = float(row[cab.index(c)])
                    except ValueError:
                        pass
    return out


def nyfed(tipo):
    r = requests.get(URL_NYFED.format(tipo, 60), timeout=(10, 40), headers=UA_WEB)
    return {x["effectiveDate"]: float(x["percentRate"]) for x in r.json().get("refRates", [])}


def dxy_ptax():
    """Índice do dólar (fórmula do DXY) com as paridades oficiais do Banco Central, média mensal desde 2006."""
    pars = {}
    for m, w in DXY_PESOS.items():
        L = olinda("CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)?@moeda='" + m
                   + "'&@dataInicial='01-01-2006'&@dataFinalCotacao='" + HOJE.strftime("%m-%d-%Y")
                   + "'&$format=json&$select=paridadeVenda,dataHoraCotacao,tipoBoletim")
        pars[m] = {x["dataHoraCotacao"][:10]: x["paridadeVenda"] for x in L
                   if x.get("paridadeVenda") and str(x.get("tipoBoletim", "")).lower().startswith("fech")}
    dias = sorted(set.intersection(*[set(v) for v in pars.values()]))
    idx = {}
    for d in dias:
        v = 50.14348112
        for m, w in DXY_PESOS.items():
            p = pars[m][d]
            # paridade do BC: moedas tipo B (EUR, GBP) vêm em US$ por unidade; as demais, unidades por US$
            usd_por = p if m in ("EUR", "GBP") else 1 / p
            v *= usd_por ** (w if m in ("EUR", "GBP") else -w)
        idx[d] = round(v, 4)
    if len(idx) < 1000:
        raise RuntimeError(f"DXY: só {len(idx)} dias")
    return idx


@fonte("dolar_fundamentos")
def dolar_fundamentos():
    """Séries do dólar justo e dos juros dos EUA, só de fontes oficiais: BLS (CPI), Tesouro americano (Treasuries),
    Fed de Nova York (SOFR, juro do Fed), Banco Central (paridades para o índice do dólar) e Ipeadata (EMBI+)."""
    out = {"fonte": "BLS (CPI dos EUA), Tesouro americano (Treasuries e juro real), Fed de Nova York (SOFR e juro do Fed), "
                    "Banco Central (paridades PTAX para o índice do dólar, fórmula do DXY, e IC-Br em dólares para as commodities), "
                    "Ipeadata/J.P. Morgan (EMBI+ Brasil, série encerrada em 2024)",
           "mensal": {}, "ultimo": {}}
    falhas = []
    def guarda(nome, d, diaria=True):
        if not d:
            return
        out["mensal"][nome] = mensal(d) if diaria else d
        k = max(d)
        out["ultimo"][nome] = {"data": k if len(k) > 7 else k + "-01", "valor": d[k]}
    cpi, cpi_fonte = cpi_eua_com_reserva(falhas)
    if cpi:
        guarda("cpi_eua", cpi, False)
        out["cpi_fonte"] = cpi_fonte
    try:
        guarda("dolar_global", dxy_ptax(), True)
    except Exception as e:  # noqa: BLE001
        falhas.append(f"dolar_global: {str(e)[:150]}")
    try:
        T = tesouro_eua("daily_treasury_yield_curve", {"2 Yr": "treasury_2a", "10 Yr": "treasury_10a"})
        for k, v in T.items():
            guarda(k, v)
        R = tesouro_eua("daily_treasury_real_yield_curve", {"10 YR": "juro_real_eua_10a"})
        for k, v in R.items():
            guarda(k, v)
    except Exception as e:  # noqa: BLE001
        falhas.append(f"Tesouro EUA: {str(e)[:150]}")
    for nome, tipo in (("juro_eua", "secured/sofr"), ("fed_funds", "unsecured/effr")):
        try:
            guarda(nome, nyfed(tipo))
        except Exception as e:  # noqa: BLE001
            falhas.append(f"{nome}: {str(e)[:150]}")
    try:   # commodities: IC-Br em dólares do Banco Central (SGS 29042), mensal, em blocos de 10 anos
        d = {}
        for a in range(2000, HOJE.year + 1, 10):
            ini, fim = dt.date(a, 1, 1), min(dt.date(a + 9, 12, 31), HOJE)
            d.update({x[0][:7]: x[1] for x in sgs_periodo(29042, ini, fim)})
        if len(d) < 100:
            raise RuntimeError(f"só {len(d)} meses")
        out["mensal"]["commodities"] = d
        k = max(d)
        out["ultimo"]["commodities"] = {"data": k + "-01", "valor": d[k]}
        out["commodities_fonte"] = "Banco Central – IC-Br em dólares (SGS 29042)"
    except Exception as e:  # noqa: BLE001
        falhas.append(f"commodities (IC-Br, SGS 29042): {str(e)[:100]}")
    try:   # IPCA mensal desde 1995 (SGS 433), em blocos de 10 anos (limite da API), para a paridade de longo prazo
        d = {}
        for a in range(1995, HOJE.year + 1, 10):
            ini, fim = dt.date(a, 1, 1), min(dt.date(a + 9, 12, 31), HOJE)
            d.update({x[0][:7]: x[1] for x in sgs_periodo(433, ini, fim)})
        if len(d) > 300:
            out["mensal"]["ipca_var"] = d
        else:
            falhas.append(f"IPCA SGS 433: {len(d)} meses")
    except Exception as e:  # noqa: BLE001
        falhas.append(f"IPCA SGS 433: {str(e)[:120]}")
    try:   # risco-país (opcional: a série pode parar de ser atualizada)
        r = requests.get(URL_IPEA.format("JPM366_EMBI366"), timeout=(10, 40), headers={"Accept": "application/json"})
        V = r.json().get("value", [])
        d = {x["VALDATA"][:10]: float(x["VALVALOR"]) for x in V if x.get("VALVALOR") is not None}
        if d:
            out["mensal"]["embi"] = mensal(d)
            k = max(d)
            out["ultimo"]["embi"] = {"data": k, "valor": d[k]}
    except Exception as e:  # noqa: BLE001
        falhas.append(f"EMBI: {str(e)[:120]}")
    out["atualizadoEm"] = AGORA.isoformat(timespec="seconds")
    if falhas:
        out["falhas"] = falhas
    if not out["mensal"].get("cpi_eua"):
        raise RuntimeError("sem a inflação dos EUA: " + "; ".join(falhas))
    for k in [k for k in out["ultimo"] if k not in out["mensal"]]:
        out["ultimo"].pop(k)
    gravar_json("dolar_fundamentos.json", out)
    r = {"series": {k: len(v) for k, v in out["mensal"].items()}, "ultimo": out["ultimo"], "falhas": falhas}
    if cpi_fonte and cpi_fonte != "BLS":
        r["reserva"] = "inflação dos EUA pelo " + cpi_fonte
    return r



# ---------------------------------------------------------------- Capital estrangeiro (balanço de pagamentos, Banco Central)

SGS_FLUXO = {"acoes": 22930,        # investimentos em carteira, passivos: ações e cotas de fundos no país, líquido (US$ milhões)
             "renda_fixa": 22942}   # investimentos em carteira, passivos: títulos de dívida negociados no mercado doméstico, líquido


@fonte("bcb_fluxo_estrangeiro")
def fluxo_estrangeiro():
    """Fluxo mensal do investidor estrangeiro em ações e em renda fixa no Brasil (Banco Central, SGS), desde 2005."""
    out = {"fonte": "Banco Central – balanço de pagamentos, investimentos em carteira de não residentes (SGS 22930 e 22942)",
           "unidade": "US$ milhões", "mensal": {}}
    for nome, cod in SGS_FLUXO.items():
        d = {}
        for a in range(2005, HOJE.year + 1, 10):
            ini, fim = dt.date(a, 1, 1), min(dt.date(a + 9, 12, 31), HOJE)
            d.update({x[0][:7]: x[1] for x in sgs_periodo(cod, ini, fim)})
        if len(d) < 100:
            raise RuntimeError(f"SGS {cod}: só {len(d)} meses")
        out["mensal"][nome] = d
    out["atualizadoEm"] = AGORA.isoformat(timespec="seconds")
    gravar_json("fluxo_estrangeiro.json", out)
    return {k: f"{len(v)} meses até {max(v)}" for k, v in out["mensal"].items()}


# ---------------------------------------------------------------- Banco Central e IBGE: Selic e inflação em detalhe

SGS_INFLACAO = {"ipca": 433, "nucleo_ms": 4466, "nucleo_dp": 16122, "servicos": 10844, "livres": 11428,
                "monitorados": 4449, "comercializaveis": 4447}
URL_SIDRA = "https://apisidra.ibge.gov.br/values/t/{}/n1/all/v/{}/p/last%2014/c315/{}"


def sgs_periodo(serie, ini, fim=None):
    fim = fim or HOJE
    ultimo = None
    for tentativa in range(4):
        try:
            r = requests.get(URL_SGS.format(serie, ini.strftime("%d/%m/%Y"), fim.strftime("%d/%m/%Y")), timeout=(10, 60), headers=UA_BCB)
            if r.status_code == 200 and r.content.strip()[:1] == b"[":
                time.sleep(1.5)
                return [(data_dmy(x["data"]), num(x["valor"])) for x in r.json() if num(x["valor"]) is not None]
            ultimo = f"HTTP {r.status_code} ({r.content[:60]!r})"
            diag(f"bcb_sgs_{serie}", r.url, r)
        except Exception as e:  # noqa: BLE001
            ultimo = str(e)[:120]
        time.sleep(6 * (tentativa + 1))
    raise RuntimeError(f"SGS {serie}: {ultimo}")


def sidra(tabela, variaveis, categorias):
    """Tabela do SIDRA (IBGE) -> {AAAAMM: {nome da categoria: {variável: valor}}}."""
    r = requests.get(URL_SIDRA.format(tabela, variaveis, categorias), timeout=(10, 60), headers={"Accept": "application/json"})
    L = r.json() if r.content.strip()[:1] == b"[" else []
    if len(L) < 2:
        diag(f"sidra_{tabela}", r.url, r)
        raise RuntimeError(f"SIDRA {tabela}: sem dados")
    cab = L[0]
    k_mes = next(k for k, v in cab.items() if k.endswith("C") and "Mês" in v)
    k_cat = next(k for k, v in cab.items() if k.endswith("N") and ("grupo" in v.lower() or "geral" in v.lower()))
    k_var = next(k for k, v in cab.items() if k.endswith("N") and v.strip() == "Variável")
    out = {}
    for x in L[1:]:
        v = num(x.get("V", ""))
        if v is None:
            continue
        out.setdefault(x[k_mes], {}).setdefault(x[k_cat], {})[x[k_var]] = v
    return out


@fonte("bcb_ibge_inflacao")
def inflacao_detalhe():
    """Meta da Selic, IPCA (mês e 12 meses), núcleos, serviços, livres e monitorados (Banco Central), grupos e IPCA-15 (IBGE)."""
    out = {"fonte": "Banco Central (SGS) e IBGE (SIDRA)", "sgs": {}, "falhas": []}
    try:
        r = requests.get("https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/10?formato=json", timeout=(10, 60), headers=UA_BCB)
        L = [(data_dmy(x["data"]), num(x["valor"])) for x in r.json() if num(x["valor"]) is not None]
        L = [x for x in L if x[0] <= HOJE.isoformat()] or L
        out["selic_meta"] = {"data": L[-1][0], "valor": L[-1][1]}
    except Exception as e:  # noqa: BLE001
        out["falhas"].append(f"Selic meta: {str(e)[:120]}")
    for nome, cod in SGS_INFLACAO.items():
        try:
            out["sgs"][nome] = [[d[:7], v] for d, v in sgs_periodo(cod, HOJE - dt.timedelta(days=3 * 366))]
        except Exception as e:  # noqa: BLE001
            out["falhas"].append(f"SGS {cod}: {str(e)[:120]}")
    try:   # IPCA por grupo: variação no mês, acumulada em 12 meses e peso
        out["grupos"] = sidra(7060, "63,2265,66", "all")
        out["grupos"] = {m: {c: v for c, v in g.items() if re.match(r"^(Índice geral|\d\.)", c)} for m, g in out["grupos"].items()}
    except Exception as e:  # noqa: BLE001
        out["falhas"].append(f"SIDRA 7060: {str(e)[:120]}")
    try:   # IPCA-15: mês e 12 meses
        out["ipca15"] = sidra(7062, "355,1120", "7169")
    except Exception as e:  # noqa: BLE001
        out["falhas"].append(f"SIDRA 7062: {str(e)[:120]}")
    out["atualizadoEm"] = AGORA.isoformat(timespec="seconds")
    if not out["sgs"].get("ipca"):
        raise RuntimeError("sem IPCA: " + "; ".join(out["falhas"]))
    gravar_json("inflacao.json", out)
    return {"series": {k: len(v) for k, v in out["sgs"].items()}, "grupos_meses": len(out.get("grupos") or {}),
            "ipca15_meses": len(out.get("ipca15") or {}), "selic_meta": out.get("selic_meta", {}).get("valor"), "falhas": out["falhas"]}


# ---------------------------------------------------------------- ANBIMA: índices IMA

URL_IMA = "https://www.anbima.com.br/informacoes/ima/arqs/ima_completo.txt"


@fonte("anbima_ima")
def anbima_ima():
    """Índices de renda fixa da ANBIMA (IRF-M, IMA-B, IMA-S...): número-índice, variações, duration e taxa. Guarda o histórico."""
    r = baixar(URL_IMA, tentativas=2, timeout=(10, 60))
    txt = texto(r)
    sep = "@" if txt.count("@") > txt.count(";") else ";"
    linhas = [[c.strip() for c in L.split(sep)] for L in txt.splitlines() if sep in L]
    cab = next((L for L in linhas if any(norm(c) == "indice" for c in L) and any("data de refer" in norm(c) for c in L)), None)
    if not cab:
        diag("anbima_ima", URL_IMA, r)
        raise RuntimeError("IMA: cabeçalho não encontrado")
    pos = {norm(c): k for k, c in enumerate(cab)}
    def col(*partes):
        return next((k for c, k in pos.items() if all(p in c for p in partes)), None)
    C = {"nome": col("indice"), "data": col("data de refer"), "numero": col("numero indice"), "dia": col("variacao diaria"),
         "mes": col("variacao mensal"), "ano": col("variacao anual"), "m12": col("12 meses"), "m24": col("24 meses"),
         "duration": col("duration"), "peso": col("peso"), "taxa": col("redemption yield"), "yield": col("yield")}
    if C["yield"] == C["taxa"]:
        C["yield"] = next((k for c, k in pos.items() if c == "yield"), None)
    rows = []
    for L in linhas:
        if L is cab or L[0] != cab[0] or len(L) < len(cab) - 3 or C["nome"] is None or C["nome"] >= len(L):
            continue        # só as linhas de totais (mesmo tipo de registro do cabeçalho)
        nome = L[C["nome"]]
        if not re.match(r"^(IRF|IMA)", nome.upper()):
            continue
        x = {"nome": nome}
        for k, c in C.items():
            if k != "nome" and c is not None and c < len(L):
                x[k] = L[c] if k == "data" else num(L[c])
        rows.append(x)
    if not rows:
        diag("anbima_ima", URL_IMA, r)
        raise RuntimeError("IMA: nenhum índice lido")
    data = data_dmy(rows[0].get("data", "")) or HOJE.isoformat()
    h = ler_json("ima.json", {"fonte": "ANBIMA – IMA (resultados diários)", "historico": {}})
    h["data"], h["indices"] = data, rows
    h.pop("cabecalho", None)
    h.setdefault("historico", {})[data] = {x["nome"]: x.get("numero") for x in rows if x.get("numero")}
    corte = (HOJE - dt.timedelta(days=800)).isoformat()
    h["historico"] = {k: v for k, v in sorted(h["historico"].items()) if k >= corte}
    h["atualizadoEm"] = AGORA.isoformat(timespec="seconds")
    gravar_json("ima.json", h)
    return {"data": data, "indices": len(rows), "exemplo": rows[0], "historico_dias": len(h["historico"])}


# ---------------------------------------------------------------- Crédito privado: spread e histórico das taxas públicas

def _interp(pts, x):
    pts = sorted(pts)
    if not pts:
        return None
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def _quantis(v):
    v = sorted(v)
    if not v:
        return None
    q = lambda p: round(v[min(len(v) - 1, int(p * (len(v) - 1) + 0.5))], 4)
    return {"n": len(v), "p25": q(0.25), "mediana": q(0.5), "p75": q(0.75)}


def ler_ms(dia, timeout=(10, 40)):
    """Arquivo diário da ANBIMA de títulos públicos: {LTN|NTNF|NTNB|LFT: [[venc, taxa, pu]]} ou None."""
    r = baixar(URL_ANBIMA_PUB.format(dia), aceita_404=True, tentativas=1, timeout=timeout)
    if r is None or len(r.content) < 500 or r.content.lstrip()[:1] == b"<":
        return None
    linhas = ler_arroba(texto(r))
    cab_i = next((i for i, L in enumerate(linhas) if norm(L[0]).startswith("titulo")), None)
    if cab_i is None:
        return None
    cab = [norm(c) for c in linhas[cab_i]]
    c_venc = next(i for i, c in enumerate(cab) if "vencimento" in c)
    c_tx = next(i for i, c in enumerate(cab) if "indicativ" in c and "interv" not in c)
    c_pu = cab.index("pu") if "pu" in cab else None
    saida = {k: [] for k in ANBIMA_PUB.values()}
    for L in linhas[cab_i + 1:]:
        k = ANBIMA_PUB.get(L[0].strip().upper())
        if not k or len(L) <= max(c_venc, c_tx):
            continue
        venc, tx = data_ymd(L[c_venc]), num(L[c_tx])
        if venc and tx is not None:
            saida[k].append([venc, tx, (num(L[c_pu]) or 0) if c_pu is not None and c_pu < len(L) else 0])
    return saida if any(saida.values()) else None


def ler_db(dia, timeout=(10, 40)):
    """Arquivo diário da ANBIMA de debêntures: {código: {indice, taxa, venc, nome}} ou None."""
    r = baixar(URL_ANBIMA_DEB.format(dia), aceita_404=True, tentativas=1, timeout=timeout)
    if r is None or len(r.content) < 500 or r.content.lstrip()[:1] == b"<":
        return None
    cab, out = None, {}
    for L in ler_arroba(texto(r)):
        n = [norm(c) for c in L]
        if any(c.startswith("codigo") for c in n) and any("taxa indicativa" in c for c in n):
            cab = n
            continue
        if cab is None or not re.fullmatch(r"[A-Z0-9]{4,14}", L[0].strip().upper()):
            continue
        def campo(ch):
            for k, c in enumerate(cab):
                if ch in c and k < len(L):
                    return L[k].strip()
            return ""
        out[L[0].strip().upper()] = {"indice": campo("indice"), "taxa": num(campo("taxa indicativa")),
                                     "venc": data_ymd(campo("venc")) if campo("venc") else None, "nome": campo("nome")}
    return out or None


def spreads_do_dia(papers, ntnb_rows):
    ntnb = [(dt.date.fromisoformat(r[0]).toordinal(), r[1]) for r in ntnb_rows if r and r[1] is not None]
    di, ip, inc = [], [], []
    for cod, p in (papers or {}).items():
        ind, tx, v = norm(p.get("indice", "")), p.get("taxa"), p.get("venc")
        if tx is None or not v:
            continue
        if ind.startswith("di +") or ind.startswith("di+"):
            di.append(tx)
        elif ind.startswith("ipca") and ntnb:
            b = _interp(ntnb, dt.date.fromisoformat(v).toordinal())
            if b is not None:
                ip.append(tx - b)
                if "(*)" in (p.get("nome") or ""):
                    inc.append(tx - b)
    return {"di": _quantis(di), "ipca": _quantis(ip), "ipca_incentivadas": _quantis(inc)}


@fonte("credito_spreads")
def credito_spreads(max_hist=60):
    """
    Spread das debêntures (taxas indicativas da ANBIMA): DI+ (spread sobre o CDI) e IPCA+ (taxa menos a NTN-B de mesmo
    vencimento). Guarda mediana e quartis por dia e o histórico das taxas indicativas dos títulos públicos.
    Completa o passado aos poucos com os arquivos diários da ANBIMA (até 400 dias).
    """
    deb = ler_json("debentures.json", {})
    m = ler_json("mercado.json", {})
    a = m.get("anbima") or {}
    ref = deb.get("refDate") or m.get("refDate")
    h = ler_json("credito_hist.json", {"fonte": "ANBIMA – taxas indicativas de debêntures; spread IPCA+ sobre a NTN-B de mesmo vencimento", "dias": {}})
    t = ler_json("titulos_hist.json", {"fonte": "ANBIMA – taxas indicativas dos títulos públicos", "dias": {}})
    vaz = h.setdefault("vazios", {})
    if ref and deb.get("papers"):
        h["dias"][ref] = spreads_do_dia(deb["papers"], a.get("NTNB", []))
    if m.get("refDate") and a:
        t["dias"][m["refDate"]] = {k: [[r[0], r[1]] for r in v if r and r[1] is not None] for k, v in a.items() if isinstance(v, list)}
    # passado: arquivos diários da ANBIMA de datas anteriores
    limite, novos, sem = time.time() + 3 * 60, 0, 0
    fila = [HOJE - dt.timedelta(days=k) for k in range(1, 401)]
    fila = [d for d in fila if d.weekday() < 5 and d.isoformat() not in h["dias"] and vaz.get(d.isoformat(), 0) < 2]
    for d in fila[:max_hist]:
        if time.time() > limite:
            break
        k = d.isoformat()
        try:
            ms, db = ler_ms(d), ler_db(d)
        except Exception:  # noqa: BLE001
            ms = db = None
        if ms and db:
            h["dias"][k] = spreads_do_dia(db, ms.get("NTNB", []))
            t["dias"].setdefault(k, {kk: [[r[0], r[1]] for r in v] for kk, v in ms.items()})
            vaz.pop(k, None)
            novos += 1
        else:
            vaz[k] = vaz.get(k, 0) + 1
            sem += 1
    corte = (HOJE - dt.timedelta(days=800)).isoformat()
    h["dias"] = {k: v for k, v in sorted(h["dias"].items()) if k >= corte}
    h["vazios"] = {k: v for k, v in sorted(vaz.items()) if k >= corte}
    h["atualizadoEm"] = AGORA.isoformat(timespec="seconds")
    gravar_json("credito_hist.json", h)
    t["dias"] = {k: v for k, v in sorted(t["dias"].items()) if k >= corte}
    gravar_json("titulos_hist.json", t)
    ult = h["dias"].get(ref) if ref else None
    return {"ref": ref, "hoje": ult, "dias_credito": len(h["dias"]), "dias_titulos": len(t["dias"]), "novos_passado": novos,
            "sem_arquivo": sem, "mais_antigo": min(h["dias"]) if h["dias"] else None}


# ---------------------------------------------------------------- SND: catálogo de debêntures

URL_SND_CARAC = "https://www.debentures.com.br/exploreosnd/consultaadados/emissoesdedebentures/caracteristicas_e.asp?tip_deb={}&op_exc=False"
URL_SND_AGENDA = "https://www.debentures.com.br/exploreosnd/consultaadados/eventosfinanceiros/agenda_e.asp"


def tabela_tab(txt):
    """Lê um arquivo 'texto delimitado por Tab' do SND: acha o cabeçalho e devolve (cabeçalho, linhas)."""
    linhas = [L.split("\t") for L in txt.splitlines()]
    for i, L in enumerate(linhas):
        n = [norm(c) for c in L]
        if len(L) >= 5 and any(c in ("ativo", "codigo do ativo", "codigo") for c in n):
            return n, [x for x in linhas[i + 1:] if len(x) >= 3]
    raise RuntimeError("cabeçalho da tabela não encontrado")


def coluna(cab, *partes, evitar=()):
    for i, c in enumerate(cab):
        if all(p in c for p in partes) and not any(e in c for e in evitar):
            return i
    return None


def pega(L, i):
    return L[i].strip() if i is not None and i < len(L) else ""


def mapear_indice(tipo, mult, juros):
    t = norm(tipo)
    if t.startswith("di"):
        if mult and abs(mult - 100) > 0.001 and not juros:
            return "DI_PCT", mult
        return "DI_SPREAD", juros or 0.0
    if "ipca" in t:
        return "IPCA", juros
    if "pre" in t or "sem indice" in t:
        return "PRE", juros
    return None, juros


@fonte("snd_catalogo_debentures")
def snd_catalogo():
    # 1. características (públicas e privadas)
    carac = {}
    colunas_vistas = {}
    for tipo in ("publicas", "privadas"):
        url = URL_SND_CARAC.format(tipo)
        try:
            r = baixar(url, timeout=300)
        except Exception as e:  # noqa: BLE001
            diag("snd_caracteristicas_" + tipo, url, erro=e)
            continue
        diag("snd_caracteristicas_" + tipo, url, r)
        cab, linhas = tabela_tab(texto(r))
        colunas_vistas[tipo] = cab
        c = {
            "codigo": coluna(cab, "codigo do ativo") if coluna(cab, "codigo do ativo") is not None else coluna(cab, "ativo", evitar=("situacao",)),
            "emissor": coluna(cab, "empresa") if coluna(cab, "empresa") is not None else coluna(cab, "emissor"),
            "serie": coluna(cab, "serie"),
            "emissao": coluna(cab, "emissao", evitar=("data", "registro", "tipo")),
            "isin": coluna(cab, "isin"),
            "situacao": coluna(cab, "situacao"),
            "data_emissao": coluna(cab, "data de emissao") if coluna(cab, "data de emissao") is not None else coluna(cab, "data da emissao"),
            "vencimento": coluna(cab, "data de vencimento", evitar=("novo", "alterad")) if coluna(cab, "data de vencimento", evitar=("novo", "alterad")) is not None else coluna(cab, "vencimento", evitar=("novo", "tipo", "alterad")),
            "novo_venc": coluna(cab, "novo vencimento"),
            "inicio_rent": coluna(cab, "inicio da rentabilidade"),
            "vne": coluna(cab, "nominal na emissao"),
            "vna": coluna(cab, "valor nominal atual"),
            "vna_data": coluna(cab, "data ult. vna"),
            "indice": coluna(cab, "indice") if coluna(cab, "indice", evitar=("referencia", "criterio")) is not None else coluna(cab, "remuneracao"),
            "mult": coluna(cab, "multiplicador"),
            "juros": coluna(cab, "juros", "taxa") if coluna(cab, "juros", "taxa") is not None else coluna(cab, "spread"),
            "prazo": coluna(cab, "juros", "prazo"),
            "tipo_amort": coluna(cab, "tipo de amortizacao"),
            "dia_ref": coluna(cab, "dia de referencia"),
            "incentivada": coluna(cab, "12.431") if coluna(cab, "12.431") is not None else coluna(cab, "incentivad"),
            # ficha do título: garantia, cláusulas, quanto está em circulação e quem participa da emissão
            "garantia": coluna(cab, "garantia"),
            "classe": coluna(cab, "classe"),
            "repactuacao": coluna(cab, "proxima repactuacao"),
            "resgate_antecipado": coluna(cab, "resgate antecipado"),
            "escritura_padrao": coluna(cab, "escritura padronizada"),
            "qtd_emitida": coluna(cab, "quantidade emitida"),
            "qtd_mercado": coluna(cab, "quantidade em mercado"),
            "qtd_tesouraria": coluna(cab, "quantidade em tesouraria"),
            "qtd_resgatada": coluna(cab, "quantidade resgatada"),
            "agente_fiduciario": coluna(cab, "agente fiduciario"),
            "coordenador": coluna(cab, "coordenador lider"),
            "cnpj": coluna(cab, "cnpj"),
            "art": coluna(cab, "artigo 14"),
        }
        c["indice"] = coluna(cab, "indice", evitar=("referencia", "criterio")) if coluna(cab, "indice", evitar=("referencia", "criterio")) is not None else c["indice"]
        for L in linhas:
            cod = pega(L, c["codigo"]).upper()
            if not re.fullmatch(r"[A-Z0-9]{4,12}", cod):
                continue
            carac[cod] = {k: pega(L, i) for k, i in c.items()}
    if not carac:
        raise RuntimeError("SND: nenhuma característica lida (ver data/diag/snd_caracteristicas_*.txt)")

    # 2. agenda de eventos (todas as debêntures)
    agenda, vistos = {}, set()

    def ler_agenda(url, nome_diag):
        r = baixar(url, timeout=400)
        diag(nome_diag, url, r)
        cab, linhas = tabela_tab(texto(r))
        c_ativo = coluna(cab, "ativo")
        c_evento = coluna(cab, "evento", evitar=("data",))
        c_data_ev = coluna(cab, "data do evento")
        c_data_pg = coluna(cab, "pagamento") if coluna(cab, "pagamento") is not None else coluna(cab, "liquidacao")
        c_taxa = coluna(cab, "taxa") if coluna(cab, "taxa") is not None else coluna(cab, "perc")
        n = 0
        for L in linhas:
            cod = pega(L, c_ativo).upper()
            ev = norm(pega(L, c_evento))
            dpg = data_dmy(pega(L, c_data_pg)) or data_dmy(pega(L, c_data_ev))
            tx = num(pega(L, c_taxa))
            if not cod or not dpg or (cod, dpg, ev, tx) in vistos:
                continue
            vistos.add((cod, dpg, ev, tx))
            agenda.setdefault(cod, []).append((dpg, ev, tx))
            n += 1
        return n

    try:
        ler_agenda(URL_SND_AGENDA, "snd_agenda")
    except Exception as e:  # noqa: BLE001
        diag("snd_agenda", URL_SND_AGENDA, erro=e)
        STATUS["snd_agenda"] = {"ok": False, "em": AGORA.isoformat(timespec="seconds"), "erro": str(e)[:500]}
    # o SND só devolve os eventos futuros: os pagamentos já feitos o app reconstrói pelo saldo atual
    tem_passado = False

    # 3. monta cada papel no formato do app
    catalogo, sem_formula = {}, 0
    for cod, x in carac.items():
        situ = norm(x.get("situacao", ""))
        if situ and "registrad" not in situ:
            continue
        venc = data_dmy(x.get("novo_venc", "")) or data_dmy(x.get("vencimento", ""))
        if venc and venc < HOJE.isoformat():
            continue
        juros = num(x.get("juros"))
        mult = num(x.get("mult"))
        idx, taxa = mapear_indice(x.get("indice", ""), mult, juros)
        basis = "VNE" if "nominal de emissao" in norm(x.get("tipo_amort", "")) else "SALDO"
        eventos = {}
        for dpg, ev, tx in sorted(agenda.get(cod, [])):
            e = eventos.setdefault(dpg, [0, 0.0])
            if ev.startswith("juros") or ev.startswith("vencimento"):
                e[0] = 1
            if ev.startswith("amortiza") and tx:
                e[1] += tx
            if ev.startswith("vencimento") or (ev.startswith("resgate") and "parcial" not in ev):
                e[1] = -1  # marca: resgate de todo o saldo (vencimento ou resgate antecipado total)
        sched, acum = [], 0.0
        for d in sorted(eventos):
            j, a = eventos[d]
            if a == -1:
                a = 100.0 if basis == "SALDO" else max(0.0, round(100.0 - acum, 6))
            acum += a if basis == "VNE" else 0
            sched.append([d, j, round(a, 6)])
        if venc and (not sched or sched[-1][0] < venc):
            sched.append([venc, 1, 100.0 if basis == "SALDO" else max(0.0, round(100.0 - acum, 6))])
        se = x.get("serie", "").lstrip("0") or x.get("serie", "")
        em = x.get("emissao", "").lstrip("0") or x.get("emissao", "")
        nome = x.get("emissor", "") + (f" – {em}ª emissão" if em else "") + (f", {se}ª série" if se and se.upper() not in ("UNI", "ÚNI", "UNICA") else "")
        papel = {
            "code": cod, "type": "DEB", "name": nome.strip(" –,"), "issuer": x.get("emissor", ""),
            "isin": x.get("isin", ""), "incentivada": norm(x.get("incentivada", "")).startswith("s"),
            "index": idx or "OUTRO", "indexRaw": x.get("indice", ""), "rate": taxa, "vne": num(x.get("vne")),
            "start": data_dmy(x.get("inicio_rent", "")) or data_dmy(x.get("data_emissao", "")),
            "maturity": venc, "basis": basis, "schedule": sched,
            "official": True, "sources": ["SND – debentures.com.br (características e agenda de eventos)"],
            "status": "ok" if idx and taxa is not None and sched else "incompleto",
            "agendaParcial": not tem_passado or not any(d < HOJE.isoformat() for d, _, _ in agenda.get(cod, [])),
            "updatedAt": AGORA.isoformat(timespec="seconds"), "notes": "",
        }
        ficha = {
            "garantia": x.get("garantia", "").strip(), "classe": x.get("classe", "").strip(),
            "repactuacao": data_dmy(x.get("repactuacao", "")), "resgateAntecipado": norm(x.get("resgate_antecipado", "")).startswith("s"),
            "escrituraPadrao": norm(x.get("escritura_padrao", "")).startswith("s"),
            "qtdEmitida": num(x.get("qtd_emitida")), "qtdMercado": num(x.get("qtd_mercado")),
            "qtdTesouraria": num(x.get("qtd_tesouraria")), "qtdResgatada": num(x.get("qtd_resgatada")),
            "agenteFiduciario": x.get("agente_fiduciario", "").strip(), "coordenador": x.get("coordenador", "").strip(),
            "cnpj": re.sub(r"\D", "", x.get("cnpj", "")),
        }
        papel["ficha"] = {k: v for k, v in ficha.items() if v not in ("", None, "-")}
        if num(x.get("vna")):
            papel["vnaAtual"] = num(x.get("vna"))
            papel["vnaData"] = data_dmy(x.get("vna_data", "")) or x.get("vna_data", "")
        dia_ref = num(x.get("dia_ref"))
        if idx == "IPCA" and dia_ref:
            papel["annivDay"] = int(dia_ref)
        prazo = norm(x.get("prazo", ""))
        if "360" in prazo:
            papel["dayBasis"] = "dc360"
        elif "365" in prazo:
            papel["dayBasis"] = "dc365"
        a = ANBIMA_DEB.get(cod)
        if a and a.get("taxa") is not None:
            papel["anbima"] = {"refDate": ANBIMA_DEB_DATA[0], "rate": a["taxa"], "pu": a.get("pu")}
            papel["sources"].append("ANBIMA – taxas indicativas de debêntures")
        if papel["status"] != "ok":
            sem_formula += 1
        catalogo[cod] = papel

    gravar_json("catalogo_debentures.json", {"geradoEm": AGORA.isoformat(timespec="seconds"),
                                              "taxasAnbima": ANBIMA_DEB_DATA[0], "papers": catalogo})
    gravar_json("diag/snd_colunas.json", colunas_vistas)
    com_agenda = sum(1 for p in catalogo.values() if len(p["schedule"]) > 1)
    com_anbima = sum(1 for p in catalogo.values() if "anbima" in p)
    return {"papeis": len(catalogo), "com_agenda": com_agenda, "com_taxa_anbima": com_anbima,
            "incompletos": sem_formula, "caracteristicas_lidas": len(carac), "ativos_na_agenda": len(agenda)}


URL_SND_NEG = ("https://www.debentures.com.br/exploreosnd/consultaadados/mercadosecundario/precosdenegociacao_e.asp"
               "?op_exc=False&emissor=&isin=&ativo=&dt_ini={ini}&dt_fim={fim}")


@fonte("snd_negocios")
def snd_negocios():
    """Liquidez no secundário: negócios de cada debênture nos últimos 90 dias (SND, preços de negociação).
    Debênture sem negócio há meses tem preço só de modelo; a liquidez real pesa tanto quanto o spread.
    O servidor do SND devolve HTTP 500 em janelas longas, então a consulta é feita em fatias de 30 dias
    e juntada; uma fatia que falhe não derruba as outras."""
    ini, fim = HOJE - dt.timedelta(days=90), HOJE
    P, erros, cols = {}, [], None
    a = ini
    while a <= fim:
        b = min(a + dt.timedelta(days=29), fim)
        url = URL_SND_NEG.format(ini=a.strftime("%d/%m/%Y"), fim=b.strftime("%d/%m/%Y"))
        try:
            r = baixar(url, timeout=300)
            diag("snd_negocios_" + a.strftime("%Y%m%d"), url, r)
            cab, linhas = tabela_tab(texto(r))
            c = {"data": coluna(cab, "data"), "ativo": coluna(cab, "ativo", evitar=("situacao",)) if coluna(cab, "codigo do ativo") is None else coluna(cab, "codigo do ativo"),
                 "qtd": coluna(cab, "quantidade"), "neg": coluna(cab, "numero de negocios") if coluna(cab, "numero de negocios") is not None else coluna(cab, "negocios"),
                 "pu_med": coluna(cab, "pu medio") if coluna(cab, "pu medio") is not None else coluna(cab, "medio"),
                 "pct_curva": coluna(cab, "% pu da curva") if coluna(cab, "% pu da curva") is not None else coluna(cab, "curva")}
            if c["ativo"] is None or c["data"] is None:
                raise RuntimeError("colunas de ativo ou data não encontradas")
            cols = c
            for L in linhas:
                cod = pega(L, c["ativo"]).upper()
                d = data_dmy(pega(L, c["data"]))
                if not re.fullmatch(r"[A-Z0-9]{4,12}", cod) or not d:
                    continue
                q, n = num(pega(L, c["qtd"])) or 0, num(pega(L, c["neg"])) or 1
                x = P.setdefault(cod, {"neg": 0, "qtd": 0.0, "dias": set(), "ult": "", "pu": None, "curva": None})
                x["neg"] += int(n)
                x["qtd"] += q
                x["dias"].add(d)
                if d >= x["ult"]:
                    x["ult"], x["pu"], x["curva"] = d, num(pega(L, c["pu_med"])), num(pega(L, c["pct_curva"]))
        except Exception as e:  # noqa: BLE001
            erros.append(a.strftime("%d/%m") + "–" + b.strftime("%d/%m") + ": " + str(e)[:120])
        a = b + dt.timedelta(days=1)
    gravar_json("diag/snd_negocios_colunas.json", {"usadas": cols, "erros": erros})
    if not P:
        raise RuntimeError("SND negócios: nenhuma fatia retornou dados — " + " | ".join(erros)[:400])
    out = {cod: [x["neg"], round(x["qtd"]), len(x["dias"]), x["ult"], x["pu"], x["curva"]] for cod, x in P.items()}
    gravar_json("debentures_negocios.json", {"geradoEm": AGORA.isoformat(timespec="seconds"), "de": ini.isoformat(), "ate": fim.isoformat(),
                                             "cols": ["negocios", "quantidade", "dias_com_negocio", "ultimo", "pu_medio_ultimo", "pct_pu_curva_ultimo"],
                                             "p": out, "fonte": "SND (debentures.com.br): preços de negociação no mercado secundário"})
    res = {"papeis_negociados": len(out)}
    if erros:
        res["fatias_com_falha"] = erros
    return res


# ---------------------------------------------------------------- CVM: informes mensais de CRI e CRA

URL_CVM_SEC = "https://dados.cvm.gov.br/dados/SECURIT/DOC/INF_MENSAL_{tipo}/DADOS/inf_mensal_{t}_{ano}.zip"
CRI_CRA = {}   # código -> campos do informe mensal (preenchido por cvm_cri_cra)


def indice_cri_cra(txt):
    """Interpreta o texto livre da taxa ('IPCA + 7,5%', 'CDI + 1,2% a.a.', '100% CDI', '12,5% a.a.')."""
    t = norm(txt).replace(",", ".")
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", t)]
    if "ipca" in t:
        return "IPCA", (nums[-1] if nums else None)
    if "cdi" in t or re.search(r"\bdi\b", t) or "selic" in t:
        m = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(do\s*)?(cdi|di)", t)
        if m and "+" not in t:
            return "DI_PCT", float(m.group(1))
        return "DI_SPREAD", (nums[-1] if nums else 0.0)
    if any(x in t for x in ("igp", "incc", "tr ", "dolar", "usd", "tjlp")):
        return "OUTRO", (nums[-1] if nums else None)
    if nums:
        return "PRE", nums[-1]
    return "OUTRO", None


@fonte("cvm_cri_cra")
def cvm_cri_cra():
    """Uma linha por série (código B3 = Codigo_CETIP), com os dados gerais da emissão."""
    resumo = {}
    for tipo in ("CRI", "CRA"):
        conteudo = None
        for ano in (HOJE.year, HOJE.year - 1):
            url = URL_CVM_SEC.format(tipo=tipo, t=tipo.lower(), ano=ano)
            r = baixar(url, aceita_404=True, timeout=300)
            if r is not None:
                conteudo = r.content
                break
        if conteudo is None:
            raise RuntimeError(f"informe mensal de {tipo} não encontrado na CVM")
        geral, classes = {}, {}
        with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
            for nome in z.namelist():
                n = nome.lower()
                if not (n.endswith(".csv") and ("_geral_" in n or "_classe_" in n)):
                    continue
                with z.open(nome) as f:
                    for L in csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";"):
                        cid, ref = L.get("Codigo_Identificacao_Certificado", ""), L.get("Data_Referencia", "")
                        if "_geral_" in n:
                            if ref >= geral.get(cid, {}).get("Data_Referencia", ""):
                                geral[cid] = L
                        else:
                            cod = re.sub(r"\s", "", L.get("Codigo_CETIP", "") or "").upper()
                            if cod and ref >= classes.get(cod, {}).get("Data_Referencia", ""):
                                classes[cod] = L
        for cod, c in classes.items():
            g = geral.get(c.get("Codigo_Identificacao_Certificado", ""), {})
            taxa_txt = c.get("Taxa_Juros", "") or c.get("Taxas_Indexadores", "")
            idx, taxa = indice_cri_cra(taxa_txt)
            CRI_CRA[cod] = {
                "code": cod, "type": tipo, "securitizadora": g.get("Companhia_Emissora", ""),
                "cnpjSecuritizadora": re.sub(r"\D", "", c.get("CNPJ_Emissora", "") or g.get("CNPJ_Emissora", "")),
                "emissao": g.get("Numero_Emissao", ""), "nomeEmissao": g.get("Nome_Emissao", ""),
                "dataEmissao": g.get("Data_Emissao", ""), "serie": c.get("Numero_Serie", ""), "classe": c.get("Classe", ""),
                "isin": c.get("Codigo_ISIN", ""), "vencimento": c.get("Data_Vencimento", ""),
                "taxaTexto": taxa_txt, "index": idx, "rate": taxa,
                "periodicidade": c.get("Pagamento_Periodicidade", ""), "amortizacao": c.get("Periodicidade_Amortizacao", ""),
                "situacao": c.get("Situacao", ""), "lastro": g.get("Tipo_Lastro", ""),
                # estrutura, garantias e rating — o que o informe da CVM traz sobre o produto (além do devedor)
                "detalheLastro": g.get("Detalhamento_Lastro", ""),
                "segmento": g.get("Especificacao_Tipo_Segmento", "") or g.get("Tipo_Segmento", ""),
                "cadeia": g.get("Cadeia_Producao", ""),
                "sobrecolateral": g.get("Sobrecolateralizacao", ""),
                "retencaoRisco": g.get("Tipo_Retencao_Risco", "") or g.get("Retentor_Risco", ""),
                "revolvencia": g.get("Revolvencia", ""),
                "agenciaRating": g.get("Agencia_Classificadora", ""),
                "dataRating": g.get("Data_Ultima_Classificacao", ""),
                "plEmissao": g.get("Patrimonio_Liquido_Emissao", ""),
                "agenteFiduciario": g.get("Agente_Fiduciario", ""),
                "regimeFiduciario": g.get("Instituicao_Regime_Fiduciario", ""),
                "outrasCaract": (g.get("Outras_Caracteristicas_Emissao", "") or "")[:300],
                "competencia": c.get("Data_Referencia", ""), "fonte": "CVM – informe mensal de " + tipo,
            }
        resumo[tipo] = len(classes)
    gravar_json("cri_cra_cvm.json", {"geradoEm": AGORA.isoformat(timespec="seconds"), "certificados": CRI_CRA})
    return {"series": resumo}


# ---------------------------------------------------------------- CVM: informe mensal de FIDC (crédito estruturado)

URL_FIDC_DIR = "https://dados.cvm.gov.br/dados/FIDC/DOC/INF_MENSAL/DADOS/"
URL_FIDC_ZIP = URL_FIDC_DIR + "inf_mensal_fidc_{}.zip"
FIDC_MIN = 50   # abaixo disto o robô assume que o layout do arquivo mudou e não sobrescreve o dado bom

# Nomes EXATOS das colunas (minúsculo, sem acento) no informe mensal de FIDC da CVM, formato Resolução 175
# (a partir de 2024, por classe de cotas). Cada campo vem de uma tabela: identidade em todas, patrimônio no tab_IV,
# carteira/inadimplência/provisão no tab_I.
FIDC_COLS = {
    "cnpj":   ["cnpj_fundo_classe", "cnpj_classe", "cnpj_fundo"],
    "nome":   ["denom_social"],
    "comptc": ["dt_comptc"],
    "pl":     ["tab_iv_a_vl_pl"],                 # patrimônio líquido (arquivo tab_IV)
    "dc":     ["tab_i2_vl_carteira"],             # carteira de direitos creditórios (arquivo tab_I)
    "inad_a": ["tab_i2a3_vl_cred_inad"],          # crédito inadimplente, aquisição com risco
    "inad_b": ["tab_i2b3_vl_cred_inad"],          # crédito inadimplente, aquisição sem risco
    "pdd":    ["tab_i2a11_vl_reducao_recup"],     # provisão (redução ao valor recuperável)
    "uni":    ["classe_unica"],                   # classe única (S) × multiclasse (N) — estrutura do fundo (arquivo tab_I)
}


def _fidc_meses(n=5):
    """Competências candidatas (AAAAMM), do mês passado para trás (o informe de um mês sai no mês seguinte)."""
    d = HOJE.replace(day=1)
    out = []
    for _ in range(n):
        d = (d - dt.timedelta(days=1)).replace(day=1)
        out.append(d.strftime("%Y%m"))
    return out


def _fidc_baixar():
    """Acha e baixa o zip do informe mensal de FIDC mais recente. Tenta a listagem do diretório e, se falhar, monta as URLs."""
    nomes = []
    try:
        r = baixar(URL_FIDC_DIR, tentativas=2, timeout=90, aceita_404=True)
        if r is not None:
            achados = sorted(set(re.findall(r"inf_mensal_fidc_(\d{4,6})\.zip", texto(r))), reverse=True)
            nomes = achados[:6]
    except Exception:  # noqa: BLE001
        pass
    if not nomes:                       # reserva: competências (AAAAMM) e anos (AAAA) prováveis
        nomes = _fidc_meses(6) + [str(HOJE.year), str(HOJE.year - 1)]
    for chave in nomes:
        r = baixar(URL_FIDC_ZIP.format(chave), aceita_404=True, timeout=300)
        if r is not None:
            return chave, r.content
    return None, None


def _fidc_col(nl, nomes):
    """Acha a coluna pelo nome EXATO (normalizado) — os nomes do informe de FIDC são precisos, não fragmentos."""
    rev = {v: k for k, v in nl.items()}
    for n in nomes:
        if n in rev:
            return rev[n]
    return None


@fonte("cvm_fidc")
def cvm_fidc():
    """Informe mensal de FIDC da CVM (formato Resolução 175, por classe de cotas): patrimônio, carteira de
    direitos creditórios, inadimplência e provisão de cada FIDC. Roda só quando há competência nova. Como um
    fundo pode ter várias classes, os valores são somados por CNPJ (visão do fundo). Fonte extra: nunca derruba
    o robô — se o layout não bater, grava o diagnóstico das colunas e mantém o dado anterior."""
    atual = ler_json("fidc.json", {})
    chave, conteudo = _fidc_baixar()
    if conteudo is None:
        return {"aviso": "informe mensal de FIDC não encontrado na CVM", "fidcs": len(atual.get("fundos") or {})}
    comptc_arq = chave if len(chave) == 6 else None
    if comptc_arq and atual.get("competencia") == comptc_arq and os.environ.get("FIDC") != "1":
        return {"mantido": comptc_arq, "fidcs": len(atual.get("fundos") or {})}

    fundos, colunas = {}, {}
    MONET = ("pl", "dc", "inad_a", "inad_b", "pdd")      # valores somados entre as classes do mesmo fundo
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        for nome in z.namelist():
            if not nome.lower().endswith(".csv"):
                continue
            with z.open(nome) as f:
                rd = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";")
                cab = rd.fieldnames or []
                colunas[nome] = cab[:80]
                nl = {c: norm(c).replace(" ", "_").replace("-", "_") for c in cab}
                col = {k: _fidc_col(nl, FIDC_COLS[k]) for k in FIDC_COLS}
                if not col["cnpj"] or not col["comptc"]:
                    continue
                for L in rd:
                    cnpj = re.sub(r"\D", "", (L.get(col["cnpj"]) or ""))
                    comptc = data_ymd(L.get(col["comptc"]) or "") or (comptc_arq and comptc_arq[:4] + "-" + comptc_arq[4:] + "-01")
                    if len(cnpj) != 14 or not comptc:
                        continue
                    g = fundos.setdefault(cnpj, {"cnpj": cnpj, "comptc": ""})
                    if comptc < g["comptc"]:
                        continue
                    if comptc > g["comptc"]:             # competência mais nova: zera os acumuladores
                        g.clear(); g.update(cnpj=cnpj, comptc=comptc)
                    if col["nome"] and not g.get("nome"):
                        nm = re.sub(r"\s+", " ", (L.get(col["nome"]) or "")).strip()
                        if nm:
                            g["nome"] = nm
                    if col["uni"] and "uni" not in g:    # classe única × multiclasse (atributo do fundo, no tab_I)
                        u = (L.get(col["uni"]) or "").strip().upper()
                        if u:
                            g["uni"] = u in ("S", "SIM", "1", "TRUE")
                    for k in MONET:
                        if col[k]:
                            v = num(L.get(col[k]))
                            if v is not None:
                                g[k] = round((g.get(k) or 0.0) + v, 2)

    fundos = {c: g for c, g in fundos.items() if g.get("pl")}
    if len(fundos) < FIDC_MIN:
        diag("cvm_fidc_colunas", URL_FIDC_ZIP.format(chave), erro="colunas por arquivo: " + json.dumps(colunas, ensure_ascii=False)[:60000])
        return {"aviso": f"layout do informe de FIDC não reconhecido: só {len(fundos)} fundos com patrimônio; ver diag/cvm_fidc_colunas",
                "fidcs": len(fundos)}

    com_inad = 0
    for g in fundos.values():
        dc = g.get("dc") or 0
        if dc > 0:
            g["inad"] = round(100 * ((g.get("inad_a") or 0) + (g.get("inad_b") or 0)) / dc, 2); com_inad += 1
            if g.get("pdd") is not None:
                g["pddPct"] = round(100 * g["pdd"] / dc, 2)
        for k in ("inad_a", "inad_b"):                   # campos auxiliares de soma, fora do arquivo final
            g.pop(k, None)

    comp = comptc_arq or max((g["comptc"][:7].replace("-", "") for g in fundos.values()), default="")
    diag("cvm_fidc_colunas", URL_FIDC_ZIP.format(chave), erro="colunas por arquivo: " + json.dumps(colunas, ensure_ascii=False)[:60000])
    gravar_json("fidc.json", {"geradoEm": AGORA.isoformat(timespec="seconds"),
                              "fonte": "CVM – Informe Mensal de FIDC", "competencia": comp,
                              "fundos": fundos})
    return {"competencia": comp, "fidcs": len(fundos), "com_inadimplencia": com_inad}


# ---------------------------------------------------------------- CVM: ofertas públicas de distribuição (Resolução 160)

URL_CVM_OFERTAS = "https://dados.cvm.gov.br/dados/OFERTA/DISTRIB/DADOS/oferta_distribuicao.zip"
OFERTA_CAMPOS = {   # nome no app: pedaços do nome da coluna no arquivo da CVM (o primeiro que aparecer)
    "nr": ["numero_requerimento", "numero_processo", "numero_registro"],
    "dreq": ["data_requerimento", "data_protocolo"], "dreg": ["data_registro", "data_deferimento", "data_concessao"],
    "denc": ["data_encerramento"], "status": ["status_requerimento", "status", "situacao"], "rito": ["rito"],
    "tipo": ["valor_mobiliario", "tipo_ativo", "tipo_valor_mobiliario"], "emissor": ["nome_emissor", "emissor"],
    "cnpj": ["cnpj_emissor"], "publico": ["publico_alvo"], "valor": ["valor_total", "montante", "volume"],
    "lider": ["nome_lider", "coordenador_lider"], "incent": ["titulo_incentivado"], "agencia": ["avaliador_risco"],
    "garantia": ["descricao_garantias"], "lastro": ["tipo_lastro"], "venc": ["data_vencimento", "vencimento"],
    "oferta": ["tipo_oferta"]}


def _coluna(cab, pedacos):
    cn = {c: norm(c).replace(" ", "_") for c in cab}
    for p in pedacos:
        for c, n in cn.items():
            if p in n:
                return c
    return None


@fonte("cvm_ofertas")
def cvm_ofertas(dias=180):
    """Ofertas públicas da Resolução CVM 160 (rito automático e ordinário) requeridas ou registradas nos últimos meses."""
    r = baixar(URL_CVM_OFERTAS, timeout=300)
    out, cols = [], {}
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        nome = next((n for n in z.namelist() if "160" in n and n.lower().endswith(".csv")), None)
        if not nome:
            raise RuntimeError("arquivo da Resolução 160 não encontrado: " + ", ".join(z.namelist())[:200])
        with z.open(nome) as f:
            rd = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";")
            cab = rd.fieldnames or []
            cols = {k: _coluna(cab, v) for k, v in OFERTA_CAMPOS.items()}
            corte = (HOJE - dt.timedelta(days=dias)).isoformat()
            for L in rd:
                o = {k: (L.get(c) or "").strip() for k, c in cols.items() if c}
                for k in ("dreq", "dreg", "denc", "venc"):
                    if o.get(k):
                        d = data_ymd(o[k][:10])
                        o[k] = d or o[k][:10]
                if max(o.get("dreq", ""), o.get("dreg", "")) < corte:
                    continue
                if o.get("valor"):
                    o["valor"] = num(o["valor"])
                o["cnpj"] = re.sub(r"\D", "", o.get("cnpj", ""))
                if o.get("garantia"):
                    o["garantia"] = o["garantia"][:140]
                out.append({k: v for k, v in o.items() if v not in ("", None)})
    out.sort(key=lambda o: max(o.get("dreq", ""), o.get("dreg", "")), reverse=True)
    gravar_json("ofertas_cvm.json", {"geradoEm": AGORA.isoformat(timespec="seconds"), "fonte": "CVM – ofertas públicas de distribuição (Resolução 160)",
                                     "colunas": {k: v for k, v in cols.items() if v}, "cabecalho": cab[:80], "ofertas": out[:3000]})
    return {"ofertas": len(out), "colunas_achadas": sum(1 for v in cols.values() if v)}


# ---------------------------------------------------------------- Fundos.NET: termos de securitização

URL_FNET_BUSCA = "https://fnet.bmfbovespa.com.br/fnet/publico/pesquisarGerenciadorDocumentosDados"
URL_FNET_DOC = "https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id={}"




_FNET_BASE = {"d": 0, "s": 0, "l": 200, "o[0][dataEntrega]": "desc", "idCategoriaDocumento": 0,
              "idTipoDocumento": 0, "idEspecieDocumento": 0}
FNET_VARIANTES = [
    dict(_FNET_BASE, paginaCertificados="true", cnpj="", tipoFundo="", situacao="", palavraChave="", administrador="",
         dataInicial="01/01/2000", dataFinal=HOJE.strftime("%d/%m/%Y")),
    dict(_FNET_BASE, paginaCertificados="true", cnpj=""),
    dict(_FNET_BASE, cnpj=""),
    dict(_FNET_BASE, cnpjFundo=""),
]
FNET_MODELO = [None]


def fnet_busca(params, nome_diag=None):
    r = S.get(URL_FNET_BUSCA, params=params, timeout=90,
              headers={"Referer": "https://fnet.bmfbovespa.com.br/fnet/publico/abrirGerenciadorDocumentosCVM",
                       "X-Requested-With": "XMLHttpRequest", "Accept": "application/json"})
    if nome_diag:
        diag(nome_diag, r.url, r)
    r.raise_for_status()
    j = r.json()
    return j.get("data", []), j.get("recordsTotal") or j.get("recordsFiltered") or 0


def eh_termo(d):
    txt = norm(" ".join(str(v) for v in d.values()))
    return "termo de securitiza" in txt or "termo" in norm(str(d.get("tipoDocumento", "")))


def pontuar(d, isin, cod, emissao, serie):
    txt = norm(" ".join(str(v) for v in d.values()))
    p = 0
    for alvo in (isin, cod):
        if alvo and norm(alvo) in txt:
            p += 10
    e = (emissao or "").lstrip("0")
    s_ = (serie or "").lstrip("0")
    if e and re.search(rf"\b{re.escape(e)}\s*(a|ª|o|º)?\s*(\(.*?\)\s*)?emiss", txt):
        p += 3
    if s_ and re.search(rf"\b{re.escape(s_)}\s*(a|ª)?\s*(\(.*?\)\s*)?s[eé]rie", txt):
        p += 2
    return p


URL_FNET_PAGINA = "https://fnet.bmfbovespa.com.br/fnet/publico/abrirGerenciadorDocumentosCertificadosCVM"


def fnet_categorias():
    """Códigos das categorias de documento: lê da página de busca ou, se ela não responder, descobre testando."""
    cats = ler_json("termos/categorias.json", {})
    if any("termo de securitiza" in k for k in cats):
        return cats
    for url in (URL_FNET_PAGINA, URL_FNET_PAGINA.replace("abrir", "pesquisar") + "?paginaCertificados=true"):
        try:
            r = S.get(url, timeout=150)
            diag("fnet_pagina", url, r)
            for val, nome in re.findall(r'<option[^>]*value="?(\d+)"?[^>]*>([^<]+)</option>', texto(r)):
                cats[norm(nome)] = int(val)
            if cats:
                break
        except Exception as e:  # noqa: BLE001
            diag("fnet_pagina", url, erro=e)
    if not any("termo de securitiza" in k for k in cats):
        # descoberta: pede 1 documento de cada código de categoria e lê o nome que volta
        for cid in range(1, 121):
            try:
                dados, _ = fnet_busca(dict(FNET_VARIANTES[0], l=1, idCategoriaDocumento=cid))
            except Exception:  # noqa: BLE001
                continue
            if dados:
                nome = norm(dados[0].get("categoriaDocumento", ""))
                if nome and nome not in cats:
                    cats[nome] = cid
            if sum(1 for k in cats if "termo de securitiza" in k) >= 2:
                break
    gravar_json("termos/categorias.json", cats)
    return cats


def ler_descricao(desc):
    """'OPEA CRI Emissão:362 Série(s):1 (+2) LOG COMMERCIAL 10/2024 BRAPCSCRIQK5' -> partes úteis."""
    d = norm(desc)
    m_e = re.search(r"emissao:\s*(\d+)", d)
    m_s = re.search(r"serie(?:\(s\))?:\s*(\d+)(?:\s*\(\+(\d+)\))?", d)
    ult = desc.strip().split()[-1].upper() if desc.strip() else ""
    return {
        "sec": d.split(" cri ")[0].split(" cra ")[0].split(" cr ")[0].strip(),
        "emissao": int(m_e.group(1)) if m_e else None,
        "serie_ini": int(m_s.group(1)) if m_s else None,
        "serie_fim": (int(m_s.group(1)) + int(m_s.group(2) or 0)) if m_s else None,
        "codigo": ult if re.fullmatch(r"[A-Z0-9]{10,12}", ult) else "",
    }


@fonte("fundosnet_termos")
def fundosnet_termos():
    """
    Índice com o termo de securitização (e aditamentos) de cada CRI e CRA, para o app mostrar o link
    na hora do cadastro. Varre a categoria 'Termo de Securitização' do Fundos.NET; na primeira vez varre
    tudo (aos poucos, se precisar de mais de uma execução) e depois só os documentos novos.
    """
    os.makedirs(os.path.join(DADOS, "termos"), exist_ok=True)
    estado = ler_json("termos/estado.json", {})
    docs = ler_json("termos/documentos_fnet.json", {})
    if estado.get("versao") != 3:
        estado, docs = {"versao": 3}, {}

    cats = fnet_categorias()
    alvo = {k: v for k, v in cats.items() if "termo de securitiza" in k}
    if not alvo:
        alvo = {"(sem filtro de categoria)": 0}
    limite = time.time() + 9 * 60
    novos = 0
    for nome_cat, id_cat in alvo.items():
        chave = f"cat_{id_cat}"
        st = estado.setdefault(chave, {"completo": False, "proximo": 0})
        inicio = 0 if st["completo"] else st["proximo"]
        pagina = inicio // 200
        total = None
        while time.time() < limite:
            params = dict(FNET_VARIANTES[0], s=pagina * 200, idCategoriaDocumento=id_cat)
            try:
                dados, total = fnet_busca(params, "fnet_termos_exemplo" if pagina == inicio // 200 else None)
            except Exception as e:  # noqa: BLE001
                diag("fnet_erro_" + chave, URL_FNET_BUSCA, erro=e)
                break
            conhecidos = 0
            for d in dados:
                cat = d.get("categoriaDocumento", "")
                if "termo de securitiza" not in norm(cat):
                    continue
                k = str(d.get("id"))
                if k in docs:
                    conhecidos += 1
                    continue
                docs[k] = {"desc": d.get("descricaoFundo", ""), "cat": cat, "entrega": d.get("dataEntrega", "")}
                novos += 1
            pagina += 1
            fim = len(dados) < 200 or (total and pagina * 200 >= total)
            if st["completo"] and dados and conhecidos == len(dados):
                break          # já completo e esta página só tem documentos conhecidos
            if fim:
                st["completo"], st["proximo"] = True, 0
                break
            st["proximo"] = pagina * 200
        st["total_no_site"] = total
    gravar_json("termos/documentos_fnet.json", docs)
    gravar_json("termos/estado.json", estado)

    # liga cada série ao termo e aos aditamentos
    por_codigo, por_emissao = {}, {}
    for k, d in docs.items():
        info = ler_descricao(d["desc"])
        item = {"id": int(k), "cat": d["cat"], "entrega": d["entrega"], "desc": d["desc"]}
        if info["codigo"]:
            por_codigo.setdefault(info["codigo"], []).append(item)
        if info["emissao"] is not None:
            por_emissao.setdefault((info["sec"].split(" ")[0], info["emissao"]), []).append((info, item))
    indice = {}
    for cod, reg in CRI_CRA.items():
        cands, conf = list(por_codigo.get(cod, [])) + list(por_codigo.get((reg.get("isin") or "").upper(), [])), "alta"
        if not cands:
            try:
                em, se = int(reg.get("emissao") or -1), int(reg.get("serie") or -1)
            except ValueError:
                em, se = -1, -1
            sec = norm(reg.get("securitizadora", "")).split(" ")[0] if reg.get("securitizadora") else ""
            for (sec_doc, em_doc), lst in por_emissao.items():
                if em_doc != em or not sec or not (sec.startswith(sec_doc[:4]) or sec_doc.startswith(sec[:4])):
                    continue
                for info, item in lst:
                    if info["serie_ini"] is None or info["serie_ini"] <= se <= info["serie_fim"]:
                        cands.append(item)
            conf = "media"
        if not cands:
            continue
        termos = [c for c in cands if not norm(c["cat"]).startswith("aditamento")]
        adit = [c for c in cands if norm(c["cat"]).startswith("aditamento")]
        base = (termos or adit)[0]
        indice[cod] = {
            "idFnet": base["id"], "url": f"https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id={base['id']}",
            "confianca": conf, "documento": base["cat"], "entrega": base["entrega"],
            "aditamentos": [{"id": a["id"], "url": f"https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id={a['id']}",
                             "entrega": a["entrega"]} for a in adit[:10]],
        }
    gravar_json("termos/indice.json", indice)
    completo = all(v.get("completo") for k, v in estado.items() if k.startswith("cat_"))
    return {"categorias": list(alvo), "documentos_no_indice": len(docs), "novos_agora": novos,
            "varredura_completa": completo, "series_com_termo": len(indice), "series_total": len(CRI_CRA)}



# ---------------------------------------------------------------- ANBIMA: CRI e CRA (taxas indicativas)

from html.parser import HTMLParser

URLS_ANBIMA_CRI = [
    "https://www.anbima.com.br/pt_br/informar/precos-e-indices/precos/taxas-de-cri-e-cra.htm",
    "https://www.anbima.com.br/pt_br/informar/precos-e-indices/precos/taxas-de-cri-e-cra/taxas-de-cri-e-cra.htm",
]


class _Tabelas(HTMLParser):
    """Junta todas as tabelas da página como listas de linhas de texto."""
    def __init__(self):
        super().__init__()
        self.tabelas, self._t, self._l, self._c = [], None, None, None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._t = []
        elif tag == "tr" and self._t is not None:
            self._l = []
        elif tag in ("td", "th") and self._l is not None:
            self._c = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._c is not None and self._l is not None:
            self._l.append(re.sub(r"\s+", " ", "".join(self._c)).strip())
            self._c = None
        elif tag == "tr" and self._l is not None and self._t is not None:
            if self._l:
                self._t.append(self._l)
            self._l = None
        elif tag == "table" and self._t is not None:
            self.tabelas.append(self._t)
            self._t = None

    def handle_data(self, data):
        if self._c is not None:
            self._c.append(data)


def cod_cri(c):
    """Código B3: CRI tem 10 caracteres (24A2720884); CRA começa com CRA (CRA0220060P).
    Tira só prefixos acrescentados à mão ("CRI 24A2720884", "CRA-CRA0220060P")."""
    c = re.sub(r"[^A-Z0-9]", "", (c or "").upper())
    c = re.sub(r"^CRA(?=CRA)", "", c)
    m = re.fullmatch(r"(?:CRI|CRA)(\d{2}[A-Z]\d{7})", c)
    return m.group(1) if m else c


@fonte("anbima_cri_cra")
def anbima_cri_cra():
    erros = []
    for url in URLS_ANBIMA_CRI:
        try:
            r = baixar(url, tentativas=2, timeout=180)
        except Exception as e:  # noqa: BLE001
            erros.append(str(e)[:200])
            continue
        diag("anbima_cri_cra", url, r)
        p = _Tabelas()
        p.feed(texto(r))
        papeis, ref = {}, None
        for t in p.tabelas:
            cab_i = next((i for i, L in enumerate(t[:5]) if any(norm(c) == "codigo" for c in L)), None)
            if cab_i is None:
                continue
            cab = [norm(c) for c in t[cab_i]]

            def ci(*nomes):
                return next((i for i, c in enumerate(cab) if any(n in c for n in nomes)), None)
            c_cod, c_ind, c_pu = cab.index("codigo"), ci("indicativa"), ci("pu") if "pu" in cab else None
            c_pu = cab.index("pu") if "pu" in cab else c_pu
            c_data, c_venc, c_idx = ci("data de referencia", "referencia"), ci("vencimento"), ci("indice", "correcao")
            c_par, c_dur, c_emi, c_risco = ci("% pu par", "pu par"), ci("duration"), ci("emissor"), ci("risco")
            for L in t[cab_i + 1:]:
                if len(L) <= c_cod:
                    continue
                cod = cod_cri(L[c_cod])
                if not cod:
                    continue
                g = lambda i: L[i] if i is not None and i < len(L) else ""  # noqa: E731
                d = data_dmy(g(c_data)) if g(c_data) else None
                ref = max(ref or "", d or "") or ref
                papeis[cod] = {"taxa": num(g(c_ind)), "pu": num(g(c_pu)), "puPar": num(g(c_par)),
                               "duration": num(g(c_dur)), "indice": g(c_idx), "venc": data_dmy(g(c_venc)) if g(c_venc) else None,
                               "emissor": g(c_emi), "risco": g(c_risco), "data": d, "codigoAnbima": L[c_cod]}
        if papeis:
            gravar_json("cri_cra_anbima.json", {"refDate": ref, "source": "ANBIMA – taxas de CRI e CRA",
                                                "geradoEm": AGORA.isoformat(timespec="seconds"), "papers": papeis})
            sem = sum(1 for v in papeis.values() if v["taxa"] is None)
            hist_taxas(papeis, ref)
            return {"data": ref, "papeis": len(papeis), "sem_taxa": sem}
        erros.append(f"{url}: nenhuma tabela com coluna Código ({len(p.tabelas)} tabelas na página)")
    raise RuntimeError("; ".join(erros))


# ---------------------------------------------------------------- Fundos.NET: texto integral dos termos

import base64
import shutil
import subprocess
import tempfile


def pdf_para_texto(conteudo):
    """Texto de todas as páginas, separadas por '\f'. Usa pdftotext (poppler); se faltar, pypdf."""
    with tempfile.TemporaryDirectory() as d:
        pdf = os.path.join(d, "doc.pdf")
        with open(pdf, "wb") as f:
            f.write(conteudo)
        if shutil.which("pdftotext"):
            subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", pdf, os.path.join(d, "doc.txt")],
                           check=True, timeout=180, capture_output=True)
            with open(os.path.join(d, "doc.txt"), encoding="utf-8", errors="replace") as f:
                return f.read()
        from pypdf import PdfReader  # noqa: PLC0415
        return "\f".join((pg.extract_text() or "") for pg in PdfReader(pdf).pages)


def fnet_pdf(id_doc):
    """O Fundos.NET às vezes entrega o PDF direto e às vezes em base64 (com ou sem aspas)."""
    r = baixar(URL_FNET_DOC.format(id_doc), tentativas=2, timeout=180,
               headers={"Referer": "https://fnet.bmfbovespa.com.br/fnet/publico/abrirGerenciadorDocumentosCVM"})
    c = r.content
    if c[:5] == b"%PDF-":
        return c
    t = c.strip().strip(b'"')
    try:
        b = base64.b64decode(t, validate=False)
        if b[:5] == b"%PDF-":
            return b
    except Exception:  # noqa: BLE001
        pass
    diag("fnet_documento_inesperado", URL_FNET_DOC.format(id_doc), r)
    raise RuntimeError(f"documento {id_doc} não é PDF ({r.headers.get('content-type', '')}, {len(c)} bytes)")


@fonte("fundosnet_textos")
def fundosnet_textos():
    """
    Baixa cada termo de securitização (e aditamentos) e lê o cronograma de pagamentos (o texto não é guardado).
    Ordem: os CRI/CRA precificados pela ANBIMA, depois os demais
    (mais recentes primeiro). Cada execução trabalha por no máximo ~8 minutos; o resto fica para a próxima.
    """
    indice = ler_json("termos/indice.json", {})
    feitos = ler_json("termos/textos.json", {})
    anb = ler_json("cri_cra_anbima.json", {}).get("papers", {})
    for v in feitos.values():  # registros antigos: o erro de PDF sem texto passa a valer como "escaneado"
        if not v.get("ok") and "sem texto" in str(v.get("erro", "")):
            v["escaneado"] = True

    def ids(cod):
        i = indice.get(cod) or indice.get(cod_cri(cod))
        if not i:
            return []
        return [i["idFnet"]] + [a["id"] for a in i.get("aditamentos", [])]

    fila, vistos = [], set()
    def por(lista, prio):
        for cod in lista:
            for i in ids(cod):
                if str(i) not in vistos:
                    vistos.add(str(i))
                    fila.append((prio, i))
    por(sorted(anb), 1)
    por(sorted(indice, key=lambda c: -indice[c]["idFnet"]), 2)

    # escaneados (imagem, sem texto) não têm como ser lidos: saem da fila de vez
    pend = [(p, i) for p, i in fila if not feitos.get(str(i), {}).get("ok") and not feitos.get(str(i), {}).get("escaneado")
            and feitos.get(str(i), {}).get("tentativas", 0) < 3]
    limite = time.time() + 10 * 60
    novos, erros, escaneados = 0, 0, 0
    from concurrent.futures import ThreadPoolExecutor  # noqa: PLC0415

    # documento -> séries que ele cobre (o mesmo termo costuma valer para várias séries)
    por_doc = {}
    for cod, ix in indice.items():
        for i in [ix["idFnet"]] + [a["id"] for a in ix.get("aditamentos", [])]:
            por_doc.setdefault(i, []).append(cod)
    cronos = ler_json("cri_cra_cronogramas.json", {})
    cvm = CRI_CRA or ler_json("cri_cra_cvm.json", {}).get("certificados", {})
    devs = ler_json("cri_cra_devedores.json", {}).get("devedores", {})

    def extrair_devedor(i, txt):
        """Devedor/cedente do lastro, lido do termo (heurística). O aditamento mais novo prevalece."""
        d = devedor.extrair(txt)
        if not d:
            return
        for cod in por_doc.get(i, []):
            velho = devs.get(cod)
            if velho and velho.get("docId", 0) > i:
                continue
            s = cvm.get(cod) or {}
            devs[cod] = {"nome": d.get("nome", ""), "cnpj": d.get("cnpj", ""), "via": d.get("via", ""),
                         "trecho": d.get("trecho", ""), "lastro": s.get("lastro", ""),
                         "detalheLastro": s.get("detalheLastro", ""), "docId": i,
                         "extraidoEm": AGORA.isoformat(timespec="seconds")}

    def extrair_cronogramas(i, txt):
        """Lê a tabela de pagamentos do termo para cada série do documento; o aditamento mais novo prevalece."""
        n = 0
        for cod in por_doc.get(i, []):
            s = dict(cvm.get(cod) or {})
            if not s:
                continue
            a = anb.get(cod) or {}
            s["vencAnbima"] = a.get("venc")
            try:
                r = cronograma.extrair(txt, s)
            except Exception:  # noqa: BLE001
                r = None
            if not r or "schedule" not in r:
                continue
            velho = cronos.get(cod)
            if velho and velho.get("docId", 0) > i:
                continue
            r.update({"docId": i, "entrega": (indice.get(cod) or {}).get("entrega", ""),
                      "url": f"https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id={i}",
                      "extraidoEm": AGORA.isoformat(timespec="seconds")})
            cronos[cod] = r
            n += 1
        return n

    def um(i):
        if time.time() > limite:
            return i, None, None
        try:
            txt = pdf_para_texto(fnet_pdf(i))
            if len(txt.strip()) < 500:
                return i, {"ok": False, "escaneado": True, "erro": "PDF sem texto (provavelmente escaneado)"}, None
            return i, {"ok": True, "paginas": txt.count("\f") + 1, "caracteres": len(txt)}, txt
        except Exception as e:  # noqa: BLE001
            return i, {"ok": False, "erro": str(e)[:200]}, None

    # 4 downloads ao mesmo tempo (o Fundos.NET aguenta bem; cada documento leva alguns segundos)
    lote = [i for _, i in pend][:1200]
    with ThreadPoolExecutor(max_workers=4) as ex:
        for i, res, txt in ex.map(um, lote):
            if res is None:
                continue
            if txt:
                res["cronogramas"] = extrair_cronogramas(i, txt)
                try:
                    extrair_devedor(i, txt)
                except Exception:  # noqa: BLE001
                    pass
            reg = feitos.setdefault(str(i), {})
            if res["ok"]:
                reg.update(res, em=AGORA.isoformat(timespec="seconds"))
                reg.pop("erro", None)
                novos += 1
            elif res.get("escaneado"):
                reg.update(ok=False, escaneado=True, erro=res["erro"], em=AGORA.isoformat(timespec="seconds"))
                escaneados += 1
            else:
                reg.update(ok=False, erro=res["erro"], tentativas=reg.get("tentativas", 0) + 1)
                erros += 1
    gravar_json("termos/textos.json", feitos)
    gravar_json("cri_cra_cronogramas.json", cronos)
    gravar_json("cri_cra_devedores.json", {"geradoEm": AGORA.isoformat(timespec="seconds"), "devedores": devs})
    total_ok = sum(1 for v in feitos.values() if v.get("ok"))
    # falha só quando o Fundos.NET não entregou nada (documentos escaneados não são falha da fonte)
    if pend and novos == 0 and erros and not escaneados:
        ult = next((v["erro"] for v in feitos.values() if not v.get("ok") and not v.get("escaneado")), "?")
        raise RuntimeError(f"nenhum termo baixado; último erro: {ult}")
    return {"novos_agora": novos, "erros_agora": erros, "escaneados_agora": escaneados,
            "escaneados_total": sum(1 for v in feitos.values() if v.get("escaneado")), "textos_total": total_ok, "series_com_cronograma": len(cronos), "documentos_na_fila": len(fila),
            "pendentes": max(0, len(pend) - novos)}

# ---------------------------------------------------------------- CVM: catálogo de todos os fundos

URL_CVM_CAD_175 = "https://dados.cvm.gov.br/dados/FI/CAD/DADOS/registro_fundo_classe.zip"
URL_CVM_CAD_FI = "https://dados.cvm.gov.br/dados/FI/CAD/DADOS/cad_fi.csv"


def ler_cadastro_fundos():
    """CNPJ -> {nome, tipo, admin}. Usa o cadastro novo (RCVM 175) e o antigo (cad_fi)."""
    cad = {}
    colunas = {}

    def absorver(linhas, origem):
        cab = None
        for L in linhas:
            if cab is None:
                cab = [norm(c) for c in L]
                colunas[origem] = cab
                c_cnpj = [i for i, c in enumerate(cab) if "cnpj" in c and not any(x in c for x in ("admin", "gestor", "auditor", "custod", "controlad"))]
                c_nome = next((i for i, c in enumerate(cab) if "denominacao" in c or c == "denom_social"), None)
                c_tipo = next((i for i, c in enumerate(cab) if c in ("tipo_classe", "classe", "classe_anbima", "tp_fundo", "tipo_fundo")
                               or "classificacao" in c), None)
                c_adm = next((i for i, c in enumerate(cab) if c in ("admin", "administrador") or ("admin" in c and "cnpj" not in c)), None)
                c_sit = next((i for i, c in enumerate(cab) if c in ("sit", "situacao")), None)
                continue
            if c_nome is None:
                return
            if c_sit is not None and c_sit < len(L) and "cancel" in norm(L[c_sit]):
                continue
            for ci in c_cnpj[:1]:
                if ci < len(L):
                    k = re.sub(r"[^0-9A-Z]", "", L[ci].upper())
                    if len(k) == 14:
                        reg = cad.setdefault(k, {})
                        reg.setdefault("n", L[c_nome].strip()[:120])
                        if c_tipo is not None and c_tipo < len(L) and L[c_tipo].strip():
                            reg.setdefault("t", L[c_tipo].strip()[:60])
                        if c_adm is not None and c_adm < len(L) and L[c_adm].strip():
                            reg.setdefault("a", L[c_adm].strip()[:80])

    try:
        r = baixar(URL_CVM_CAD_175, timeout=300)
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            for nome in sorted(z.namelist(), key=lambda n: ("subclasse" in n, "fundo" in n)):
                if nome.lower().endswith(".csv"):
                    with z.open(nome) as f:
                        absorver(csv.reader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";"), nome)
    except Exception as e:  # noqa: BLE001
        diag("cvm_cadastro_175", URL_CVM_CAD_175, erro=e)
    try:
        r = baixar(URL_CVM_CAD_FI, timeout=300)
        absorver(csv.reader(io.StringIO(texto(r)), delimiter=";"), "cad_fi.csv")
    except Exception as e:  # noqa: BLE001
        diag("cvm_cad_fi", URL_CVM_CAD_FI, erro=e)
    gravar_json("diag/cvm_cadastro_colunas.json", colunas)
    return cad


@fonte("cvm_catalogo_fundos")
def cvm_catalogo_fundos():
    """Todos os fundos com cota diária na CVM: nome, tipo, última cota e cotas de fim de mês."""
    anterior = ler_json("fundos_catalogo.json", {}).get("funds", {})
    serie = {}   # cnpj -> {data: cota}
    pl = {}
    meses = [(HOJE.replace(day=1) - dt.timedelta(days=1)).strftime("%Y%m"), HOJE.strftime("%Y%m")]
    lidos = 0
    for mes in meses:
        r = baixar(URL_CVM.format(mes), aceita_404=True, timeout=300)
        if r is None:
            continue
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            for nome in z.namelist():
                with z.open(nome) as f:
                    leitor = csv.reader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";")
                    cab = next(leitor)
                    c_cnpj = next(i for i, c in enumerate(cab) if c.startswith("CNPJ_FUNDO"))
                    c_sub = cab.index("ID_SUBCLASSE") if "ID_SUBCLASSE" in cab else None
                    c_data, c_cota = cab.index("DT_COMPTC"), cab.index("VL_QUOTA")
                    c_pl = cab.index("VL_PATRIM_LIQ") if "VL_PATRIM_LIQ" in cab else None
                    for L in leitor:
                        if c_sub is not None and c_sub < len(L) and L[c_sub].strip():
                            continue   # subclasses: fica a cota da classe
                        k = re.sub(r"[^0-9A-Z]", "", L[c_cnpj].upper())
                        cota = num(L[c_cota])
                        if len(k) != 14 or not cota:
                            continue
                        serie.setdefault(k, {})[L[c_data]] = cota
                        if c_pl is not None:
                            pl[k] = (L[c_data], num(L[c_pl]))
                        lidos += 1
    if not serie:
        raise RuntimeError("informe diário da CVM sem dados")
    cad = ler_cadastro_fundos()
    funds = {}
    for k, s_ in serie.items():
        datas = sorted(s_)
        fim_mes = {}
        for d in datas:
            fim_mes[d[:7]] = d
        pontos = sorted(set(list(fim_mes.values()) + datas[-5:]))
        q = [[d, s_[d]] for d in pontos]
        velho = anterior.get(k, {}).get("q", [])
        junt = {d: c for d, c in velho}
        junt.update({d: c for d, c in q})
        q = [[d, junt[d]] for d in sorted(junt)][-30:]
        reg = {"q": q}
        reg.update(cad.get(k, {}))
        if k in pl and pl[k][1]:
            reg["pl"] = round(pl[k][1])
        funds[k] = reg
    gravar_json("fundos_catalogo.json", {"geradoEm": AGORA.isoformat(timespec="seconds"), "source": "CVM – informe diário e cadastro de fundos", "funds": funds})
    # histórico de fins de mês (estado guardado no main; só meses completos) + carga inicial desde 2021
    hist = {}
    for f in glob.glob(os.path.join(DADOS, "fundos_hist", "*.json")):
        if not f.endswith("estado.json"):
            hist.update(ler_json(os.path.relpath(f, DADOS), {}))
    estado = ler_json("fundos_hist/estado.json", {"feitos": []})
    mes_atual = HOJE.strftime("%Y%m")

    def absorver_mes(series, mes):
        for k, s_ in series.items():
            ds = sorted(d for d in s_ if d.replace("-", "")[:6] == mes)
            if ds:
                hist.setdefault(k, {})[mes] = [ds[-1], s_[ds[-1]]]

    for mes in meses:
        if mes < mes_atual:
            absorver_mes(serie, mes)
            if mes not in estado["feitos"]:
                estado["feitos"].append(mes)
    pend, m = [], dt.date(2021, 1, 1)
    while m.strftime("%Y%m") < mes_atual:
        if m.strftime("%Y%m") not in estado["feitos"]:
            pend.append(m.strftime("%Y%m"))
        m = (m.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    limite_hist = time.time() + 6 * 60
    for mes in sorted(pend, reverse=True)[:10]:
        if time.time() > limite_hist:
            break
        try:
            r = baixar(URL_CVM.format(mes), aceita_404=True, timeout=300)
            if r is None:
                estado["feitos"].append(mes)     # mês sem arquivo mensal na CVM
                continue
            s_mes = {}
            with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                for nome in z.namelist():
                    with z.open(nome) as f:
                        leitor = csv.reader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";")
                        cab = next(leitor)
                        c_cnpj = next(i for i, c in enumerate(cab) if c.startswith("CNPJ_FUNDO"))
                        c_sub = cab.index("ID_SUBCLASSE") if "ID_SUBCLASSE" in cab else None
                        c_data, c_cota = cab.index("DT_COMPTC"), cab.index("VL_QUOTA")
                        for L in leitor:
                            if c_sub is not None and c_sub < len(L) and L[c_sub].strip():
                                continue
                            k = re.sub(r"[^0-9A-Z]", "", L[c_cnpj].upper())
                            cota = num(L[c_cota])
                            if len(k) == 14 and cota:
                                s_mes.setdefault(k, {})[L[c_data]] = cota
            absorver_mes(s_mes, mes)
            estado["feitos"].append(mes)
        except Exception as e:  # noqa: BLE001
            diag("cvm_hist_" + mes, URL_CVM.format(mes), erro=e)
    hist_fatias = {}
    for k, v in hist.items():
        hist_fatias.setdefault(k[:2], {})[k] = dict(sorted(v.items()))
    for pre, dados in hist_fatias.items():
        gravar_json(f"fundos_hist/{pre}.json", dados)
    estado["feitos"] = sorted(set(estado["feitos"]))
    gravar_json("fundos_hist/estado.json", estado)

    fatias = {}
    for k, v in funds.items():
        h = [x for _, x in sorted((hist.get(k) or {}).items())]
        q = {d: c for d, c in h}
        q.update({d: c for d, c in v.get("q", [])})
        v = dict(v, q=[[d, q[d]] for d in sorted(q)])
        fatias.setdefault(k[:2], {})[k] = v
    for pre, dados in fatias.items():
        gravar_json(f"fundos/{pre}.json", {"source": "CVM – informe diário e cadastro de fundos", "funds": dados})
    com_nome = sum(1 for v in funds.values() if v.get("n"))
    return {"fundos": len(funds), "com_nome": com_nome, "linhas": lidos,
            "historico_meses": len(estado["feitos"]), "historico_pendente": max(0, len(pend) - 10)}


# ---------------------------------------------------------------- principal

def rapido():
    """Execução intradiária (a cada 30 min): só o Tesouro Direto, que muda durante o dia."""
    mercado = ler_json("mercado.json", {})
    antes = (mercado.get("td") or {}).get("ALL")
    tesouro_direto_site(mercado)
    try:
        dolar = ler_json("dolar.json", {})
        if dolar.get("serie"):
            antes_b = json.dumps(dolar.get("boletins"))
            ptax_boletins(dolar)
            if json.dumps(dolar.get("boletins")) != antes_b:
                dolar["atualizadoEm"] = AGORA.isoformat(timespec="seconds")
                gravar_json("dolar.json", dolar)
                mercado["dolar"] = dolar_resumo(dolar)
                gravar_json("mercado.json", mercado)
            STATUS["bcb_dolar_ptax"] = {"ok": True, "em": AGORA.isoformat(timespec="seconds"), "boletins": len((dolar.get("boletins") or {}).get("lista", []))}
    except Exception as e:  # noqa: BLE001
        STATUS["bcb_dolar_ptax"] = {"ok": False, "em": AGORA.isoformat(timespec="seconds"), "erro": str(e)[:300]}
    if AGORA.hour * 60 + AGORA.minute >= 18 * 60 + 30 and HOJE.weekday() < 5:
        b3_futuros(max_novos=1, timeout=(10, 60), tentativas=1)      # ajustes do dia (saem no fim da tarde)
    st = ler_json("status.json", {"fontes": {}})
    st.setdefault("fontes", {}).update(STATUS)
    st["intradiario_em"] = AGORA.isoformat(timespec="seconds")
    td = mercado.get("td") or {}
    if STATUS.get("tesouro_direto_site", {}).get("via") and td.get("ALL"):
        td["hora"] = AGORA.strftime("%H:%M")
        td["coletadoEm"] = AGORA.isoformat(timespec="seconds")
        mercado["updatedAt"] = AGORA.isoformat(timespec="seconds")
        gravar_json("mercado.json", mercado)
        st["intradiario_mudou"] = antes != td["ALL"]
    gravar_json("status.json", st)
    print("Intradiário:", STATUS.get("tesouro_direto_site"))


# ---------------------------------------------------------------- ANBIMA: projeções de IPCA e IGP-M
# Consenso do Grupo Consultivo Macroeconômico da ANBIMA (o mesmo usado no VNA das NTN-B enquanto o IBGE não divulga o índice).
# A página monta a tabela pelo navegador (portal Lumis); o robô faz o mesmo pedido que a página faz.
URL_PROJ = "https://www.anbima.com.br/pt_br/informar/estatisticas/precos-e-indices/projecao-de-inflacao-gp-m.htm"
MESES_PT = {m: i + 1 for i, m in enumerate(["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
                                           "agosto", "setembro", "outubro", "novembro", "dezembro"])}


def _mes_pt(t):
    m = re.fullmatch(r"(?i)\s*([a-zç]+)\s+de\s+(\d{4})\s*", t or "")
    if not m or m.group(1).lower() not in MESES_PT:
        return None
    return f"{m.group(2)}-{MESES_PT[m.group(1).lower()]:02d}"


def _dia_br(t):
    m = re.fullmatch(r"\s*(\d{2})/(\d{2})/(\d{2,4})\s*", t or "")
    if not m:
        return None
    a = m.group(3)
    return f"{'20' + a if len(a) == 2 else a}-{m.group(2)}-{m.group(1)}"


def _pct(t):
    t = (t or "").strip()
    return None if t in ("", "-", "–") else num(t)


def html_celulas(html):
    """HTML → lista de textos das células/parágrafos, na ordem da página."""
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    t = re.sub(r"(?s)<[^>]+>", "|", t).replace("&nbsp;", " ")
    return [x.strip() for x in re.split(r"\s*\|[\s|]*", t) if x.strip()]


def ler_projecoes(cel):
    """Lê as tabelas de projeção (mês corrente, mês posterior e histórico × efetivo) de IGP-M e IPCA."""
    def bloco(ini, fim):
        try:
            i = next(k for k, x in enumerate(cel) if x.upper().startswith(ini))
        except StopIteration:
            return None, []
        j = next((k for k in range(i + 1, len(cel)) if any(cel[k].upper().startswith(f) for f in fim)), len(cel))
        return i, cel[i + 1:j]

    out = {}
    corte = next((k for k, x in enumerate(cel) if re.match(r"(?i)a coleta das informa\S+ para as proje\S+ do ipca", x)), None)
    partes = {"igpm": cel[:corte] if corte else [], "ipca": cel[corte:] if corte else []}
    for nome, C in partes.items():
        if not C:
            continue
        cel_ant, cel = cel, C
        r = {}
        i, b = bloco("PROJEÇÕES PARA O MÊS (", ["FONTE:", "PROJEÇÕES PARA O MÊS POSTERIOR"])
        if b:
            mes = _mes_pt(b[0].title())
            col = []
            k = 1 + next((n for n, x in enumerate(b[1:]) if x.lower().startswith("data de validade")), 3) + 1
            while k + 3 < len(b) and _mes_pt(b[k]) and _dia_br(b[k + 1]):
                col.append({"coleta": _mes_pt(b[k]), "d": _dia_br(b[k + 1]), "v": _pct(b[k + 2]), "val": _dia_br(b[k + 3])})
                k += 4
            r["mes"] = {"ref": mes, "coletas": col}
        i, b = bloco("PROJEÇÕES PARA O MÊS POSTERIOR", ["NO DIA DA", "QUANDO NÃO", "HISTÓRICO", "FONTE:"])
        if b:
            mes = _mes_pt(b[0].title())
            col, k = [], 1 + next((n for n, x in enumerate(b[1:]) if x.lower().startswith("projeção")), 2) + 1
            while k + 2 < len(b) and _mes_pt(b[k]) and _dia_br(b[k + 1]):
                col.append({"coleta": _mes_pt(b[k]), "d": _dia_br(b[k + 1]), "v": _pct(b[k + 2])})
                k += 3
            r["posterior"] = {"ref": mes, "coletas": col}
        i, b = bloco("HISTÓRICO DOS ÚLTIMOS 12 MESES", ["A COLETA DAS INFORMA", "FONTE:"])
        if b:
            k = next((n for n, x in enumerate(b) if re.search(r"(?i)efetivo", x)), -1) + 1
            hist, cur = [], None
            while k < len(b):
                m = _mes_pt(b[k])
                if m and k + 4 < len(b):
                    cur = {"ref": m, "efetivo": _pct(b[k + 4]), "coletas": [{"d": _dia_br(b[k + 1]), "v": _pct(b[k + 2]), "val": _dia_br(b[k + 3])}]}
                    hist.append(cur)
                    k += 5
                elif cur and k + 2 < len(b) and _dia_br(b[k]) and _dia_br(b[k + 2]):
                    cur["coletas"].append({"d": _dia_br(b[k]), "v": _pct(b[k + 1]), "val": _dia_br(b[k + 2])})
                    k += 3
                else:
                    break
            for h in hist:
                h["coletas"].sort(key=lambda c: c["d"] or "")
            r["historico"] = hist
        cel = cel_ant
        if r:
            out[nome] = r
    return out


@fonte("anbima_projecoes")
def anbima_projecoes():
    """Projeções ANBIMA de IPCA e IGP-M para o mês corrente e o seguinte, com o histórico de 12 meses (projeção × efetivo)."""
    from urllib.parse import quote
    r = baixar(URL_PROJ, tentativas=2, timeout=(10, 60), headers=UA_WEB)
    raw = texto(r)
    act = re.search(r'id="LumisPortalRenderInterfaceForm"[^>]*action="([^"]+)"', raw)
    ii = re.search(r"renderInterfaceInstance\(null,\s*'([0-9A-F]+)'", raw)
    if not act or not ii:
        raise RuntimeError("página de projeções da ANBIMA mudou (não achei o pedido da tabela)")
    u = "https://www.anbima.com.br/" + act.group(1).replace("&amp;", "&").lstrip("./") + "&lumScript=1&lumRenderII=" + ii.group(1) + "&lumReferer=" + quote(URL_PROJ, safe="")
    q = baixar(u, tentativas=2, timeout=(10, 60), dados="lumPrevParams=&lumNewParams=&lumReplIntfState=",
               headers={**UA_WEB, "Content-Type": "application/x-www-form-urlencoded", "Referer": URL_PROJ})
    P = ler_projecoes(html_celulas(texto(q)))
    ip = P.get("ipca") or {}
    if not (ip.get("mes") or {}).get("coletas") or not ip.get("historico"):
        raise RuntimeError("tabela de projeções do IPCA sem dados (formato mudou?)")
    gravar_json("projecoes_inflacao.json", {"fonte": "ANBIMA – Grupo Consultivo Permanente Macroeconômico", "url": URL_PROJ,
                                            "atualizadoEm": AGORA.isoformat(timespec="seconds"), **P})
    ult = lambda b: next((c for c in reversed((b or {}).get("coletas") or []) if c.get("v") is not None), {})
    return {"ipca_mes": [ip["mes"]["ref"], ult(ip["mes"]).get("v")], "ipca_posterior": [(ip.get("posterior") or {}).get("ref"), ult(ip.get("posterior")).get("v")],
            "historico": len(ip["historico"]), "igpm": bool(P.get("igpm"))}


FONTES_AVULSAS = {"b3_futuros": lambda m: b3_futuros(), "dolar_fundamentos": lambda m: dolar_fundamentos(),
                  "bcb_dolar": lambda m: bcb_dolar(m), "inflacao": lambda m: inflacao_detalhe(), "ima": lambda m: anbima_ima(),
                  "credito": lambda m: credito_spreads(), "curva_hist": lambda m: anbima_curva_hist(),
                  "fluxo": lambda m: fluxo_estrangeiro(), "ofertas": lambda m: cvm_ofertas(), "cri_cra": lambda m: cvm_cri_cra(),
                  "fidc": lambda m: cvm_fidc(), "projecoes": lambda m: anbima_projecoes()}


def avulsas(nomes):
    """Roda só as fontes indicadas (ex.: --so b3_futuros,ima) e junta o resultado ao status.json."""
    mercado = ler_json("mercado.json", {})
    for n in nomes:
        if n in FONTES_AVULSAS:
            FONTES_AVULSAS[n](mercado)
        else:
            print("fonte desconhecida:", n)
    if mercado:
        gravar_json("mercado.json", mercado)
    st = ler_json("status.json", {"fontes": {}})
    st.setdefault("fontes", {}).update(STATUS)
    st["avulsas_em"] = AGORA.isoformat(timespec="seconds")
    gravar_json("status.json", st)
    for k, v in STATUS.items():
        print(k, json.dumps(v, ensure_ascii=False)[:600])


def main():
    if "--rapido" in sys.argv:
        return rapido()
    if "--so" in sys.argv:
        return avulsas(sys.argv[sys.argv.index("--so") + 1].split(","))
    mercado = ler_json("mercado.json", {})
    anbima_publicos(mercado)
    tesouro_direto(mercado)        # Tesouro Transparente: histórico (pode atrasar alguns dias)
    tesouro_direto_site(mercado)   # site do Tesouro Direto: dados do dia, quando disponível
    anbima_curva(mercado)
    anbima_curva_hist()
    bcb(mercado)
    bcb_dolar(mercado)
    b3_futuros()
    dolar_fundamentos()
    fluxo_estrangeiro()
    ipca(mercado)
    anbima_debentures()
    credito_spreads()
    inflacao_detalhe()
    anbima_projecoes()
    anbima_ima()
    snd_catalogo()
    snd_negocios()
    anbima_cri_cra()
    cvm_cri_cra()
    cvm_fidc()
    cvm_ofertas()
    fundosnet_termos()
    cvm_catalogo_fundos()
    fundosnet_textos()             # por último: usa o tempo que sobrar

    if mercado:
        mercado["updatedAt"] = AGORA.isoformat(timespec="seconds")
        mercado["status"] = "ok" if all(v["ok"] for v in STATUS.values()) else "parcial"
        mercado["statusAt"] = mercado["updatedAt"]
        gravar_json("mercado.json", mercado)
    gravar_json("status.json", {"rodou_em": AGORA.isoformat(timespec="seconds"), "fontes": STATUS})

    falhas = [k for k, v in STATUS.items() if not v["ok"]]
    graves = falhas_graves()
    if falhas:
        print("Fontes com erro:", ", ".join(f"{k} ({STATUS[k].get('seguidas', 1)}ª seguida)" for k in falhas))
    if graves:
        print(f"Falhando há {FALHAS_TOLERADAS} execuções ou mais:", ", ".join(graves))
        sys.exit(1)
    print("Tudo certo." if not falhas else "Concluído com fontes temporariamente fora; o app segue com o último dado válido.")


if __name__ == "__main__":
    main()
