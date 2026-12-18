# Código do app (WF Investimentos)

O app publicado é um único arquivo, `index.html`, montado a partir dos módulos desta pasta.
**Nunca edite o `index.html` à mão**: edite os módulos e rode a montagem.

## Como funciona

| Arquivo | O que é |
|---|---|
| `shell.html` | A página: cabeçalho, menus e a marcação das telas. Tem três marcadores: `/*@CSS*/`, `/*@JS*/` e `'sha256-@HASH'`. |
| `css/NN-nome.css` | Os estilos, por assunto, juntados na ordem do número no lugar de `/*@CSS*/`. Cores só por variáveis (`--ink`, `--surface`, `--accent`…), definidas para o tema claro e o escuro em `10-base-e-cores.css`; peças comuns (abas, títulos de seção, cartões de indicador, busca, ajustes, apresentação) ficam em `70-acabamento.css`. |
| `js/<área>/NNN-nome.js` | O código, em pastas por área, juntado na ordem do número (`000`, `005`, …) no lugar de `/*@JS*/`. A pasta não muda a ordem: só o número. |
| `build.py` | Faz a montagem, calcula o hash do script para a política de segurança (CSP), recusa duas funções com o mesmo nome e refaz a lista de módulos deste guia. |

Todo o código roda dentro de uma única função, aberta em `js/000-…` e fechada no último arquivo. Por isso os
módulos enxergam os nomes uns dos outros, como se fossem um arquivo só, e **a ordem importa**: uma constante
(`const`, `let`) só pode ser usada depois do arquivo em que é declarada; funções (`function`) podem ser usadas
de qualquer lugar. Para um módulo novo, escolha um número livre na posição certa (os números vão de 5 em 5
justamente para sobrar espaço). O número não pode se repetir; a montagem avisa se isso acontecer.

## Rotina para qualquer mudança

```
python app/build.py              # monta o index.html
python tests/robos.py            # cálculos dos robôs (sem internet)
python tests/contratos.py        # campos que o app usa em cada arquivo publicado pelos robôs
python tests/numeros.py          # números do app: preços, impostos, TIR, risco… (abre o app num navegador sem tela)
python tests/checagem.py         # percorre todas as telas procurando erros, gráficos fora de escala e rolagem lateral;
                                 # testa a busca, os ajustes e o modo apresentação
python tests/telas.py            # fotografa todas as telas (tablet, claro e escuro) na pasta telas/
```

Gráficos: desenhe com `svgFit(svg, altura)` ou `chartW(svg)` para que o desenho tenha a largura real do painel
(1 unidade = 1 pixel). Um `viewBox` fixo faz o texto dos eixos crescer em telas largas e corta o desenho; a
checagem reprova esse caso. Ao girar o tablet, o app redesenha a tela aberta sozinho.

No GitHub, a checagem automática faz tudo isso em cada pull request e **recusa** a publicação se o
`index.html` não for exatamente o que os módulos geram (`python app/build.py --check`), se algum número não
bater com os casos conhecidos ou se alguma tela der erro. O ramo principal (`main`) é protegido: nada entra
sem passar. As fotos de todas as telas ficam anexadas a cada execução da checagem (Actions › a execução ›
Artifacts › `telas`), para revisar a aparência sem abrir o app.

## Testes dos números (`tests/numeros.py`)

Abre o app com `?teste=1`, que expõe as funções de cálculo em `window.APPT` (o gancho fica em
`js/622-ganchos-de-teste.js`; sem `?teste=1` nada é exposto), e confere contra casos com resposta conhecida:
dias úteis de 2024 e 2025 (253 e 252), a posição real de uma carteira com aplicações e resgates (cotas, ganho, IR por lote e TIR), feriados, IR regressivo, tabela oficial do IOF, preços de LTN, NTN-F e
NTN-B refeitos de forma independente pela metodologia da ANBIMA, **os preços publicados do dia pelo Tesouro
Direto e pela ANBIMA** (pelo menos 95% precisam bater), TIR, curva Nelson-Siegel-Svensson, equivalência
LCI × CDB, volatilidade, retorno e perda máxima numa série sintética, teste de estresse e o comparador de
investimento no exterior. Os testes dos robôs (`tests/robos.py`) conferem a montagem dos balanços da SEC
(trimestres, 12 meses, moeda, retificações), os indicadores, a ligação BDR → empresa, os juros de prazo
constante, o Focus semanal e a leitura das páginas do Fed e da EIA.

