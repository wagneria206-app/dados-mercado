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
- Backup indo para a **nuvem (Cloudflare R2)** — cópia fora de casa, sem hardware (o HD de 2,5" não liga na porta
  USB do servidor por falta de energia; o `backup.sh` usa o R2 quando há `/etc/wf/r2.env`, senão o disco local).
  Falta criar o bucket + o token e o `/etc/wf/r2.env`, e fazer um **teste de restauração**.
- Produto: pendência aberta de medir/acelerar no tablet Galaxy Tab S10 FE (`ROTEIRO.md`).

## 9. Mapa dos documentos

- `README.md` — dados e fontes (a parte de **execução** está desatualizada; ver §2).
- `ROTEIRO.md` — roadmap do produto, calendário de divulgação das fontes, pendências técnicas.
- `app/LEIA-ME.md` — como o app é montado, os testes e a lista de módulos.
- `servidor/RECUPERACAO.md` — recolocar tudo do zero após um desastre.
- `servidor/*.sh` — scripts do servidor, comentados (`instalar`, `atualizar-codigo`, `publicar`, `backup`, `wf-status`…).
