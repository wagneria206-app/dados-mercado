#!/usr/bin/env bash
# Roda um robô no servidor, do mesmo jeito que rodava no GitHub, e publica o resultado para o app.
#   rodar.sh <robô> [argumentos]
#   robôs: ativos, eua, fundos, macro, insiders, bancos, aluguel, opcoes, empresas, emissores (pasta de entrada → pasta de saída), atualizar, rapido (dados do site),
#          saude (confere tudo), exportar (só republica)
# Os dados ficam num repositório git local (um ramo por robô, como no GitHub). Depois de cada coleta bem-sucedida o
# ramo é trocado de uma vez e exportado para a pasta de trabalho ($WF/www), de onde os robôs leem os dados uns dos
# outros. Essa pasta não é servida a ninguém: o app recebe os dados pelo publicar.sh, que envia o pacote à Cloudflare.
# No servidor, quem chama este arquivo é o systemd (wf@<robô>.service), com o usuário wf e o sistema protegido.
set -uo pipefail
WF=${WF:-/srv/wf}
CODIGO=$WF/codigo            # cópia do código (repositório no GitLab)
DADOS=$WF/dados.git          # ramos de dados
TRAB=$WF/trabalho            # pasta de trabalho do robô do site (scripts + data/)
WWW=$WF/www                  # dados exportados, lidos pelos robôs (não é servido pela rede)
export WF_DADOS="$WWW"       # os robôs leem os dados uns dos outros daqui, não do GitHub
LOGS=$WF/logs
export WF_LOGS="$LOGS"       # o robô de saúde conta as execuções por aqui (no GitHub era pela API)
PY=${PY:-/usr/bin/python3}    # Python do Ubuntu, com requests e pypdf dos pacotes oficiais (atualizados pelo sistema)
export TMPDIR=${TMPDIR:-$WF/tmp}; mkdir -p "$TMPDIR"   # arquivos temporários grandes no disco, não na memória
ROBO=${1:?informe o robô}; shift || true
mkdir -p "$LOGS" "$WWW"
mkdir -p "$WF/run"; exec 9>"$WF/run/trava-$ROBO"; flock -n 9 || { echo "$(date '+%F %T') $ROBO já está rodando; esta vez fica de fora"; exit 0; }
# os robôs pesados (muitos arquivos e muita memória) rodam um de cada vez; os outros esperam até 2 horas na fila
case "$ROBO" in ativos|fundos|eua|empresas|emissores|insiders|bancos)
  exec 8>"$WF/run/trava-pesados"; flock -w 7200 8 || { echo "$(date '+%F %T') $ROBO esperou 2 horas por outro robô pesado; esta vez fica de fora"; exit 75; } ;;
esac
export TZ=America/Sao_Paulo PYTHONUNBUFFERED=1

