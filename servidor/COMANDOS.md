# Comandos do servidor WF

Rodar no teclado da VAIO (SSH fica desligado). O GitHub é cuidado pelo Claude:
você não roda `git` — o Claude mescla os PRs e avisa quando há algo novo para `wf-atualizar`.

Atenção à grafia: é **`systemctl`** (tudo junto), não "system ctl".
E **`wf-publicar` é um serviço**, não um comando: sempre com `sudo systemctl start wf-publicar`.

---

## 1. Ver o estado de tudo
Robôs, publicação, backup, proteções:
```
wf-status
```

## 2. Colocar o app novo no ar (depois que o Claude mescla PRs)
```
sudo wf-atualizar                 # baixa o código novo e pede "sim"
sudo systemctl start wf-publicar  # publica no Cloudflare
```
A publicação também roda sozinha num timer; `wf-publicar` é só para publicar na hora.
Se o `wf-atualizar` disser "o servidor já está na versão mais recente", não há nada novo.

## 3. Rodar um robô na mão
Normalmente rodam sozinhos nos horários. Para forçar um:
```
sudo systemctl start wf@NOME.service
```
`NOME` é um destes:

| NOME         | o que traz                                                        |
|--------------|-------------------------------------------------------------------|
| `atualizar`  | taxas, curvas, dólar, inflação, crédito e o SND (debêntures/CRI/CRA) — ~20 min |
| `ativos`     | bolsa (ações, FIIs, ETFs)                                          |
| `fundos`     | fundos                                                            |
| `eua`        | bolsa americana                                                   |
| `macro`      | indicadores macro / FRED                                          |
| `bancos`     | saúde dos bancos                                                  |
| `emissores`  | emissores de debêntures                                           |
| `empresas`   | fundamentos de empresas                                           |
| `aluguel`    | aluguel de ações (B3)                                             |
| `opcoes`     | opções (B3)                                                       |
| `insiders`   | negócios de insiders                                              |
| `rapido`     | dados "rápidos" do site                                           |
| `saude`      | confere a saúde de todas as fontes                               |
| `manutencao` | manutenção                                                       |

`snd_negocios` **não** é robô (é uma fonte dentro do `atualizar`); rodar `wf@snd_negocios.service` dá erro.

## 4. Quando um robô falha (diagnóstico)
```
systemctl status wf@NOME.service
journalctl -xeu wf@NOME.service
```

## 5. Zerar um "serviços com falha" no wf-status
```
sudo systemctl reset-failed wf@NOME.service
```

## 6. Receita completa para publicar o que o Claude acabou de mesclar
```
sudo wf-atualizar
sudo systemctl start wf-publicar
```
