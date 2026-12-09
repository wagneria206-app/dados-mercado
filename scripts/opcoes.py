"""Robô de opções de ações (B3): volatilidade implícita no dinheiro e relação entre puts e calls.

Fontes (arquivos públicos diários da B3, os mesmos que o robô de ativos já usa):
  InstrumentsConsolidatedFile    cadastro: tipo da opção (OptnTp), preço de exercício (ExrcPric), vencimento (XprtnDt),
                                 ativo objeto (UndrlygTckrSymb1 ou Asst)
  TradeInformationConsolidatedFile  negócios do dia: último preço (LastPric), volume financeiro (NtlFinVol)

Para cada ação com opções negociadas: volatilidade implícita (Black-Scholes) da call e da put mais próximas do
dinheiro no primeiro vencimento com pelo menos 7 dias corridos, e volume financeiro de puts ÷ calls. Guarda o
histórico dos últimos 250 pregões em opcoes.json. Os nomes dos campos encontrados ficam em estado.json.

Uso: python scripts/opcoes.py <entrada> <saída>
"""
import datetime as dt
import math
import time
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ativos as AT  # noqa: E402  (b3_arquivo, num_b3)
import fundos as FU  # noqa: E402  (gravar, ler_json)

HIST = 250
JURO = float(os.environ.get("JURO_OPCOES", "0.14"))   # taxa livre de risco ao ano (aproximação pela Selic)


def ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs(tipo, s, k, t, r, v):
    if t <= 0 or v <= 0:
        return max(0.0, s - k) if tipo == "C" else max(0.0, k - s)
    d1 = (math.log(s / k) + (r + v * v / 2) * t) / (v * math.sqrt(t))
    d2 = d1 - v * math.sqrt(t)
    if tipo == "C":
        return s * ncdf(d1) - k * math.exp(-r * t) * ncdf(d2)
    return k * math.exp(-r * t) * ncdf(-d2) - s * ncdf(-d1)


def vol_implicita(tipo, preco, s, k, t, r):
    lo, hi = 0.01, 3.0
    if not (bs(tipo, s, k, t, r, lo) <= preco <= bs(tipo, s, k, t, r, hi)):
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        if bs(tipo, s, k, t, r, mid) < preco:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def tipo_opcao(x):
    t = (x.get("OptnTp") or x.get("OptnStyl") or "").upper()
    if t.startswith("C"):
        return "C"
    if t.startswith("P"):
        return "P"
    return None


JANELA = 20          # pregões para trás que o robô completa (cobre o servidor parado por algumas semanas)
LIMITE_S = 40 * 60   # tempo máximo por execução; o que faltar fica para a próxima


def calcular_dia(dia, cad, neg, H):
    """Grava em H o registro de cada ação com opções negociadas no pregão `dia`; devolve quantas ações."""
    N = {x.get("TckrSymb", "").strip(): x for x in neg}
    preco = {t: AT.num_b3(x.get("LastPric")) or AT.num_b3(x.get("TradAvrgPric")) for t, x in N.items()}
    # ativo objeto pelo código-raiz (Asst), quando o cadastro não traz o código da ação: a ação mais negociada da raiz
    melhor = {}
    for x in cad:
        cat = (x.get("SctyCtgyNm") or "").upper()
        t = (x.get("TckrSymb") or "").strip()
        if ("SHARES" in cat or "UNIT" in cat) and t in N:
            v = AT.num_b3(N[t].get("NtlFinVol")) or 0
            a = (x.get("Asst") or t[:4]).strip()
            if v > melhor.get(a, ("", -1))[1]:
                melhor[a] = (t, v)
    por = {}
    for x in cad:
        if "OPTION" not in (x.get("SctyCtgyNm") or "").upper():
            continue
        tp = tipo_opcao(x)
        k = AT.num_b3(x.get("ExrcPric"))
        venc = (x.get("XprtnDt") or "")[:10]
        obj = (x.get("UndrlygTckrSymb1") or "").strip().upper() or melhor.get((x.get("Asst") or "").strip(), ("", 0))[0]
        t = (x.get("TckrSymb") or "").strip()
        if not tp or not k or not venc or not obj or t not in N:
            continue
        p = preco.get(t)
        vol = AT.num_b3(N[t].get("NtlFinVol")) or 0
        if not p or vol <= 0:
            continue
        por.setdefault(obj, []).append((tp, k, venc, p, vol))
    iso = dia.isoformat()
    n = 0
    for obj, L in por.items():
        s = preco.get(obj)
        if not s:
            continue
        vc = sum(v for tp, *_, v in L if tp == "C")
        vp = sum(v for tp, *_, v in L if tp == "P")
        vencs = sorted({x[2] for x in L if (dt.date.fromisoformat(x[2]) - dia).days >= 7})
        ivc = ivp = None
        if vencs:
            v0 = vencs[0]
            t = (dt.date.fromisoformat(v0) - dia).days / 365.0
            for tp in ("C", "P"):
                cand = sorted((abs(k / s - 1), k, p) for x_tp, k, venc, p, _ in L if x_tp == tp and venc == v0)
                if cand and cand[0][0] <= 0.1:
                    iv = vol_implicita(tp, cand[0][2], s, cand[0][1], t, JURO)
                    if tp == "C":
                        ivc = iv
                    else:
                        ivp = iv
        reg = [iso, round(ivc * 100, 1) if ivc else None, round(ivp * 100, 1) if ivp else None, round(vp / vc, 2) if vc else None, round(vc + vp)]
        H[obj] = sorted([x for x in (H.get(obj) or []) if x[0] != iso] + [reg])[-HIST:]
        n += 1
    return n


