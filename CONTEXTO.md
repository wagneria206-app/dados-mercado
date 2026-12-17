# Contexto do projeto — para retomar sem retrabalho

Se você (Claude ou pessoa) está retomando o projeto sem o histórico das conversas, **leia este arquivo primeiro.**
Ele guarda o que não está óbvio no código: a arquitetura de execução, as convenções de trabalho e as decisões já
tomadas. **O repositório é público — nunca escreva segredos aqui** (só onde eles vivem).

## 1. O que é

App **WF Investimentos**: acompanhar a carteira, avaliar risco, rebalancear e descobrir oportunidades, sempre com
dados públicos oficiais. O roadmap e as funcionalidades estão em `ROTEIRO.md`; o código do app em `app/LEIA-ME.md`;
os dados e as fontes em `README.md` (mas veja a nota de arquitetura em §2).

## 2. Arquitetura atual — ATENÇÃO: mudou (o README descreve a antiga)

As peças e onde cada uma vive:

- **Registro.br** — o domínio `wfinvestimentos.com.br`.
- **Cloudflare** — hospeda o site (Cloudflare **Pages**, projeto `wf-investimentos`), além de DNS e HTTPS. A
  publicação usa `wrangler` com um token. Plano grátis: 500 publicações/mês.
- **GitHub** (`wagneria206-app/dados-mercado`, **público**) — hospeda o **código** (ramo `main`), roda a
  **checagem** (CI) e exige **commits assinados**.
- **Servidor** (notebook VAIO, Ubuntu Server; robôs no usuário sem privilégios `wf`) — roda os **robôs** (timers do
  systemd), guarda os **dados** (`/srv/wf/dados.git`), o **checkout do código** (`/srv/wf/codigo`), **publica** na
  Cloudflare e faz a **cópia de segurança** (restic → disco WFBACKUP).
- **Disco WFBACKUP** — cópia criptografada diária (restic) de dados + código + credenciais.
- **Fontes oficiais** — ANBIMA, Tesouro Direto, Banco Central, IBGE, CVM, B3, SEC/Cboe/BLS/Fed, Stooq.

**Ponto-chave:** o site é **estático** e servido pela Cloudflare; o servidor só **envia**. Se o servidor cair, o
site continua no ar com os últimos dados — só para de receber dados novos.

**Migração já feita:** a coleta já rodou no **GitHub Actions** e o site no **GitHub Pages**. Hoje os robôs rodam no
**servidor** (systemd) e o site é publicado na **Cloudflare**. No GitHub, os workflows de coleta estão **desativados**
(`disabled_manually`); só "Checagem do app" e Dependabot seguem ativos. Os ramos de dados (`site`, `ativos`, `fundos`,
`eua`, `macro`, `saude`, `estado`) estão **congelados** (nov/2026). O **GitHub Pages ainda está ligado**, servindo uma
cópia velha — **a desativar** (Settings → Pages → Source → None).

## 3. Os dois fluxos

- **Código:** você → PR no GitHub → CI "checagem" → merge em `main` → no servidor, `sudo wf-atualizar` (faz fetch,
  **verifica a assinatura** do commit, faz checkout) → `sudo systemctl start wf-publicar.service` (empacota e envia à
  Cloudflare).
- **Dados:** fontes oficiais → robôs no servidor (timers do systemd; calendário em `ROTEIRO.md`) → `dados.git` →
  publicação → Cloudflare.

## 4. Como mexer no código (convenções que não estão óbvias)

- O app é **um** `index.html`, gerado por `python app/build.py` a partir de `app/js/**/*.js` ordenados pelo número do
  nome. **Nunca edite `index.html` à mão.** `python app/build.py --check` é o portão do CI. Detalhes em `app/LEIA-ME.md`.
- **Escopo único:** todos os módulos rodam dentro de **uma** função (IIFE). O `000-inicio-day.js` a abre com
  `(function(){`; o `625-dados-do-robo-github-lidos.js` a fecha com `})();`. Portanto **todo módulo precisa ter número
  menor que 625** — senão cai no escopo global e não enxerga `roboGet`, `esc`, `$`, `P`… (foi o bug do #191: o `fidc`
  estava numerado 626). O build tem a trava `conferir_escopo()` que barra isso.
- O deploy usa o `index.html` **commitado** (não reconstrói). Então todo PR que mexe no app precisa rodar o build e
  **commitar o `index.html` junto**; e os PRs do app são **serializados** (um merge por vez, senão conflita no `index.html`).
