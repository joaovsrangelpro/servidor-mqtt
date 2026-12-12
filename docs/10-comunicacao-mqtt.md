# 10. Comunicação MQTT

Anterior: [9. Ground station](09-ground-station.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [11. Visão computacional](11-visao-computacional.md)

Referência normativa: [contrato oficial da competição](../contrato_competicao.md), seções 1 a 3. Implementação da ground station: [`rover/contract.py`](../rover/contract.py) e [`rover/mqtt.py`](../rover/mqtt.py). Implementação do robô: `robo_agente.py` (documentação de 09/12/2026, ver [8.6](08-raspberry-pi.md#86-mqtt-tópicos-assinados)).

## 10.1 Identificação, autenticação e permissões

| Item | Valor |
|---|---|
| ID da equipe | `rover03` (usuário MQTT e caminho do vídeo `rover/rover03`) |
| Senha | Entregue pela organização a cada equipe. **Não versionada**: fica no `.env` da ground station e no `~/rover/rover.env` do Pi |
| Permissão de escrita | Somente `rover/rover03/#` (o broker recusa o resto) |
| Protocolo | MQTT 3.1.1, TCP 1883 (WebSocket 9001 também previsto no contrato) |
| Sessão | Limpa (`clean_session=True`), reconexão automática a cada 1–8 s |
| Client IDs | Station: `rover03-gs-<aleatório>`; agente de referência: `rover03-pi-<aleatório>` |
| `ts` | Epoch Unix em milissegundos, em todos os payloads JSON |

## 10.2 Tópicos oficiais publicados pela equipe (telemetria)

| Tópico | Publicador | Payload | QoS / retain | Frequência |
|---|---|---|---|---|
| `rover/rover03/status` | Agente (Pi) | Texto `online` / `offline`; **Last Will `offline`** | 1 / retain | Ao conectar |
| `rover/rover03/state` | Agente | `{"ts":…,"state":"IDLE"\|"BUSCA"\|"NAVEGACAO"\|"BUSCA_ARTEFATO"\|"ARTEFATO_ENCONTRADO"\|"COLETA"}` | 1 / retain | A cada mudança |
| `rover/rover03/mode` | Agente | `{"ts":…,"mode":"MANUAL"\|"AUTONOMO"}` | 1 / retain | A cada mudança |
| `rover/rover03/battery` | Agente | `{"ts":…,"v":7.82,"pct":71.0,"i":1.3}` (V, %, A) | 0 / sem retain | 1–2 Hz (agente: ≈ 1,4 Hz) |
| `rover/rover03/detection` | `yolo_gs.py` (experimental) | `{"ts":…,"artifact":"cilindro","conf":0.87,"tag":4}` | 1 / **sem retain** | Uma por artefato |
| `rover/rover03/mission` *(opcional)* | Agente | `{"ts":…,"tags":[{"id":4,"status":"ENCONTRADA"\|"COLETADA"}]}` | 1 / retain | A cada mudança |

Artefatos válidos em `detection.artifact`: `hiperboloide`, `argola_pequena`, `argola_grande`, `cilindro`, `exotico`. O contrato proíbe publicar `detection` repetidamente para "tentar" classes; vale a primeira.

## 10.3 Tópicos oficiais de comando (ground station → robô)

| Tópico | Payload | QoS publicado pela station | Uso no rover03 |
|---|---|---|---|
| `rover/rover03/cmd/vel` | `{"ts":…,"linear":-1..1,"angular":-1..1}` (+ = frente / girar à esquerda) | 0 | 10 Hz enquanto há comando; zeros ao soltar |
| `rover/rover03/cmd/stop` | `{"ts":…}` | 1 | Parada de emergência |
| `rover/rover03/cmd/mode` | `{"ts":…,"mode":"MANUAL"\|"AUTONOMO"}` | 1 | O robô confirma em `rover/rover03/mode` |
| `rover/rover03/cmd/arm` | `{"ts":…,"joints":[graus,…],"preset":"Coleta"}` | 0 (1 com `preset`) | Aceito pelo agente; o painel do rover03 usa as extensões abaixo |
| `rover/rover03/cmd/gripper` | `{"ts":…,"action":"open"\|"close"}` | 1 | Mapeado para os presets RELEASE/COLLECT; sem botão no painel |

**Homem-morto (contrato):** parar os motores se passar mais de 0,5 s sem `cmd/vel` ou se a conexão com o broker cair. Implementação: 0,4 s no agente e 200 ms no watchdog do ESP32.

**Nunca publique comandos com retain.** Um comando retido seria reentregue a cada reconexão; o agente ignora comandos retidos e a station nunca os publica assim.

## 10.4 Extensões internas do projeto (dentro de `rover/rover03/`)

O contrato permite que uma ground station própria use outros tópicos dentro de `rover/<id>/`.

| Tópico | Publicador → assinante | Payload | QoS / retain | Finalidade |
|---|---|---|---|---|
| `cmd/arm_joint` | Station → agente | `{"ts":…,"joint":"pa"\|"elevacao","angle":graus}` | 1 / não | Mover uma pá (`pa` = Q1 inferior, `elevacao` = Q2 superior) |
| `cmd/arm_preset` | Station → agente | `{"ts":…,"preset":"HOME"\|"READY"\|"COLLECT"\|"TRANSPORT"\|"RELEASE"}` | 1 / não | Posições prontas |
| `cmd/target` | Operador → agente | `{"tag":4}` ou `{"tag":null}` | 1 / não | Restringir a autonomia a uma tag |
| `gs/video` | Operador (ou versão antiga do `yolo_gs.py`) → agente | `{"host":"<IP>","port":5000}` | 1 / **retain** | Destino do vídeo. É configuração, não comando: o retain é apropriado para que o agente receba o destino ao reconectar |
| `pi/ip` | Agente → operador | `{"ts":…,"ip":"x.x.x.x"}` | retain | Localizar o Pi em outra rede (só na versão mais recente do agente) |

## 10.5 Tópico do servidor: `arena/state`

Publicado pela organização (retido, somente leitura). A station e o agente assinam com QoS 1.

```json
{"round": 3, "round_id": 12, "active": "rover03", "run": "RUNNING",
 "elapsed_ms": 125300, "t_ref": 1792650000000, "ts": 1792650010000, "time_limit_ms": 600000,
 "points": 14, "void": false,
 "manifest": [{"tag": 1, "artifact": "cilindro", "artifact_name": "Cilindro 1",
               "detected": 1, "unloaded": 3, "bonus": null, "removed": null}]}
```

- Tempo em andamento = `elapsed_ms + (agora_servidor − t_ref)` com `run = RUNNING`.
- `removed` não nulo indica artefato derrubado e retirado da rodada.
- O agente usa o `ts` desta mensagem para corrigir o relógio do Pi.

## 10.6 Publicadores e assinantes

```mermaid
flowchart LR
    GS["Station"] -- "cmd/vel, cmd/stop, cmd/mode<br/>cmd/arm_joint, cmd/arm_preset" --> B(("Broker"))
    OP["Operador<br/>mosquitto_pub"] -- "gs/video (retido), cmd/target" --> B
    Y["yolo_gs.py"] -- "detection" --> B
    PI["robo_agente.py"] -- "status, state, mode<br/>battery, mission, pi/ip" --> B
    ORG["Servidor"] -- "arena/state" --> B
    B -- "cmd/#, gs/video, arena/state" --> PI
    B -- "telemetria + arena/state" --> GS
    B -- "status, state, mode, mission, arena/state" --> Y
    B -- "telemetria" --> J["Painel dos juízes"]
```

## 10.7 Exemplos

Carregue as credenciais sem eco antes (`set -a; . ./.env; set +a`). `B` resume os parâmetros de conexão:

```bash
B="-h $MQTT_HOST -p ${MQTT_PORT:-1883} -u rover03 -P $MQTT_PASSWORD"

# Acompanhar tudo do rover e o estado da arena
mosquitto_sub $B -v -t 'rover/rover03/#' -t 'arena/state'

# Modo e parada (QoS 1, sem retain)
mosquitto_pub $B -q 1 -t rover/rover03/cmd/mode -m '{"mode":"MANUAL"}'
mosquitto_pub $B -q 1 -t rover/rover03/cmd/stop -m '{}'

# Andar para frente a 50% por ~2 s (cmd/vel precisa chegar a 10 Hz, senão o homem-morto para as rodas)
for i in $(seq 20); do echo '{"linear":0.5,"angular":0}'; sleep 0.1; done \
  | mosquitto_pub $B -t rover/rover03/cmd/vel -l

# Destino do vídeo (configuração retida; única mensagem com -r)
mosquitto_pub $B -q 1 -r -t rover/rover03/gs/video -m '{"host":"<IP_DA_GROUND_STATION>","port":5000}'
# Remover o destino retido ao final
mosquitto_pub $B -q 1 -r -n -t rover/rover03/gs/video
```

Alternativa sem Mosquitto instalado no notebook: `.venv/bin/python -m rover mqtt-monitor` (mostra tópico, QoS, retenção e conteúdo de toda a telemetria e dos comandos da equipe).

O `ts` é opcional para o agente do rover03; para seguir o contrato à risca, inclua `"ts":<epoch_ms>`.

## 10.8 Configurações de broker

### 10.8.1 Broker local de desenvolvimento

| Opção | Configuração | Uso |
|---|---|---|
| Mosquitto no notebook | [`config/mosquitto.local.conf`](../config/mosquitto.local.conf): `listener 1883 127.0.0.1`, `allow_anonymous true`, sem persistência. Iniciar com `./scripts/broker.sh` | Simulação em processos separados (agente de referência, station `--local-broker`) |
| Broker em memória | Embutido em `./scripts/simulate.sh` | Simulação integrada |
| Mosquitto no Raspberry Pi | `sudo apt install mosquitto`; o Mosquitto 2.x sem configuração escuta só em `localhost` e aceita conexão anônima. No Pi, `MQTT_HOST=127.0.0.1` no `rover.env` | Bancada sem a rede da organização |
| Túnel SSH para o broker do Pi | `ssh -N -L 18883:127.0.0.1:1883 <usuario>@robotica1.local` no notebook; depois `MQTT_HOST=127.0.0.1 MQTT_PORT=18883` sem `MQTT_PASSWORD` | Ground station e `yolo_gs.py` em modo teste lendo o broker do Pi |

Com broker anônimo, inicie a station com `--local-broker` e remova a senha do ambiente (`env -u MQTT_PASSWORD ...`).

### 10.8.2 Broker oficial da competição

| Item | Valor usado em 11/12/2026 |
|---|---|
| Servidor | `192.168.50.3` |
| MQTT | `192.168.50.3:1883` (TCP), usuário `rover03`, senha da equipe |
| Painel | `http://192.168.50.3:8080/` (`arena.html`, `arena.html?path=rover/rover03`) |
| WHIP | `http://192.168.50.3:8889/rover/rover03/whip` (Basic `rover03:<senha>`) |
| WHEP da arena | `http://192.168.50.3:8889/arena/whep` |
| Mídia WebRTC | UDP 8189 no servidor |
| Rede Wi-Fi | `ARENA-5G` (operando em 2437 MHz, 2,4 GHz) |

`.env` da ground station (modelo em [`.env.example`](../.env.example)):

```bash
MQTT_HOST=192.168.50.3
MQTT_PORT=1883
MQTT_TRANSPORT=tcp
MQTT_PASSWORD=<senha da equipe>
WHIP_HOST=192.168.50.3
WHIP_AUTH=basic
WHIP_PASSWORD="$MQTT_PASSWORD"     # expandido apenas quando o arquivo é carregado por um shell (set -a; . ./.env)
```

## 10.9 Validação

| Item | Evidência | Resultado |
|---|---|---|
| Formatos, QoS e retain da station | Testes `test_mqtt_contract.py` e `test_rover.py` (executados nesta auditoria) | Aprovado |
| TCP, WebSocket, autenticação, Last Will e reconexão | `test_mqtt_tcp_ws_auth_last_will_and_reconnection` com broker local (executado nesta auditoria) | Aprovado |
| Broker oficial na prova | Relato dos integrantes: estados atualizados e artefatos registrados no sistema oficial | Funcionou |
