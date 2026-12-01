# MQTT e estado da arena

O escopo do agente é `rover/rover03/`. A estação assina a mesma telemetria, assina `arena/state` e publica apenas comandos da equipe. Agente e estação tratam `arena/state` como leitura. O emissor separado `sim-arena` exerce o papel de árbitro somente no broker de teste em loopback.

A implementação usa MQTT 3.1.1 via TCP na porta 1883 ou WebSocket na 9001, conforme a configuração. A conta é `rover03`. Defina credenciais em ambiente privado. O agente configura Last Will `offline` com QoS 1 e retain, publica `online` após receber SUBACK e publica `offline` com confirmação antes do encerramento gracioso. A reconexão usa backoff de 1 a 8 s. Sessões iniciam limpas e comandos retidos recebidos são descartados.

## Telemetria publicada pelo agente

| Sufixo | Conteúdo | QoS | Retain |
|---|---|---|---|
| `status` | Texto `online` ou `offline` | 1 | Sim |
| `state` | Texto `IDLE`, `BUSCA`, `NAVEGACAO`, `BUSCA_ARTEFATO`, `ARTEFATO_ENCONTRADO` ou `COLETA` | 1 | Sim |
| `mode` | Texto `MANUAL` ou `AUTONOMO`, depois de efetivar a transição | 1 | Sim |
| `battery` | `{"ts":0,"v":0.0,"pct":0.0,"i":0.0}`, 1,43 Hz com amostras válidas. Inclui `"simulated":true` em simulação | 0 | Não |
| `detection` | `{"ts":0,"artifact":"cilindro","conf":0.95,"tag":11}`. Omite `tag` sem associação válida | 1 | Não |
| `mission` | `{"ts":0,"tags":{"11":"COLETADA"}}`. Valores `ENCONTRADA` e `COLETADA` | 1 | Sim |

`ts` é epoch Unix em milissegundos. Os valores zerados da tabela ilustram tipos e não representam amostras.

## Comandos da estação

A tabela registra as escolhas provisórias isoladas em `rover/contract.py`. Compare nomes de campos, payloads, esquema de autenticação, QoS de comando, `mission` e a fórmula do relógio com o documento oficial quando estiver disponível. Os tópicos e valores de telemetria da tabela anterior vêm dos requisitos fornecidos.

| Sufixo | Payload nesta implementação | QoS de publicação |
|---|---|---|
| `cmd/vel` | `{"linear":0.4,"angular":0.0,"ts":0}`. Valores normalizados em −1 a +1. Angular positivo gira à esquerda | 0 |
| `cmd/stop` | Objeto JSON ou payload vazio. Para imediatamente e desarma | 1 |
| `cmd/mode` | `{"mode":"AUTONOMO","ts":0}` ou `MANUAL`. A confirmação chega por `mode` | 1 |
| `cmd/arm` | `{"joint":"pa","angle":45,"ts":0}` ou `{"preset":"READY","ts":0}`. Juntas `pa`, `avanco`, `elevacao`. Presets `HOME`, `READY`, `COLLECT`, `TRANSPORT`, `RELEASE` | 1 |
| `cmd/gripper` | `{"action":"open","ts":0}` escolhe `RELEASE`. `close` escolhe `COLLECT` | 1 |

O agente assina `cmd/#` com QoS 1. Em hardware, comandos de atuação usam timestamp obrigatório que precede a recepção em até 350 ms para `vel` e até 2,5 s para os demais, com 100 ms de tolerância para adiantamento do relógio. Comandos anteriores a um rearme ou transição de modo são descartados. Sincronize relógios antes da operação. A estação envia novos comandos somente com MQTT conectado e, para movimento, preserva o instante gerado pelo navegador.

## Arena

O parser lê `round`, `round_id`, `active`, `run`, `elapsed_ms`, `t_ref`, `ts`, `time_limit_ms`, `points`, `void` e `manifest`. Interpreta `active` e `run` como booleanos. `void` é uma lista de tags removidas. Cada elemento do manifesto contém `tag` e pode conter `artifact`, `name`, `detection_points`, `discharge_points`, `autonomy_bonus` e `removed`. O parser também aceita um objeto indexado por tag.

O relógio estimado soma a `elapsed_ms` a diferença não negativa entre o instante atual e `t_ref` enquanto `active && run`, usa `ts` quando `t_ref` é zero e limita o valor a `time_limit_ms`. O painel exibe a pontuação publicada pela arena. A implementação não atribui pontuação por conta própria.
