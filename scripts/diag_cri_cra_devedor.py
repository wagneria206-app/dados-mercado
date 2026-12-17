#!/usr/bin/env python3
"""Diagnóstico (roda UMA vez, no servidor): descobre se o devedor dos CRI/CRA está
disponível de forma estruturada.

Não altera nada, não grava nada — só baixa e imprime um relatório.

Parte A: baixa o informe mensal de securitizadoras da CVM (CRI e CRA), que o robô
         já usa, e lista TODOS os CSVs do ZIP e as colunas de cada um, marcando
         qualquer coluna que pareça identificar o devedor/cedente/lastro.
Parte B: se existir o índice de termos que o robô monta (data/termos/indice.json),
         baixa alguns termos de securitização e tenta achar o devedor por regex,
         para medir se a extração a partir do termo é viável.

Uso no servidor:
    python3 scripts/diag_cri_cra_devedor.py
    # ou, para apontar a pasta de dados do robô (onde está termos/indice.json):
    python3 scripts/diag_cri_cra_devedor.py /caminho/para/dados
"""
import io
import json
import os
import re
import sys
import urllib.request
import zipfile

URL = "https://dados.cvm.gov.br/dados/SECURIT/DOC/INF_MENSAL_{T}/DADOS/inf_mensal_{t}_{ano}.zip"
UA = {"User-Agent": "Mozilla/5.0 (wf-diagnostico)"}

# padrões de coluna que sugerem o DEVEDOR (e não a securitizadora/emissora)
ALVO = re.compile(r"(?i)devedor|cedente|sacado|coobrig|origin(a|ador)|credito|cr[eé]dito|lastro|cpf|cnpj")
SECURIT = re.compile(r"(?i)emissora|securit|companhia")


def baixar(url, timeout=300):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def parte_a():
    print("=" * 70)
    print("PARTE A — CSVs e colunas do informe mensal da CVM (CRI e CRA)")
    print("=" * 70)
    import datetime as dt
    anos = [dt.date.today().year, dt.date.today().year - 1]
    for tipo in ("CRI", "CRA"):
        print(f"\n######## {tipo} ########")
        conteudo = None
        for ano in anos:
            url = URL.format(T=tipo, t=tipo.lower(), ano=ano)
            try:
                conteudo = baixar(url)
                print(f"  baixado: {url}  ({len(conteudo)} bytes)")
                break
            except Exception as e:  # noqa: BLE001
                print(f"  falhou {url}: {e}")
        if not conteudo:
            print("  >> não consegui baixar o ZIP")
            continue
        try:
            z = zipfile.ZipFile(io.BytesIO(conteudo))
        except Exception as e:  # noqa: BLE001
            print(f"  >> ZIP inválido: {e}")
            continue
        nomes = [n for n in z.namelist() if n.lower().endswith(".csv")]
        print(f"  {len(nomes)} CSVs no ZIP:")
        for n in sorted(nomes):
            print(f"    - {n}")
        # tipos de arquivo (geral, classe, ativo, credito, ...): agrupa pelo miolo do nome
        tipos = sorted({re.sub(r"_?\d{4,6}", "", os.path.basename(n).lower()).replace(".csv", "") for n in nomes})
        print(f"  tipos de arquivo: {tipos}")
        # abre UM csv de cada tipo e mostra as colunas, marcando candidatas a devedor
        vistos = set()
        for n in sorted(nomes):
            t = re.sub(r"_?\d{4,6}", "", os.path.basename(n).lower()).replace(".csv", "")
            if t in vistos:
                continue
            vistos.add(t)
            try:
                with z.open(n) as f:
                    cab = f.readline().decode("latin-1", "replace").strip()
            except Exception as e:  # noqa: BLE001
                print(f"  !! erro lendo {n}: {e}")
                continue
            cols = [c.strip().strip('"') for c in cab.split(";")]
            print(f"\n  >>> {t}  ({len(cols)} colunas)")
            for c in cols:
                marca = ""
                if ALVO.search(c) and not SECURIT.search(c):
                    marca = "   <<<<< CANDIDATA A DEVEDOR/LASTRO"
                elif SECURIT.search(c):
                    marca = "   (securitizadora)"
                print(f"      {c}{marca}")


def parte_b(dados):
    print("\n" + "=" * 70)
    print("PARTE B — extração do devedor a partir do termo de securitização")
    print("=" * 70)
    idx_path = os.path.join(dados, "termos", "indice.json")
    if not os.path.exists(idx_path):
        print(f"  (pulando: não achei {idx_path} — rode no servidor, apontando a pasta de dados do robô)")
        return
    try:
        idx = json.load(open(idx_path, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"  erro lendo o índice: {e}")
        return
    itens = list(idx.items()) if isinstance(idx, dict) else list(enumerate(idx))
    print(f"  {len(itens)} termos no índice; testando os 6 primeiros com link:")
    rx_dev = re.compile(r'(?i)"?(devedora?|cedente)"?\s*[:\-]?\s*([A-ZÀ-Ý][^\n;,.]{4,70})')
    rx_cnpj = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
    testados = 0
    for k, v in itens:
        link = v.get("link") or v.get("url") or v.get("termo") if isinstance(v, dict) else None
        if not link:
            continue
        if testados >= 6:
            break
        testados += 1
        print(f"\n  [{k}] {link}")
        try:
            raw = baixar(link, timeout=120)
            txt = raw.decode("latin-1", "replace")
            txt = re.sub(r"<[^>]+>", " ", txt)  # tira tags se for html
            devs = rx_dev.findall(txt)[:3]
            cnpjs = sorted(set(rx_cnpj.findall(txt)))[:6]
            print(f"      possíveis devedores: {[d[1].strip() for d in devs] or '—'}")
            print(f"      CNPJs encontrados:   {cnpjs or '—'}")
        except Exception as e:  # noqa: BLE001
            print(f"      erro: {e}")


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
    print("\nFim. Copie este relatório e me mande.")
