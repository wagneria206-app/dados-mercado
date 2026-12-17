#!/usr/bin/env python3
"""Diagnóstico (roda UMA vez, no servidor): de onde tirar a saúde/estrutura e o
devedor dos CRI/CRA. Não altera nada, só baixa e imprime.

Uso:
    python3 scripts/diag_cri_cra_devedor.py            # só a CVM
    python3 scripts/diag_cri_cra_devedor.py /srv/wf/dados   # tenta também os termos
"""
import io
import json
import os
import re
import sys
import urllib.request
import zipfile
import datetime as dt

URL = "https://dados.cvm.gov.br/dados/SECURIT/DOC/INF_MENSAL_{T}/DADOS/inf_mensal_{t}_{ano}.zip"
UA = {"User-Agent": "Mozilla/5.0 (wf-diagnostico)"}

# devedor "de verdade" (não prestador de serviço): exclui fiduciário, custodiante, agência, securitizadora
DEVEDOR = re.compile(r"(?i)devedor|cedente|sacado|coobrig|originador")
PRESTADOR = re.compile(r"(?i)fiduciari|custodiante|classificador|emissora|securit|agente")
# colunas de estrutura/qualidade que valem a pena puxar para o painel
ESTRUTURA = re.compile(r"(?i)lastro|sobrecolat|retenc|revolv|segmento|cadeia|classificador|patrimonio|desempenho|situacao|garantia")
# colunas cujos VALORES queremos ver (amostra), para saber se nomeiam o devedor
AMOSTRA = ["tipo_lastro", "detalhamento_lastro", "nome_emissao", "especificacao_tipo_segmento",
           "cadeia_producao", "agencia_classificadora", "sobrecolateralizacao", "desempenho_emissao"]


def baixar(url, timeout=300):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def tipo_arquivo(nome):
    return re.sub(r"_?\d{4,6}", "", os.path.basename(nome).lower()).replace(".csv", "")


def ler_csv(z, nome, limite=None):
    """Gera (cabecalho:list, linhas:list[list]) de um CSV do ZIP (latin-1, ;)."""
    with z.open(nome) as f:
        raw = io.TextIOWrapper(f, encoding="latin-1", errors="replace")
        cab = [c.strip().strip('"') for c in raw.readline().strip().split(";")]
        linhas = []
        for i, L in enumerate(raw):
            if limite is not None and i >= limite:
                break
            linhas.append([c.strip().strip('"') for c in L.rstrip("\n").split(";")])
    return cab, linhas


def parte_a():
    print("=" * 72)
    print("PARTE A — arquivos, colunas de devedor/estrutura, e AMOSTRAS de valores")
    print("=" * 72)
    for tipo in ("CRI", "CRA"):
        print(f"\n################################  {tipo}  ################################")
        conteudo = None
        for ano in (dt.date.today().year, dt.date.today().year - 1):
            try:
                conteudo = baixar(URL.format(T=tipo, t=tipo.lower(), ano=ano))
                print(f"  ok: inf_mensal_{tipo.lower()}_{ano}.zip ({len(conteudo)} bytes)")
                break
            except Exception as e:  # noqa: BLE001
                print(f"  falhou {ano}: {e}")
        if not conteudo:
            continue
        z = zipfile.ZipFile(io.BytesIO(conteudo))
        csvs = [n for n in z.namelist() if n.lower().endswith(".csv")]
        tipos = sorted({tipo_arquivo(n) for n in csvs})
        print(f"  tipos de arquivo no ZIP: {tipos}")

        # para cada tipo de arquivo, marca colunas de devedor e de estrutura
        for t in tipos:
            alvo = next((n for n in csvs if tipo_arquivo(n) == t), None)
            if not alvo:
                continue
            cab, _ = ler_csv(z, alvo, limite=0)
            dev = [c for c in cab if DEVEDOR.search(c) and not PRESTADOR.search(c)]
            est = [c for c in cab if ESTRUTURA.search(c) and not PRESTADOR.search(c)]
            print(f"\n  >>> {t}  ({len(cab)} colunas)")
            print(f"      DEVEDOR (colunas):   {dev or '— nenhuma coluna explícita de devedor —'}")
            print(f"      ESTRUTURA (colunas): {est or '—'}")

        # AMOSTRAS: abre o *_geral_* e mostra valores das colunas-chave em algumas linhas
        geral = next((n for n in csvs if "_geral_" in n.lower()), None)
        if geral:
            cab, linhas = ler_csv(z, geral, limite=8)
            idx = {c.lower(): i for i, c in enumerate(cab)}
            print(f"\n  >>> AMOSTRAS de {tipo_arquivo(geral)} (até 8 linhas):")
            for li, L in enumerate(linhas):
                print(f"      --- linha {li} ---")
                for col in AMOSTRA:
                    j = idx.get(col)
                    if j is not None and j < len(L):
                        val = L[j][:90]
                        if val:
                            print(f"        {col} = {val}")


def parte_b(dados):
    print("\n" + "=" * 72)
    print("PARTE B — devedor a partir do termo de securitização (opcional)")
    print("=" * 72)
    cand = [os.path.join(dados, "termos", "indice.json"),
            os.path.join(dados, "data", "termos", "indice.json"),
            os.path.join(dados, "site", "data", "termos", "indice.json")]
    idx_path = next((p for p in cand if os.path.exists(p)), None)
    if not idx_path:
        print(f"  (pulando: não achei termos/indice.json em {cand})")
        return
    print(f"  usando {idx_path}")
    try:
        idx = json.load(open(idx_path, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"  erro lendo índice: {e}")
        return
    itens = list(idx.items()) if isinstance(idx, dict) else list(enumerate(idx))
    rx_dev = re.compile(r'(?i)(devedora?|cedente)\b[^\n]{0,80}')
    rx_cnpj = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
    n = 0
    for k, v in itens:
        link = (v.get("link") or v.get("url") or v.get("termo")) if isinstance(v, dict) else None
        if not link or n >= 5:
            continue
        n += 1
        try:
            txt = re.sub(r"<[^>]+>", " ", baixar(link, timeout=120).decode("latin-1", "replace"))
            devs = [m.strip()[:90] for m in rx_dev.findall(txt)[:2]]
            cnpjs = sorted(set(rx_cnpj.findall(txt)))[:6]
            print(f"\n  [{k}] devedores≈{devs or '—'} | CNPJs≈{cnpjs or '—'}")
        except Exception as e:  # noqa: BLE001
            print(f"  [{k}] erro: {e}")


if __name__ == "__main__":
    dados = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("WF_DADOS", "data")
    try:
        parte_a()
    except Exception as e:  # noqa: BLE001
        print("ERRO parte A:", e)
    try:
        parte_b(dados)
    except Exception as e:  # noqa: BLE001
        print("ERRO parte B:", e)
    print("\nFim. Copie o relatório (ou fotografe as AMOSTRAS) e me mande.")