- **Abrir PR aqui:** o GraphQL do `gh` está bloqueado — use a REST (`gh api repos/.../pulls -f ...`). Merge por
  **squash**. O repositório apaga a branch no merge.
- **Atribuição nos commits** segue um padrão do projeto (ver histórico: `Co-Authored-By` + `Claude-Session`).
- A **checagem** leva ~10–18 min e é obrigatória antes do merge.

## 5. Filosofia "Nota WF"

O app **dá notas e aponta oportunidades, mas deixa a decisão com o usuário.** As notas: `cbNota` (ações/units),
`cbFnNota` (fundos por categoria ANBIMA), `atFiiScore` (FIIs e ETFs-BR), e as funções `etf*` (ETFs). A cor vem de
`cbNotaCor`. É um padrão a manter em todo o app ao acrescentar uma nova classe de ativo.

## 6. Decisões e limites já descobertos (não refazer a investigação)

- **FIDC:** o número de cotistas e a divisão sênior/subordinada **não estão** no CSV em massa da CVM (Informe Mensal de
  FIDC) — só no documento por fundo no FNET. Por isso a tela de crédito mostra **"classe única × multiclasse"** (campo
  `CLASSE_UNICA`), e não cotistas/subordinação (#190).
- **ETFs americanos:** coletados do **Stooq** (CSV diário, símbolo `ticker.us`). Os ETFs de renda fixa da B3 entram
  pelos arquivos diários consolidados (ficam fora do COTAHIST).
- **CDB/LCI/LCA** de bancos não têm fonte pública oficial: entram pela taxa contratada informada.
- **Devedor/cedente de CRI/CRA (lacuna antiga) — fonte encontrada (dez/2026):** ANBIMA Data, base "Ofertas
  Públicas – Cedentes e Devedores" (`data.anbima.com.br`), lançada em 19/10/2026. Traz identificação e CNPJ de
  cedente/devedor, emissor, código da oferta, processo CVM, **código de negociação** (amarra ao ativo), nº de séries,
  datas e valor encerrado da oferta. Limites: cobre só ofertas **encerradas a partir de dez/2025** (não há devedor de
  papéis anteriores); **consulta é gratuita** (conta pessoa física na plataforma), mas o **download em Excel / base
  completa é só para associados** — e associado é **instituição**, não pessoa física (aprovação do Conselho de Ética +
  quota patrimonial + documentação via SSM); **sem API aberta** para essa base. PLANO acordado: o usuário (conta
  gratuita, pessoa física) baixa/copia o que a plataforma permitir e envia ao Claude, que enriquece o robô de CRI/CRA
  cruzando pelo **código de negociação**; daqui pra frente o robô acumula e a base vai ficando completa com o tempo.
  (A ANBIMA também publica preço/taxa indicativa de secundário de debêntures/CRI/CRA — feed em `developers.anbima.com.br`,
  OAuth2, que exige credencial; e índices IMA/IDA, preços indicativos, agenda de eventos e preços de FIDC — ver §8,
  "fontes ANBIMA a avaliar".)
- **Devedor de CRI/CRA — outras vias pesquisadas (dez/2026):** o dado existe estruturado em mais lugares.
  (a) **B3** tornou obrigatórios no registro de CRI/CRA os campos **Tipo de Lastro, Devedor do lastro e CPF/CNPJ do
  devedor**; e publica diariamente o arquivo `CARACTERISTICAEMISSAOPRIVADAVM` (campos 78 "Tipo de Lastro:
  CORPORATIVO/PULVERIZADO" e 79 "Lastro (Nome devedor)") — mas esse arquivo é "aos Participantes" (pode exigir acesso B3);
  o `Cadastro_Instrumentos_Balcao` do Boletim Diário é público e pode trazer ao menos o tipo de lastro.
  (b) **Termo de securitização** (Fundos.NET) nomeia o devedor e **o robô já baixa cada termo** (hoje só para o cronograma)
  → dá para extrair por regex, sem fonte nova.
  **Distinção que define o painel:** só **lastro CORPORATIVO** tem um devedor único (às vezes companhia aberta) cuja saúde
  financeira cabe reaproveitar da base de emissores; **PULVERIZADO** (financiamento imobiliário, recebíveis de varejo) não
  tem um balanço — o risco é a estrutura (subordinação, sobregarantia, inadimplência da carteira). O informe mensal da CVM
  já traz `Tipo_Lastro`.
  **PLANO (passo a passo):** (1) rodar `scripts/diag_cri_cra_devedor.py` no servidor — lista os CSVs/colunas do informe da
  CVM que o robô já baixa (checa se o devedor está num CSV ignorado hoje) e testa a extração do devedor do termo; (2) para
  CRI/CRA corporativos cujo devedor seja companhia aberta, casar o CNPJ com a base de emissores e mostrar a mesma ficha das
  debêntures; (3) pulverizado/devedor privado → marcar e cair na estrutura. Camadas seguintes: B3 (se liberar o arquivo) e
  ANBIMA. Cobertura é parcial de início (cresce a cada termo lido).
- **Cache dos dados (#194):** todos os carregadores usam `fetch(..., {cache:"no-cache"})` — revalida com o servidor
  e recebe `304` quando o dado não mudou (rápido, sem rebaixar os MB). O `roboJson` era a exceção (`?t=Date.now()` +
  `no-store`, que desligava o cache); foi alinhado ao padrão. Ao acrescentar um carregador, use `no-cache`.
- **Saúde dos emissores/bancos (telas da aba de crédito `cr`):** vêm de `emissores/emissores.json` e
  `bancos/bancos.json`, gerados pelos robôs `emissores.py` e `bancos.py` (timers **semanais**, domingo). Esses ramos
  existem só no `dados.git` **local** (não no GitHub), então só funcionam no app do Cloudflare (dados locais) e **só
  depois que o robô roda**. PENDÊNCIA (dez/2026): essas duas telas ficavam em "Carregando…" eterno no Cloudflare; o
  robô de `bancos` provavelmente nunca tinha rodado (não aparecia no `wf-status`). Diagnóstico não concluído — checar
  Network/Console no navegador e rodar `sudo systemctl start wf@bancos.service` / `wf@emissores.service` + publicar.
  O código das telas (`612`/`613`) está correto; o problema é de dados/publicação, não de código.
- **Do workspace do Claude (nuvem):** o proxy só alcança o GitHub e os registries de pacote; Cloudflare, B3, Stooq e
  CVM **não** são alcançáveis de lá. A API de escrita do GitHub a partir do workspace **permite** merge de PR, **fechar
  PR** e **disparar workflow** (`workflow_dispatch`), mas **bloqueia apagar refs de branch e mexer no Pages**. Por isso
  a limpeza de branches é feita por um **workflow** que roda dentro do GitHub (`limpar-branches-mergeadas.yml`, com
  `contents: write`); o Pages é desligado pela web.

## 7. Segredos e contas (valores nunca aqui — repo público)

No servidor, em `/etc/wf` (só o administrador lê): `app.env`, `cloudflare.env` (token + conta da Cloudflare),
`restic.senha` (senha da cópia de segurança), `gnupg` (chave **pública** do GitHub, usada para verificar as
assinaturas) e, quando o backup vai para a nuvem, `r2.env` (repositório e chave do bucket Cloudflare R2). A senha de acesso ao site é um **hash** no código. O acesso SSH usa a chave do computador do
administrador. **Anote fora do servidor:** a senha do restic, o acesso às contas (Registro.br, Cloudflare, GitHub) e,
de preferência, o token da Cloudflare. Procedimento completo de recuperação em `servidor/RECUPERACAO.md`.

## 8. Estado atual / pendências operacionais (nov–dez/2026)

- **GitHub — faxina CONCLUÍDA (dez/2026):** de 89 → **2 branches** (só `main` e `estado`). As 72 já mergeadas + 14
  antigas sem PR foram apagadas por um **workflow sob demanda** (`.github/workflows/limpar-branches-mergeadas.yml`,
  parametrizado: recebe a lista no "Run workflow", protege `main`/`estado` sempre; pronto para a próxima faxina).
  PRs abertos zerados: **#197** (conserto do SND em fatias) mergeado; **#174** (degradação opções/aluguel) fechado por
  já estar na `main`. **GitHub Pages desativado** pelo usuário. Obs.: a conta no navegador precisa ser a **dona de
  `wagneria206-app`** (admin) — com outra conta, as telas de Settings/Pages e as lixeiras de branch dão 404/somem.
- **Fontes ANBIMA a avaliar (dez/2026) — o que mais interessa e ainda não temos:**
  - **Preço/taxa indicativa de secundário (debêntures, CRI, CRA)** — o "preço justo" diário da ANBIMA. Cruzado com o PU
    de curva, revela **ágio/deságio** do papel (se está caro ou barato vs. o teórico) — sinal que hoje não temos (o SND
    dá negócio bruto, não preço de referência). **Prioridade.** Grátis: 5 últimos dias na plataforma; histórico/feed
    (`developers.anbima.com.br`, OAuth2) exige credencial/associação.
  - **Índices IMA e IDA (Índice de Debêntures ANBIMA) e sub-índices** (ex.: IDA-DI, IDA-IPCA) — benchmarks oficiais de
    renda fixa para comparar carteira/papel. Em geral públicos.
  - **Preços de FIDC** — a ANBIMA passou a precificar FIDCs; o app tem módulo FIDC mas sem fonte de preço.
  - **Agenda de eventos** (pagamentos/amortizações) de debêntures/CRI/CRA — fluxo futuro, útil para o módulo de crédito.
  - **Cedentes/devedores de CRI/CRA** — ver §6 (lacuna do devedor; fonte e plano já definidos).
- **Backup — EM ABERTO, adiado pelo usuário (dez/2026).** Decidido ir para a nuvem (off-site), mas o Cloudflare R2
  (e B2/Wasabi/AWS) **pede cartão de crédito** mesmo no plano grátis, e o usuário não quer dar cartão. Opções sem
  cartão em avaliação: (a) um **drive pessoal** (Google Drive 15 GB, Mega 20 GB, OneDrive 5 GB) via **rclone** —
  off-site, mas exige adaptar o `backup.sh` para o backend rclone (hoje ele só faz S3/R2 e disco local); (b) **disco
  local** — o HD de 149 GB já formatado (exFAT, rótulo `WFBACKUP`) ligado por **cabo USB-Y** ou **gaveta com fonte**,
  ou um **SSD/pen drive de marca**. O `backup.sh` escolhe o destino sozinho: R2 se existir `/etc/wf/r2.env`, senão o
  disco `WFBACKUP`. Teste de restauração ainda pendente. O passo a passo do R2 e a divisão de tarefas estão na
  conversa; para drive pessoal, falta implementar o rclone.
- **Hardware de backup testado (dez/2026):** a porta USB do VAIO **funciona** (um pen drive foi reconhecido). O HD de
  **2,5"** falha por **energia** (`dmesg`: "low-speed" + "device descriptor read error -32"); precisa de cabo-Y ou
  gaveta com fonte. Um pen drive "de 1 TB" testado era provável **fake flash** (reportava 976 GB, ~32 GB reais) — não
  usar. O HD **Seagate 3,5" de 1,5 TB** serve se houver gaveta com **fonte de 12 V**, mas é de 2009, série Barracuda
  7200.11 (histórico de falhas) — não como cópia única.
- **Redundância hoje, sem o backup:** o **código** está em 2 lugares **com histórico** (GitHub + servidor) — bem
  protegido. Os **dados** estão em 2 lugares **sem histórico** (servidor `dados.git` + Cloudflare publicado) e são
  regeneráveis pelas fontes oficiais. O backup restic acrescentaria o que falta: **histórico de versões** (proteção
  contra erro/corrupção que se propague às duas cópias ao vivo).
- Produto: pendência de medir/acelerar no tablet Galaxy Tab S10 FE (`ROTEIRO.md`); o #194 já atacou a parte de **rede**
  (cache), falta medir no aparelho se sobra lentidão de **renderização** (tabelas grandes sem virtualização).

### PRs desta fase (dez/2026)
`#190` FIDC classe-única×multiclasse · `#191` corrige a aba de crédito (módulo fora do escopo da IIFE) · `#192` backup
inclui o código · `#193` recuperação + este contexto · `#194` cache dos dados (no-cache) · `#195` backup para a nuvem (R2) ·
`#196` atualiza este contexto · `#197` SND em fatias de 30 dias (evita HTTP 500) · `#198` filtros de volatilidade/Sharpe
no ranking de fundos · `#199` Veredito WF usa 25 fundos (era 8) · `#200`–`#202` grupos de acompanhamento (núcleo +
comparador + sync; botões em fundos; botões na bolsa) · `#203` grupos: renomear e editar itens · `#204`/`#205` workflow
de limpeza de branches (criação e versão parametrizada).

## 9. Mapa dos documentos

- `README.md` — dados e fontes (a parte de **execução** está desatualizada; ver §2).
- `ROTEIRO.md` — roadmap do produto, calendário de divulgação das fontes, pendências técnicas.
- `app/LEIA-ME.md` — como o app é montado, os testes e a lista de módulos.
- `servidor/RECUPERACAO.md` — recolocar tudo do zero após um desastre.
- `servidor/*.sh` — scripts do servidor, comentados (`instalar`, `atualizar-codigo`, `publicar`, `backup`, `wf-status`…).