publicar() {  # publicar <ramo> <pasta> [prefixo]: grava o conteúdo da pasta como o ramo (sem histórico, como antes)
  # O índice tem de ser um caminho que NÃO existe: um arquivo vazio (0 bytes, como o de `mktemp`) é recusado pelo git
  # com "index file smaller than expected". Falha em qualquer etapa devolve erro (quem chama marca o robô como FALHOU).
  local ramo=$1 pasta=$2 td idx arvore c
  td=$(mktemp -d) || return 1; idx="$td/index"
  GIT_INDEX_FILE=$idx git --git-dir "$DADOS" --work-tree "$pasta" add -A . >/dev/null || { rm -rf "$td"; return 1; }
  arvore=$(GIT_INDEX_FILE=$idx git --git-dir "$DADOS" write-tree) || { rm -rf "$td"; return 1; }
  rm -rf "$td"
  [ -n "$arvore" ] || return 1
  c=$(git --git-dir "$DADOS" -c user.name=robo-dados -c user.email=robo@wfinvestimentos.com.br commit-tree "$arvore" -m "$ramo $(date '+%F %H:%M')") || return 1
  [ -n "$c" ] || return 1
  git --git-dir "$DADOS" update-ref "refs/heads/$ramo" "$c" || return 1
  git --git-dir "$DADOS" update-ref "refs/remotes/origin/$ramo" "$c"   # o robô de saúde lê origin/<ramo>
}
registra() { printf '%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$ROBO" "$1" "$(( $(date +%s) - inicio ))" >> "$LOGS/execucoes.tsv"; }
entrada() {  # entrada <ramo> <pasta>: copia o ramo atual para a pasta de entrada do robô
  # Se a cópia falhar, o robô NÃO roda: rodar sem o histórico gravaria por cima dele um ramo incompleto.
  if git --git-dir "$DADOS" rev-parse -q --verify "refs/heads/$1" >/dev/null; then
    git --git-dir "$DADOS" archive "refs/heads/$1" | tar -x -C "$2" || {
      echo "$(date '+%F %T') $ROBO cancelado: não consegui copiar o ramo $1 (nada foi gravado)"; registra 3; exit 3; }
  fi
}
exportar() { "$PY" "$CODIGO/servidor/exportar.py" "$DADOS" "$WWW" "$@"; }

inicio=$(date +%s); st=0
case "$ROBO" in
  ativos|eua|fundos|macro|insiders|bancos|aluguel|opcoes|empresas)
    ent=$(mktemp -d) sai=$(mktemp -d)
    entrada "$ROBO" "$ent"
    ( cd "$CODIGO" && "$PY" "scripts/$ROBO.py" "$ent" "$sai" "$@" ); st=$?
    if [ $st = 0 ] && [ -n "$(ls -A "$sai")" ]; then publicar "$ROBO" "$sai" && exportar "$ROBO" || { echo "$(date '+%F %T') $ROBO: FALHA ao gravar os dados no repositório"; st=70; }; fi
    rm -rf "$ent" "$sai" ;;
  emissores)  # precisa do catálogo de debêntures do site
    ent=$(mktemp -d) sai=$(mktemp -d) site=$(mktemp -d)
    entrada emissores "$ent"; entrada site "$site"
    ( cd "$CODIGO" && "$PY" scripts/emissores.py "$ent" "$sai" "$site/data" ); st=$?
    if [ $st = 0 ] && [ -n "$(ls -A "$sai")" ]; then publicar emissores "$sai" && exportar emissores || { echo "$(date '+%F %T') emissores: FALHA ao gravar os dados no repositório"; st=70; }; fi
    rm -rf "$ent" "$sai" "$site" ;;
  atualizar|rapido)
    mkdir -p "$TRAB/data"
    rsync -a --delete --exclude data --exclude .git "$CODIGO/" "$TRAB/"
    if [ -z "$(ls -A "$TRAB/data")" ]; then t=$(mktemp -d); entrada site "$t"; cp -a "$t/data/." "$TRAB/data/" 2>/dev/null; entrada estado "$t"; cp -an "$t/data/." "$TRAB/data/" 2>/dev/null; rm -rf "$t"; fi
    if [ "$ROBO" = rapido ]; then ( cd "$TRAB" && "$PY" scripts/atualizar.py --rapido ); st=$?
    else ( cd "$TRAB" && "$PY" scripts/atualizar.py "$@" ); st=$?; fi
    # o site é publicado mesmo com falha de alguma fonte (como no GitHub): o robô guarda o último dado bom de cada uma
    pub=$(mktemp -d); mkdir -p "$pub/data"; cp -a "$TRAB/data/." "$pub/data/"
    rm -f "$pub/data/fundos_catalogo.json"   # memória do robô (15 MB), o app não lê: fica só no ramo de estado
    publicar site "$pub" || { echo "$(date '+%F %T') site: FALHA ao gravar os dados no repositório"; st=70; }; rm -rf "$pub"
    est=$(mktemp -d); mkdir -p "$est/data"
    for p in termos cri_cra_cronogramas.json papeis_cadastrados.json curvas_hist.json fundos_hist fundos_catalogo.json; do [ -e "$TRAB/data/$p" ] && cp -a "$TRAB/data/$p" "$est/data/"; done
    publicar estado "$est" || st=70; rm -rf "$est"
    exportar site || st=70 ;;
  saude)
    sai=$(mktemp -d)
    ( cd "$CODIGO" && GIT_DIR="$DADOS" "$PY" scripts/saude.py "$sai" ); st=$?
    if [ -n "$(ls -A "$sai")" ]; then publicar saude "$sai" && exportar saude || { echo "$(date '+%F %T') saude: FALHA ao gravar os dados no repositório"; st=70; }; fi
    rm -rf "$sai" ;;
  exportar) exportar "$@" ;;
  manutencao)  # cada coleta grava os ramos de novo, sem histórico: as versões antigas são apagadas uma vez por semana
    git --git-dir "$DADOS" reflog expire --expire=now --all && git --git-dir "$DADOS" gc --prune=now --quiet; st=$?
    find "$TMPDIR" -mindepth 1 -mtime +2 -delete 2>/dev/null
    find "$LOGS" -name '*.log' -mtime +90 -delete 2>/dev/null ;;
  *) echo "robô desconhecido: $ROBO"; exit 2 ;;
esac
echo "$(date '+%F %T') $ROBO terminou com código $st em $(( $(date +%s) - inicio )) s"
registra "$st"
exit $st
