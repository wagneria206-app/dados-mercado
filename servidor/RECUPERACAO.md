# Recuperação de desastre — WF Investimentos

Como recolocar o app no ar depois de uma perda (servidor queimado, disco perdido, conta de
fornecedor fechada). Leia junto com `../CONTEXTO.md` (o mapa do sistema) e `instalar.sh`.

## Princípio

O app inteiro é **reconstruível a partir de duas coisas: o código e os dados.** Tudo o mais é derivado:

- **O site é um produto, não uma peça a guardar.** O que está na Cloudflare (`index.html` + os JSON) é gerado
  pelo servidor a partir do código e dos dados. Com os dois, o `publicar.sh` regenera e republica o site.
- **O código** está em três lugares: GitHub, o checkout do servidor (`/srv/wf/codigo`) e a cópia de segurança
  (restic, disco WFBACKUP). É texto; não se perde.
- **Os dados** estão no `dados.git` (com cópia no restic) e, além disso, **se regeneram** rodando os robôs contra
  as fontes oficiais. A única perda possível é a janela desde a última cópia (≤ 1 dia), que os robôs refazem.
- **A configuração do servidor** (usuário `wf`, systemd, firewall, timers) **não precisa de cópia**: o
  `instalar.sh`, que está no código, recria tudo do zero numa máquina nova.

## Tenha isto em mãos ANTES (fora do servidor)

Estes itens **não** estão na cópia de segurança (ou não bastam sozinhos). Guarde-os em papel ou num cofre de senhas:

1. **A senha do restic** (hoje em `/etc/wf/restic.senha`). Sem ela, a cópia de segurança é ilegível — nem você a abre.
2. **Acesso às contas**: Registro.br (domínio), Cloudflare (conta + e para gerar um novo token), GitHub (conta).
3. **A chave SSH** de administração do seu computador (a que abre o servidor), se quiser acesso remoto.
4. **A senha de acesso ao site** só existe como hash no código; não é recuperável — na pior das hipóteses,
   defina uma nova (`sudo bash instalar.sh --senha`) e republique.

O token da Cloudflare e o chaveiro `gnupg` (chave pública do GitHub) **passaram a entrar** na cópia de segurança
(ver `backup.sh`), então, com o restic, você os recupera; mesmo assim ambos são recriáveis (gerar outro token;
`curl -fsSL https://github.com/web-flow.gpg`).

## Restaurar a partir da cópia de segurança (restic)

Você precisa da **senha do restic** e do acesso ao repositório — na nuvem ou no disco.

**Se a cópia é na nuvem (Cloudflare R2)** — os mesmos valores do `/etc/wf/r2.env` do servidor:

```bash
export RESTIC_REPOSITORY=s3:https://<conta>.r2.cloudflarestorage.com/<bucket>
export AWS_ACCESS_KEY_ID=<chave> AWS_SECRET_ACCESS_KEY=<segredo> AWS_DEFAULT_REGION=auto
export RESTIC_PASSWORD_FILE=/caminho/para/a/senha
restic snapshots                              # ver as cópias
restic restore latest --target /restaurado    # traz dados.git, codigo, logs, publicar e as credenciais
```

**Se a cópia é no disco USB (WFBACKUP):**

```bash
export RESTIC_REPOSITORY=/mnt/wf-backup/restic RESTIC_PASSWORD_FILE=/caminho/para/a/senha
restic snapshots
restic restore latest --target /restaurado
```

De `/restaurado` você tira `srv/wf/codigo` (o repositório git completo, roda direto) e `srv/wf/dados.git`.

## Cenário A — perdi só o servidor (GitHub e Cloudflare intactos)

1. Máquina nova com Ubuntu Server. Ligue o disco WFBACKUP.
2. `curl -fsSL https://raw.githubusercontent.com/wagneria206-app/dados-mercado/main/servidor/instalar.sh -o instalar.sh`
   e `sudo bash instalar.sh`. Ele recria o usuário `wf`, o firewall, o systemd, clona o código e pede o token da Cloudflare.
3. Restaure o `dados.git` da cópia de segurança para `/srv/wf/dados.git` (ou deixe os robôs regenerarem).
4. `sudo systemctl start wf-publicar.service` e confira em `wf-status`.

## Cenário B — perdi o servidor E o disco de backup (mas tenho o GitHub)

Igual ao Cenário A, mas sem restaurar nada do disco: o `instalar.sh` traz o código do GitHub, você gera um
**token novo** da Cloudflare, define uma senha de site nova, e **os robôs regeneram os dados** das fontes
oficiais (as séries históricas vêm das próprias fontes e das que o código já traz embutidas). Perde-se, no
máximo, dados muito recentes que uma fonte não forneça retroativamente.

## Cenário C — perdi o acesso ao GitHub (não sou obrigado a voltar para ele)

O repositório é autossuficiente. A origem do código passa a ser o checkout do servidor ou a cópia restaurada:

```bash
git -C /srv/wf/codigo remote set-url origin <novo-remoto>   # GitLab, Gitea, Codeberg, ou um servidor próprio
git -C /srv/wf/codigo push --all <novo-remoto>
```

O que depende do GitHub e precisa ser remontado no novo serviço: (1) a **checagem** automática (hoje em
`.github/workflows/`), que vira o CI equivalente do novo serviço; (2) a **verificação de assinatura** dos commits
no `atualizar-codigo.sh` — se o novo serviço não assinar merges como o GitHub, ajuste ou desligue esse trecho.
Nada disso é dado: é configuração.

## Cenário D — quero sair da Cloudflare

O site é estático, então vai para qualquer hospedagem de arquivos. Troque só o passo de envio no `publicar.sh`
(hoje `wrangler pages deploy ...`) pelo do novo destino:

- **nginx/Apache num servidor próprio**: sirva a pasta `"$pac/site"`.
- **Netlify / Vercel / GitHub Pages**: publique `"$pac/site"` pelo cliente de cada um.

Depois, no **Registro.br / DNS**, aponte `wfinvestimentos.com.br` para o novo destino. O domínio é seu e
independe de todos os outros serviços.

## Teste (faça uma vez, com calma)

Um backup só é confiável depois de restaurado uma vez. Restaure o `codigo` para uma pasta, rode
`python app/build.py --check` e confirme que o app monta. Guarde a data do último teste bem-sucedido.