## Módulos

Lista refeita pela montagem (`python app/build.py`) a cada mudança.

**`css/`** — estilos, na ordem dos números

- `10-base-e-cores.css` — Cores (claro e escuro), base e grade das telas (5 KB)
- `20-calculadora.css` — Calculadora de títulos: resultado, gráfico, fluxo, formulários e cabeçalho (11 KB)
- `30-navegacao-e-superficies.css` — Menu principal, abas, painéis, tabelas e dobras (6 KB)
- `40-telas.css` — Metodologia e telas de mercado, fundos, Bolsa e carteiras (16 KB)
- `50-favoritos-e-alertas.css` — Favoritos, alertas e documentos (3 KB)
- `60-ajustes-de-largura.css` — Ajustes por largura de tela, gráficos, notas e grade de indicadores (6 KB)
- `70-acabamento.css` — Acabamento: abas, títulos de seção, cartões de indicador, busca, ajustes e modo apresentação (25 KB)
- `80-senha-de-acesso.css` — Tela de senha de acesso (só aparece quando o index.html traz a meta wf-senha) (1 KB)

**`js/1-nucleo/`** — Núcleo: datas, calendário, VNA, preços dos títulos, dados embutidos

- `000-inicio-day.js` (1 KB)
- `001-onde-ficam-os-dados.js` (3 KB)
- `002-senha-de-acesso.js` — Senha de acesso: barra quem só digita o endereço. Os dados do app são públicos; a senha não fica no código, só o hash dela (4 KB)
- `005-series-historicas-embutidas.js` — séries históricas embutidas (4 KB)
- `010-retrato-de-mercado-embutido-substituido.js` — retrato de mercado embutido (substituído pelo botão Atualizar) (7 KB)
- `015-calendario.js` — calendário (1 KB)
- `020-numeros.js` — números (2 KB)
- `025-estado-de-mercado.js` — estado de mercado (1 KB)
- `030-vna.js` — VNA (2 KB)
- `035-precificacao.js` — precificação (2 KB)
- `040-aplicacao-dos-dados-de-mercado.js` — aplicação dos dados de mercado (4 KB)
- `045-conferencia-cada-taxa-baixada-precisa.js` — conferência: cada taxa baixada precisa reproduzir o preço publicado (2 KB)
- `050-interface.js` — interface (10 KB)
- `055-fluxo.js` — fluxo (2 KB)
- `060-grafico.js` — gráfico (5 KB)

**`js/2-calculadora/`** — Calculadora de títulos, crédito privado, IR/IOF, cenários, estado compartilhado e utilitários

- `070-dados-cdi-runs-raw.js` (25 KB)
- `075-cdi-runs-end.js` (14 KB)
- `080-credito-privado-interface.js` — Crédito privado: interface (28 KB)
- `083-ficha-do-titulo.js` (8 KB)
- `085-cenarios-de-juros.js` — Cenários de juros (17 KB)
- `090-ir-iof-e-custodia.js` — IR, IOF e custódia (2 KB)
- `095-vender-agora-x-manter-ate.js` — Vender agora x manter até o vencimento (2 KB)
- `100-precos-de-resgate-do-tesouro.js` — Preços de resgate do Tesouro Direto (1 KB)
- `105-estado-e-utilitarios.js` — estado compartilhado e utilitários (reunidos aqui na limpeza do código da primeira versão do app) (1 KB)
- `115-resultado-essencial-a-vista-memoria.js` — resultado: essencial à vista, memória de cálculo recolhida (2 KB)

**`js/3-tesouro-bancarios-e-mercado/`** — Histórico do Tesouro, bancários, fundos e previdência, equivalência e escada, curvas de juros e dados do cabeçalho

