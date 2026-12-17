"""Extração do DEVEDOR (e cedente) do lastro de um CRI/CRA a partir do texto integral
do termo de securitização (o mesmo texto que o cronograma já usa).

Heurística, não infalível: o termo define o devedor de forma bem padronizada
('... ("Devedora")', 'Lastreados em ... emitidas/cedidos pela EMPRESA'). Guardamos
também um trecho cru para refinar depois com os casos reais.
"""
import re

_ASPAS = {0x201c: '"', 0x201d: '"', 0x2018: "'", 0x2019: "'", 0x00b4: "'", 0x0060: "'"}
_SUF = r"(?:S\.?\s?/?\s?A\.?|LTDA\.?|S/A|PARTICIPA[ÇC][ÕO]ES(?:\s+S\.?A\.?)?|EMPREENDIMENTOS(?:\s+E\s+PARTICIPA[ÇC][ÕO]ES)?(?:\s+S\.?A\.?)?|INSTITUI[ÇC][ÃA]O\s+DE\s+PAGAMENTO\s+S\.?A\.?|COOPERATIVA[^,.\n]{0,40})"
# nome "largo" (título do termo): pode ter conectivos (de/da/e); _NOME_DEF (definição inline): só palavras
# que começam em maiúscula até o sufixo, para não engolir o texto anterior ("...e a JBS", "EBITDA da SLC").
_NOME = r"[A-ZÀ-Ý][A-Za-zÀ-ÿ0-9.\-/&\s]{2,75}?" + _SUF
_NOME_DEF = r"(?:[A-ZÀ-Ý][A-Za-zÀ-ÿ0-9.\-/&]*\s+){0,6}" + _SUF
_CNPJ = r"\b(\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2})\b"


def _norm(t):
    return re.sub(r"\s+", " ", (t or "").translate(_ASPAS))


def extrair(texto):
    """Devolve {nome, cnpj, via, trecho} do devedor, ou {} se nada confiável for achado."""
    t = _norm(texto)
    nome, cnpj, via = "", "", ""

    # 1) Título/preâmbulo: "Lastreados em ... emitidas/cedidos pela EMPRESA" (melhor para o nome)
    m = re.search(r"(?i)(?:emitid|cedid)[oa]s?\s+(?:privad[ao]s?\s+)?pel[oa]\s+(" + _NOME + r")", t)
    if m:
        nome, via = m.group(1), "titulo"

    # 2) Definição explícita: 'EMPRESA ("Apelido" ou "Devedora")' / 'EMPRESA ("Devedora")'
    if not nome:
        m = re.search(r"(" + _NOME_DEF + r')\s*\(\s*(?:"[^"]{1,45}"\s+ou\s+)?"?\s*[Dd]evedora\s*"?\s*\)', t)
        if m:
            nome, via = m.group(1), "definicao"

    # 3) Cedente, quando não há devedor único: "Cedidos pela EMPRESA" já cai no (1);
    #    como reforço, "pela Cedente EMPRESA"
    if not nome:
        m = re.search(r"(?i)\bcedente\b[^A-ZÀ-Ý]{0,15}(" + _NOME + r")", t)
        if m:
            nome, via = m.group(1), "cedente"

    # CNPJ: o mais próximo da 1ª menção a "Devedora" (ou ao nome achado)
    alvo = t.find('"Devedora"')
    if alvo < 0:
        alvo = t.lower().find("devedora")
    if alvo < 0 and nome:
        alvo = t.find(nome)
    if alvo >= 0:
        c = re.search(_CNPJ, t[max(0, alvo - 350):alvo + 350])
        if c:
            cnpj = re.sub(r"\D", "", c.group(1))

    nome = re.sub(r"\s+", " ", nome).strip(" .,:;")
    if not (nome or cnpj):
        return {}
    pos = t.lower().find("devedora")
    trecho = t[max(0, pos - 80):pos + 120] if pos >= 0 else ""
    return {"nome": nome, "cnpj": cnpj, "via": via, "trecho": trecho}