def principal():
    ent, sai = sys.argv[1], sys.argv[2]
    os.makedirs(sai, exist_ok=True)
    velho = FU.ler_json(os.path.join(ent, "opcoes.json"), {}) or {}
    H = velho.get("t") or {}
    feitos = set(velho.get("dias") or []) | {x[0] for L in H.values() for x in L}
    vazios = dict(velho.get("vazios") or {})   # dia sem arquivo (feriado): tenta no máximo 2 vezes
    diag, novos, campos = {}, [], None
    fim = time.time() + LIMITE_S
    d, pregoes = dt.date.today(), []
    while len(pregoes) < JANELA:
        d -= dt.timedelta(days=1)
        if d.weekday() < 5:
            pregoes.append(d)
    for dia in sorted(pregoes):   # do mais antigo para o mais recente
        iso = dia.isoformat()
        if iso in feitos or vazios.get(iso, 0) >= 2:
            continue
        if time.time() > fim:
            diag[iso] = "fica para a próxima execução (limite de tempo)"
            continue
        try:
            cad = AT.b3_arquivo("InstrumentsConsolidatedFile", iso)
            neg = AT.b3_arquivo("TradeInformationConsolidatedFile", iso) if cad else None
        except Exception as e:  # noqa: BLE001
            diag[iso] = str(e)[:150]
            continue
        if not (cad and neg):
            vazios[iso] = vazios.get(iso, 0) + 1
            diag[iso] = "sem arquivo" + (f" ({AT.B3_MOTIVO})" if AT.B3_MOTIVO else "")
            continue
        campos = campos or {"campos_cadastro": sorted(cad[0].keys()), "campos_negocios": sorted(neg[0].keys())}
        diag[iso] = {"acoes_com_opcoes": calcular_dia(dia, cad, neg, H)}
        feitos.add(iso)
        novos.append(iso)
        del cad, neg
    if not H:
        # Sem histórico e sem nenhum pregão novo (ex.: arquivos da B3 indisponíveis). Não derruba o serviço nem
        # apaga dado bom: registra o diagnóstico e sai em paz. O app já sinaliza dados desatualizados sozinho.
        FU.gravar(os.path.join(sai, "estado.json"), {"geradoEm": dt.datetime.now().isoformat(timespec="seconds"),
                  "dia": None, "novos": [], "acoes_com_opcoes": 0,
                  "aviso": "nenhum pregão disponível nesta execução (arquivos da B3 indisponíveis); dado anterior mantido",
                  "diag": {**diag, **(campos or {})}})
        print("opções: nenhum pregão disponível nesta execução; diag:", str(diag)[:300])
        return
    corte = (dt.date.today() - dt.timedelta(days=60)).isoformat()
    dias = sorted(x for x in feitos if x)[-HIST:]
    ult = max((L[-1][0] for L in H.values() if L), default=None)
    out = {"geradoEm": dt.datetime.now().isoformat(timespec="seconds"), "dt": ult, "dias": dias,
           "vazios": {k: v for k, v in vazios.items() if k >= corte},
           "cols": ["data", "vol_implicita_call", "vol_implicita_put", "puts_sobre_calls", "volume_opcoes"], "t": H,
           "fonte": "B3: cadastro de instrumentos e negócios do dia (opções de ações); volatilidade implícita pelo modelo de Black-Scholes"}
    FU.gravar(os.path.join(sai, "opcoes.json"), out)
    FU.gravar(os.path.join(sai, "estado.json"), {"geradoEm": out["geradoEm"], "dia": ult, "novos": novos,
                                                 "acoes_com_opcoes": sum(1 for L in H.values() if L and L[-1][0] == ult),
                                                 "diag": {**diag, **(campos or {})}})
    print("opções: dias novos", novos, "; último pregão", ult)

if __name__ == "__main__":
    principal()