- `135-dados-tx.js` (378 KB)
- `145-historico-de-taxas-tesouro-direto.js` — Histórico de taxas (Tesouro Direto, dia a dia) (13 KB)
- `150-renda-fixa-bancaria-cdb-rdb.js` — Renda fixa bancária (CDB, RDB, LCI, LCA, LC, LCD, LIG, LF) (4 KB)
- `155-bancarios-cdb-lci-lca.js` — aba ---------- (5 KB)
- `156-teto-do-fgc.js` (6 KB)
- `220-14-equivalencia-lci-lca-cdb.js` — 14. equivalência LCI/LCA × CDB (3 KB)
- `221-conversor-entre-indexadores.js` (7 KB)
- `225-12-escada-de-vencimentos.js` — 12. escada de vencimentos (12 KB)
- `260-projecao-de-inflacao-implicita-anbima.js` — Projeção de inflação: implícita (ANBIMA) ou média dos últimos 12 meses (1 KB)
- `275-painel-de-mercado.js` — Painel de mercado (9 KB)
- `310-fundos-de-investimento-e-previdencia.js` — Fundos de investimento e previdência (pelo CNPJ) (6 KB)
- `315-fundos-e-previdencia-calculo.js` — aba ---------- (6 KB)
- `345-situacao-dos-dados-no-cabecalho.js` — ================= Rotina: Meu dia, saúde dos dados, importação de documentos ================= (7 KB)
- `395-extrato-curva-x-mercado.js` — extrato: curva x mercado e calibragem pelo PU do banco ---------- (3 KB)
- `415-atualizacao-de-dados.js` — atualização de dados (2 KB)
- `420-curvas-de-juros-ettj-anbima.js` — Curvas de juros (ETTJ ANBIMA): atual, 1 dia, 1 semana, 1 mês e 1 ano atrás (11 KB)
- `421-carrego-e-rolagem.js` (5 KB)

**`js/4-fundos/`** — Fundos (CVM)

- `425-fundos-analise-ranking-e-comparador.js` — Fundos: análise, ranking e comparador com os dados oficiais da CVM (3 KB)
- `427-nomes-em-caixa-normal.js` (2 KB)
- `430-carga.js` — carga (6 KB)
- `435-series-e-retornos.js` — séries e retornos (3 KB)
- `440-indicadores-de-risco.js` — indicadores de risco (3 KB)
- `445-graficos.js` — gráficos (6 KB)
- `450-telas.js` — telas (29 KB)
- `455-fnrklist.js` (9 KB)
- `457-quartis-consistencia-e-filtros.js` (7 KB)

**`js/5-bolsa/`** — Bolsa (B3 e CVM)

- `460-bolsa-acoes-units-fiis-fiagros.js` — Bolsa: ações, units, FIIs, Fiagros, ETFs e BDRs (B3 e CVM) (4 KB)
- `465-casca-e-carga.js` — casca e carga (3 KB)
- `470-pagina-do-ativo.js` — página do ativo (19 KB)
- `471-barra-de-acoes-e-sinais.js` — Barra de ações comum (incluir na carteira, anotar no diário) e quadro de sinais no topo da página da ação (5 KB)
- `472-analise-tecnica.js` — análise técnica do ativo: médias móveis, IFR, MACD, tendência, suportes e resistências (9 KB)
- `473-insiders.js` — Insiders: compras e vendas de controladores, conselheiros e diretores (CVM, Resolução 44) (5 KB)
- `474-valuation-qualidade-aluguel.js` (13 KB)
- `475-ranking.js` — ranking (7 KB)
- `476-etfs-internacionais.js` — ETFs internacionais (EUA): ranking por categoria (robô eua → eua/etf.json) (12 KB)
- `477-panorama-dos-fiis.js` — Bolsa › FIIs: panorama dos fundos imobiliários, Fiagros e FI-Infra por segmento, descontos e prêmio sobre o Tesouro IPCA+ (8 KB)
- `478-estrategias.js` (14 KB)
- `479-opcoes-e-setores.js` — Opções (volatilidade implícita e puts ÷ calls, robô scripts/opcoes.py) e mapa setorial com força relativa (5 KB)
- `480-eventos.js` — eventos (3 KB)
- `481-operacoes-com-opcoes.js` (18 KB)
- `482-fatores-da-bolsa.js` (6 KB)

