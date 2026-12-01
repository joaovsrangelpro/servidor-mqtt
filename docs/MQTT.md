# MQTT e estado da arena

O agente publica telemetria em `rover/rover03/` e assina `rover/rover03/cmd/#` com QoS 1. A ground station publica comandos no mesmo namespace e assina a telemetria do agente. Ambos assinam `arena/state` com QoS 1. A serialização e a validação em `rover/contract.py` seguem as seções 3.1 a 3.3 do contrato distribuído pela organização.

O transporte usa MQTT 3.1.1, TCP na porta 1883 ou WebSocket na 9001. A conta é `rover03`. O agente configura Last Will `offline` com QoS 1 e retain antes de conectar. Publica `online` após o SUBACK e confirma `offline` antes do encerramento gracioso. O cliente usa sessões limpas e backoff de reconexão de 1 a 8 s. O agente descarta comandos recebidos como mensagens retidas.

## Telemetria do agente

| Sufixo | Payload de exemplo | QoS | Retain |
|---|---|---|---|
| `status` | Texto `online` ou `offline` | 1 | Sim |
| `state` | `{"ts":1792650010000,"state":"IDLE"}` | 1 | Sim |
| `mode` | `{"ts":1792650010000,"mode":"MANUAL"}` | 1 | Sim |
| `battery` | `{"ts":1792650010000,"v":7.82,"pct":71.0,"i":1.3}` | 0 | Não |
| `detection` | `{"ts":1792650010000,"artifact":"cilindro","conf":0.87,"tag":4}` | 1 | Não |
| `mission` | `{"ts":1792650010000,"tags":[{"id":4,"status":"ENCONTRADA"}]}` | 1 | Sim |

O publicador gera `ts` em epoch Unix em milissegundos no momento de cada envio. O agente publica estado, modo e missão a cada mudança e ao conectar. A missão usa `"tags":[]` quando vazia e os status `ENCONTRADA` e `COLETADA`. O agente envia bateria aproximadamente a cada 700 ms quando há amostra válida. A estação integrada rotula a bateria simulada no painel. Em uma estação separada, configure `"battery_simulated":true` na configuração local para exibir esse rótulo.

O agente envia uma mensagem por identificação e omite `tag` quando a identificação não tem uma tag associada. Os artefatos aceitos são `hiperboloide`, `argola_pequena`, `argola_grande`, `cilindro` e `exotico`.

## Comandos

Todos os comandos abaixo usam retain desabilitado. A estação gera o timestamp MQTT no envio e verifica a idade e a sequência das solicitações de velocidade do navegador. O navegador envia velocidade a 10 Hz enquanto houver comando e envia zero ao soltar o controle.

| Sufixo | Payload de exemplo | QoS |
|---|---|---|
| `cmd/vel` | `{"ts":1792650010000,"linear":0.4,"angular":0.0}` | 0 |
| `cmd/stop` | `{"ts":1792650010000}` | 1 |
| `cmd/mode` | `{"ts":1792650010000,"mode":"AUTONOMO"}` | 1 |
| `cmd/arm` | `{"ts":1792650010000,"joints":[40,30,120]}` | 0 |
| `cmd/arm` | `{"ts":1792650010000,"joints":[30,30,120],"preset":"Coleta"}` | 1 |
| `cmd/gripper` | `{"ts":1792650010000,"action":"open"}` | 1 |
| `cmd/arm_joint` | `{"ts":1792650010000,"joint":"pa","angle":45}` | 1 |
| `cmd/arm_preset` | `{"ts":1792650010000,"preset":"READY"}` | 1 |

O vetor de `cmd/arm` segue a ordem `pa`, `avanco`, `elevacao`. Os tópicos próprios `cmd/arm_joint` e `cmd/arm_preset` preservam os controles da ground station da equipe. Os presets internos são `HOME`, `READY`, `COLLECT`, `TRANSPORT` e `RELEASE`. Em `cmd/gripper`, `open` seleciona `RELEASE` e `close` seleciona `COLLECT`. O tópico `mode` confirma a transição efetivada.

No perfil físico, a janela entre o envio MQTT e a recepção é de até 350 ms para `vel` e até 2,5 s para os demais comandos de atuação, com tolerância de 100 ms para adiantamento de relógio. Sincronize os relógios antes da operação. O agente descarta comandos anteriores a um rearme ou transição de modo. `stop` desarma imediatamente, inclusive quando recebido sem timestamp de um emissor anterior. O homem-morto da teleoperação atua após 400 ms sem um novo comando válido de movimento.

## Arena

O agente e a estação leem a mensagem retida do árbitro. `active` contém o ID da equipe, `run` aceita `IDLE`, `RUNNING`, `PAUSED` e `DONE`, `points` é numérico e `void` é booleano. O manifesto lê `tag`, `artifact`, `artifact_name`, `detected`, `unloaded`, `bonus` e `removed`. Um valor não nulo em `removed` indica um artefato retirado. A autonomia com rodada obrigatória exige uma rodada válida em execução para `rover03`.

Enquanto `run` é `RUNNING`, o relógio soma a `elapsed_ms` o tempo transcorrido desde `t_ref`, usando o relógio local sincronizado como estimativa da hora do servidor. O painel limita a exibição a `time_limit_ms` e usa a pontuação fornecida pela arena. `sim-arena` publica dados de árbitro somente em loopback, para testes.

Para conferir retain no broker, inicie um assinante depois da publicação e observe quais mensagens são reapresentadas. O monitor mostra o QoS e o sinalizador de retenção dos pacotes entregues à sua assinatura. A validação local cobre TCP, WebSocket e Last Will. A homologação da competição depende de ensaio no broker oficial.
