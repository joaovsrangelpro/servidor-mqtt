# 14. Manual de operação

Anterior: [13. Instalação e configuração](13-instalacao-e-configuracao.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [15. Testes e validação](15-testes-e-validacao.md)

Este manual supõe o robô montado e o software instalado. Operação recomendada: duas pessoas, uma no painel e outra perto do robô, pronta para desligar a chave geral.

## 14.1 Inspeção antes de ligar

- [ ] Chave geral desligada e bateria desconectada.
- [ ] Bateria sem inchaço, dano ou fio exposto. Meça cada célula: uma LiPo 3S carregada tem cerca de 12,6 V (4,2 V por célula). Não opere abaixo de cerca de 3,3 V por célula.
- [ ] Nenhum fio perto das rodas, das bielas ou das pás.
- [ ] Encoders, HW-627 e bornes do ESP32 firmes.
- [ ] Câmera firme e apontada para frente.
- [ ] Cabos USB do ESP32 e da câmera encaixados no Raspberry Pi.
- [ ] Área livre à frente das pás: elas se movem ao energizar.

O robô **não mede a própria bateria**. O valor mostrado no painel não é real. Use um multímetro ou um alarme de LiPo.

## 14.2 Conexão da bateria

> **As cores não indicam a polaridade neste robô.** O vermelho da bateria encontra o preto do chicote do robô. Leia [5.7.3](05-projeto-eletrico.md#573-polaridade-do-conector-da-bateria) e use somente o par de conectores original.

1. Mantenha a chave geral desligada.
2. Encaixe o conector tipo T até o fim. O formato impede o encaixe invertido, mas não corrige um chicote montado errado.
3. Afaste as mãos das pás e ligue a chave geral.

Se houver cheiro, fumaça ou aquecimento, desligue a chave e desconecte a bateria.

## 14.3 Inicialização do robô

1. O ESP32 liga e leva as pás para `Q1 = 0` (no piso) e `Q2 = 0` (aberta).
2. O Raspberry Pi inicia, e o serviço `rover-agente` sobe sozinho.
3. O agente abre a serial e a câmera e tenta se conectar ao broker. Sem rede, tenta de novo a cada 1 a 8 s.

O robô começa em `MANUAL` e `IDLE`, parado.

## 14.4 Conexão Wi-Fi

O Raspberry Pi 3B só usa **2,4 GHz**. Cadastre a rede antes do dia da prova, com os comandos de [8.14](08-raspberry-pi.md#814-rede). O notebook deve estar na mesma rede.

## 14.5 Conexão SSH

```bash
ssh <usuario>@robotica1.local
```

Se o nome não for encontrado, use o IP. O notebook também precisa estar na rede do robô. Se a chave do host tiver mudado por reinstalação do sistema, confirme que é o seu Pi antes de removê-la com `ssh-keygen -R robotica1.local`.

## 14.6 Verificação do agente

```bash
systemctl status rover-agente
journalctl -u rover-agente -n 30 --no-pager
```

Linha esperada, a cada 5 s:

```text
modo=MANUAL estado=IDLE mqtt=True esp32=True video=<IP do notebook> tags=[]
```

| Campo | Se estiver errado |
|---|---|
| `mqtt=False` | Rede, endereço ou senha no `rover.env` |
| `esp32=False` | Cabo USB ou porta serial ([18.3](18-solucao-de-problemas.md#183-esp32-e-comunicação-serial)) |
| `video=None` | Destino de vídeo não configurado ([14.9](#149-configuração-do-destino-de-vídeo)) |

## 14.7 Ground station e operação manual

```bash
set -a; . ./.env; set +a
.venv/bin/python -m rover station --video --config config/gs.local.json
```

Abra `http://127.0.0.1:8080`. Use `127.0.0.1`, não o IP do notebook. Espere **Rover online**, modo `MANUAL`.

### Movimentação

| Ação | Comando |
|---|---|
| Andar, recuar e girar | Segurar as setas do teclado ou os botões do painel |
| Parar | Soltar a seta. O robô também para se o painel perder o foco ou a conexão |
| Ajustar a velocidade | Controle **Limite manual** (padrão 45%; o vídeo do teste de 11/12 mostra 60%) |

Comece devagar. A janela do navegador precisa estar em foco. O gamepad tem o giro invertido neste robô.

O aviso "Navegação em curso. O rover exige modo autônomo nesta etapa." aparece quando o robô se move em `MANUAL`. É uma regra do contrato: **não impede a teleoperação**, mas o juiz vê o alerta.

### Controle das pás

Em **Mecanismo de coleta**, escolha a junta, digite o ângulo e clique em **Mover junta**.

| Objetivo | Pá inferior (Q1) | Pá superior (Q2) |
|---|---|---|
| Preparar | 0 (no piso) | 0 (aberta) |
| Fechar sobre a peça | manter | aumentar até prender, no máximo 45 |
| Levantar | aumentar, no máximo 90 | manter |
| Soltar | 0 | 0, e depois recuar o robô |

1. Prepare as pás e aproxime o robô devagar, com a peça centralizada.
2. Feche a pá superior aos poucos. Se o servo zumbir, reduza alguns graus.
3. Confirme pelo vídeo ou visualmente que a peça está presa.
4. Transporte em velocidade baixa.
5. Baixe a pá inferior, abra a superior e **só então recue**.

**Evite Q1 e Q2 no máximo ao mesmo tempo.** A inferior sobe e a superior desce; sem uma peça entre elas, as pás podem se tocar e forçar os servos. Essa conclusão vem das posições observadas em vídeo, não de um teste.

Os botões de preset (**Inicial**, **Preparar**, **Coletar**, **Transportar**, **Descarregar**) estavam sem calibração em 09/12, todos em 90/90, o que leva as duas pás ao extremo. Teste cada um com o robô parado antes de usá-lo.

## 14.8 Registro de artefatos

A ground station **não publica detecções**. Na prova, os integrantes conseguiram registrar artefatos no sistema oficial, mas o procedimento usado não foi documentado [A CONFIRMAR]. O que o contrato prevê:

- `detection` deve ser publicada pela equipe, uma vez por artefato. No projeto, isso era função do `yolo_gs.py`, que depende do modo autônomo e não foi usado na prova.
- `state` e `mission` são publicados pelo agente do robô.

Não publique uma `detection` com identificação digitada pelo operador como se fosse do YOLO. Antes da prova, combine com o juiz o procedimento aceito para operação manual.

## 14.9 Configuração do destino de vídeo

O Raspberry Pi envia o vídeo por UDP e precisa do IP do notebook. Esse IP muda com a rede.

```bash
ipconfig getifaddr en0                 # IP do notebook no macOS (no Linux: hostname -I)
set -a; . ./.env; set +a
mosquitto_pub -h "$MQTT_HOST" -p "$MQTT_PORT" -u rover03 -P "$MQTT_PASSWORD" \
    -q 1 -r -t rover/rover03/gs/video -m '{"host":"<IP_DO_NOTEBOOK>","port":5000}'
```

Aqui o `-r` (retenção) é adequado: é uma **configuração**, e o robô precisa recebê-la mesmo se conectar depois. Ao terminar, apague a mensagem retida:

```bash
mosquitto_pub -h "$MQTT_HOST" -p "$MQTT_PORT" -u rover03 -P "$MQTT_PASSWORD" \
    -q 1 -r -n -t rover/rover03/gs/video
```

> **Nunca use `-r` em comandos de movimento, modo, pás ou parada.** O broker entregaria o comando antigo a cada reconexão. O agente ignora comandos retidos, mas isso é uma proteção adicional, não uma licença para retê-los.

Alternativa: definir `GS_HOST` no `rover.env` do Pi e reiniciar o serviço. Esse valor tem prioridade sobre o tópico.

Para enviar o vídeo ao painel oficial, clique em **Ativar WHIP** com o POV funcionando e espere **WebRTC conectado**. Confirme a imagem em `http://192.168.50.3:8080/arena.html?path=rover/rover03`. **A retransmissão não funcionou na competição.** Depois do clique, leia o estado ao lado do botão: ele indica onde a conexão parou ([18](18-solucao-de-problemas.md)).

## 14.10 Procedimento usado na competição (ARENA-5G)

A rede da prova se chamava `ARENA-5G`, mas o Raspberry Pi a detectou em **2437 MHz**, na faixa de 2,4 GHz. Por isso o Pi 3B, que não opera em 5 GHz, conseguiu se conectar.

```bash
# No Raspberry Pi: conferir nome e frequência
nmcli -f ACTIVE,SSID,FREQ,SIGNAL device wifi list
```

| Passo | Onde | Ação |
|---|---|---|
| 1 | Notebook | Entrar na `ARENA-5G` e anotar o IP (`ipconfig getifaddr en0`) |
| 2 | Pi | Conectar à `ARENA-5G` e conferir `MQTT_HOST=192.168.50.3` no `rover.env` |
| 3 | Pi | `sudo systemctl restart rover-agente`, se o `rover.env` mudou |
| 4 | Notebook | `nc -vz -G 3 192.168.50.3 1883` |
| 5 | Notebook | Carregar o `.env` e ler o `status` com `mosquitto_sub` |
| 6 | Notebook | Publicar `gs/video` com o IP do passo 1 |
| 7 | Notebook | Iniciar a station e abrir o painel |
| 8 | Painel | Conferir "Rover online", `MANUAL` e o POV |
| 9 | Painel | Testar setas, pás e **Parada de emergência** |
| 10 | Painel | Acionar **Autônomo** para a aproximação do primeiro alvo |
| 11 | Painel | Na chegada, o robô passou sozinho para `MANUAL`. Conferir o modo e seguir a coleta pelo painel |
| 12 | Painel | Continuar em `MANUAL` até o fim da prova |

Os passos 1, 4, 5 e 7 aparecem no histórico de comandos do notebook. Os passos 10 a 12 vêm do relato dos integrantes. Os demais foram reconstruídos da documentação e do funcionamento observado, e devem ser confirmados pelos integrantes.

Durante a aproximação, mantenha uma pessoa perto do robô: ele não desvia de obstáculos. O botão **Manual** fica desabilitado nessa fase; para interromper, use a **Parada de emergência**. Se o robô não passar sozinho para `MANUAL` ao chegar, clique em **Manual**.

No passo 7, as últimas inicializações registradas foram:

```bash
MQTT_HOST=192.168.50.3 MQTT_PORT=1883 .venv-local/bin/python -m rover station --config config/gs.lab.json --video
```

**Não repita esse comando como está.** O `gs.lab.json` não tem a URL da câmera da arena e abre o painel na porta 8081. Use `--config config/gs.local.json`, como em [14.7](#147-ground-station-e-operação-manual).

## 14.11 Parada de emergência

| Situação | Ação |
|---|---|
| Movimento inesperado | Soltar a seta; depois **Esc** ou **Parada de emergência** |
| Painel sem resposta | Desligar a **chave geral** do robô |
| Fumaça, cheiro ou aquecimento | Chave geral, desconectar a bateria e afastar-se |

A parada pelo painel usa MQTT: **depende da rede e do agente**. As paradas automáticas (0,4 s no agente e 200 ms no ESP32) zeram as rodas, mas as pás mantêm a última posição. O corte que não depende de software é a chave geral.

Após uma parada pelo painel, o robô volta a `MANUAL` e aceita comandos novos sem rearme.

## 14.12 Desligamento

1. Com a peça solta e o robô parado, deixe as pás em 0/0.
2. Apague o destino retido do vídeo ([14.9](#149-configuração-do-destino-de-vídeo)).
3. No Pi:
   ```bash
   sudo systemctl stop rover-agente
   sudo shutdown -h now
   ```
4. Espere o LED verde do Pi parar de piscar.
5. Desligue a chave geral e desconecte a bateria.
6. Encerre a station com **Ctrl+C**.
7. Guarde a LiPo em local seguro, em tensão de armazenamento (cerca de 3,8 V por célula) se ficar dias sem uso.