**`js/6-comparador-carteiras/`** — Comparador, simulador de carteiras e relatório em PDF

- `485-comparador-fundos-e-ativos-ate.js` — Comparador (fundos e ativos, até 25), janelas móveis, similares, gross-up, gestoras (22 KB)
- `486-grupos-de-acompanhamento.js` (8 KB)
- `490-janelas-moveis-na-pagina-do.js` — janelas móveis na página do fundo ou ativo (1 KB)
- `495-fundos-similares-e-gross-up.js` — fundos similares e gross-up (página do fundo) (5 KB)
- `500-gestoras-e-administradoras.js` — gestoras e administradoras (3 KB)
- `502-fluxo-dos-fundos.js` — Fundos › Fluxo: captação líquida da indústria por categoria e por tipo ANBIMA (informes da CVM) (5 KB)
- `505-s-p-500-em-reais.js` — S&P 500 em reais com dividendos (ETF IVVB11, que reinveste os dividendos) como índice de referência: a Cboe só publica o S&P 500 sem dividendos (1 KB)
- `510-simulador-de-carteiras-fundos-ativos.js` — Simulador de carteiras: fundos, ativos da B3 e renda fixa (dados mensais) (34 KB)
- `515-spcorhtml.js` (26 KB)
- `516-comparar-carteiras-completo.js` (13 KB)
- `520-spclasse.js` (7 KB)
- `525-relatorio-em-pdf-com-a.js` — Relatório em PDF com a identidade do escritório (16 KB)

**`js/7-saude-favoritos-alertas/`** — Agenda, saúde das fontes, favoritos, alertas e sincronização

- `530-agenda-de-proventos-situacao-das.js` — Agenda de proventos, situação das bases, app instalável e importação de posição (13 KB)
- `533-saude-das-fontes.js` — Mercado › Resumo: saúde das fontes (robô "Saúde das fontes", ramo saude) (7 KB)
- `534-saude-no-cabecalho.js` — saúde das fontes no cabeçalho: um ícone com a cor da situação (verde, amarelo, vermelho) que abre o painel completo (2 KB)
- `535-fv.js` (26 KB)
- `536-alertas-de-economia.js` (4 KB)
- `538-seguranca-deste-aparelho.js` (9 KB)
- `540-risco.js` (3 KB)

**`js/8-mercado-eua-economia/`** — Mercado › Resumo, posição real, Bolsa americana, economia, estresse e exterior

- `545-proximas-divulgacoes-do-ibge-calendario.js` — Próximas divulgações do IBGE (calendário oficial, lido direto pelo navegador; se não carregar, a seção some) (3 KB)
- `546-calendario-dos-eua.js` (4 KB)
- `550-mercado-resumo-capital-estrangeiro-banco.js` — Mercado › Resumo: capital estrangeiro (Banco Central) e risco-país implícito (3 KB)
- `555-sptemmov.js` (20 KB)
- `557-relatorio-mensal-do-cliente.js` (7 KB)
- `558-painel-da-carteira.js` (12 KB)
- `559-politica-e-rebalanceamento.js` (8 KB)
- `560-painel-de-indices-e-bolsa.js` — Painel de índices e Bolsa americana (Cboe, Nasdaq, Tesouro dos EUA, SEC; B3 e Banco Central) (10 KB)
- `561-credito-fgc-e-fluxo-de-caixa.js` (13 KB)
- `562-painel-do-assessor.js` (8 KB)
- `563-raio-x-e-sobreposicao.js` (16 KB)
- `564-risco-benchmark-e-atribuicao.js` (11 KB)
- `565-bolsa-eua.js` — Bolsa › EUA (7 KB)
- `566-substitutos-melhores.js` (5 KB)
- `567-nota-de-credito.js` (5 KB)
- `568-adequacao-e-execucao.js` (12 KB)
- `569-antes-e-depois.js` (6 KB)
- `570-pagina-do-bdr-dados-da.js` — página do BDR: dados da empresa nos EUA (9 KB)
- `571-subabas-da-carteira.js` (5 KB)
- `572-editar-item.js` (10 KB)
- `573-proposta-ou-carteira.js` (4 KB)
- `574-imposto-liquidez-e-juros.js` (14 KB)
- `575-eventos.js` — eventos (1 KB)
- `576-diario-e-planejamento.js` (16 KB)
- `580-economia-brasil-e-eua-e.js` — Economia (Brasil) e EUA e mundo: Focus, IBGE, Banco Central, Tesouro, BLS, Fed e EIA (2 KB)
- `585-economia-brasil.js` — Economia (Brasil) (14 KB)
- `587-ano-a-ano-precificado.js` — Ano a ano: juros e inflação que o mercado precifica para cada ano × Focus (2 KB)
- `590-eua-e-mundo.js` — EUA e mundo (12 KB)
- `595-carteira-exposicoes-e-teste-de.js` — Carteira: exposições e teste de estresse (modelo de fatores com retornos mensais) (12 KB)
- `600-bolsa-eua-comparar-formas-de.js` — Bolsa › EUA: comparar formas de investir no S&P 500 a partir do Brasil (7 KB)

