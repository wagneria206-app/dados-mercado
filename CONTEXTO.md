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
  CVM **não** são alcançáveis de lá, e a API de escrita do GitHub além de merge de PR é bloqueada (não dá para apagar
  branches nem mexer no Pages a partir do workspace — isso o usuário faz pela web).

## 7. Segredos e contas (valores nunca aqui — repo público)

No servidor, em `/etc/wf` (só o administrador lê): `app.env`, `cloudflare.env` (token + conta da Cloudflare),
`restic.senha` (senha da cópia de segurança), `gnupg` (chave **pública** do GitHub, usada para verificar as
assinaturas) e, quando o backup vai para a nuvem, `r2.env` (repositório e chave do bucket Cloudflare R2). A senha de acesso ao site é um **hash** no código. O acesso SSH usa a chave do computador do
administrador. **Anote fora do servidor:** a senha do restic, o acesso às contas (Registro.br, Cloudflare, GitHub) e,
de preferência, o token da Cloudflare. Procedimento completo de recuperação em `servidor/RECUPERACAO.md`.

## 8. Estado atual / pendências operacionais (nov–dez/2026)

- Limpar no GitHub as ~86 branches antigas de dados/trabalho (ficar só com `main` e a do Dependabot) — pela web.
- Desligar o GitHub Pages (serve cópia velha): Settings → Pages → Source → None.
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
inclui o código · `#193` recuperação + este contexto · `#194` cache dos dados (no-cache) · `#195` backup para a nuvem (R2).

## 9. Mapa dos documentos

- `README.md` — dados e fontes (a parte de **execução** está desatualizada; ver §2).
- `ROTEIRO.md` — roadmap do produto, calendário de divulgação das fontes, pendências técnicas.
- `app/LEIA-ME.md` — como o app é montado, os testes e a lista de módulos.
- `servidor/RECUPERACAO.md` — recolocar tudo do zero após um desastre.
- `servidor/*.sh` — scripts do servidor, comentados (`instalar`, `atualizar-codigo`, `publicar`, `backup`, `wf-status`…).