**`js/9-mercado-abas-e-inicio/`** — Mercado: abas Juros, Crédito, Inflação, Índices e Dólar; dados dos robôs; busca, ajustes e apresentação; inicialização

- `584-ficha-cri-cra.js` (6 KB)
- `586-ficha-do-emissor.js` (18 KB)
- `588-fidc.js` (5 KB)
- `589-oportunidades-do-dia.js` (22 KB)
- `591-oportunidades.js` (15 KB)
- `592-fatos-e-trimestres.js` (7 KB)
- `593-veredito-do-comparador.js` (3 KB)
- `594-placar-dos-sinais.js` (4 KB)
- `596-diversificacao-e-simulador.js` (13 KB)
- `597-parecer-wf.js` (11 KB)
- `598-pergunte-ao-wf.js` (10 KB)
- `599-parecer-do-titulo.js` (6 KB)
- `601-mercado-fora-do-padrao.js` (5 KB)
- `602-cerebro.js` (30 KB)
- `603-cerebro-fundos-credito-carteira.js` (10 KB)
- `604-consultor-da-carteira.js` (17 KB)
- `605-mercado-dados-das-abas-resumo.js` — Mercado: dados das abas Resumo, Juros, Crédito, Inflação e Índices (29 KB)
- `606-buscador-de-credito-privado.js` (10 KB)
- `607-ideias-da-semana.js` (5 KB)
- `608-ofertas-publicas.js` (4 KB)
- `609-agenda-do-mercado.js` (11 KB)
- `610-dolar-futuro-b3-e-dolar.js` — Dólar futuro (B3) e dólar justo (18 KB)
- `611-resumo-da-semana.js` — Mercado › Semana: o que mudou nos últimos 5 pregões, leitura automática, destaques da Bolsa e agenda da próxima semana (com PDF) (10 KB)
- `612-saude-dos-emissores.js` — Mercado › Crédito: saúde financeira dos emissores de debêntures (balanços na CVM) (11 KB)
- `613-saude-dos-bancos.js` (9 KB)
- `614-radar.js` (12 KB)
- `615-dolar-ptax-do-banco-central.js` — Dólar: PTAX do Banco Central (16 KB)
- `616-curva-de-credito.js` (7 KB)
- `617-termometro-de-mercado.js` (9 KB)
- `618-tour-de-boas-vindas.js` (4 KB)
- `619-ordenar-tabelas.js` (3 KB)
- `620-pcrebase.js` (2 KB)
- `621-indice-e-blocos-recolhiveis.js` (6 KB)
- `622-ganchos-de-teste.js` — ganchos para os testes automáticos (tests/numeros.py): só existem com ?teste=1 no endereço (1 KB)
- `623-busca-ajustes-e-apresentacao.js` — busca única, ajustes (tema, tela inicial, blocos do Resumo) e modo apresentação (17 KB)
- `624-fontes-e-metodologia.js` — "de onde vem": ícone em cada cartão de indicador com a fonte oficial do número, e a página Metodologia e fontes (12 KB)
- `625-dados-do-robo-github-lidos.js` — dados do robô (GitHub) lidos direto pela página (12 KB)
