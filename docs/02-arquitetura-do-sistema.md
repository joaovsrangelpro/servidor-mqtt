# 2. Arquitetura do sistema

Anterior: [1. Visão geral](01-visao-geral.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [3. Lista de componentes](03-lista-de-componentes.md)

![Partes principais do robô montado](assets/photos/rover03-vista-anotada.jpg)

*Legenda dos números em [4.1](04-projeto-mecanico.md#41-concepção-geral).*

## 2.1 Legenda dos diagramas

Os diagramas usam a mesma convenção de cores:

| Classe | Significado |
|---|---|
| **Verde** (validado) | Funcionou na competição ou foi validado no hardware final |
| **Amarelo** (experimental) | Implementado e testado em bancada ou simulação, sem uso na operação final |
| **Vermelho** (não validado / falhou) | Planejado ou implementado, mas não funcionou na competição |
| Cinza | Infraestrutura da organização (fora do controle da equipe) |

## 2.2 Arquitetura geral

```mermaid
flowchart LR
    classDef ok fill:#d4edda,stroke:#1e7e34,color:#000
    classDef exp fill:#fff3cd,stroke:#b8860b,color:#000
    classDef fail fill:#f8d7da,stroke:#b02a37,color:#000
    classDef org fill:#e2e3e5,stroke:#6c757d,color:#000

    subgraph ROBO["Rover03"]
        ESP["ESP32 DevKit<br/>firmware V3"]:::ok
        DRV["DRV8833<br/>HW-627"]:::ok
        MOT["2x motor LEGO NXT<br/>com encoder"]:::ok
        SRV["2x servo MG996R<br/>pá inferior / superior"]:::ok
        PI["Raspberry Pi 3B<br/>robo_agente.py"]:::ok
        CAM["Câmera USB<br/>640x480"]:::ok
        PI -- "USB serial 115200<br/>JSON por linha" --> ESP
        ESP -- "PWM IN1..IN4" --> DRV --> MOT
        MOT -- "quadratura A/B" --> ESP
        ESP -- "PWM 50 Hz" --> SRV
        CAM -- USB --> PI
    end

    subgraph GS["Ground station (notebook)"]
        ST["python -m rover station<br/>painel web 127.0.0.1:8080"]:::ok
        MTX["MediaMTX local<br/>UDP 5000 / RTSP 8555 / WebRTC 8891"]:::ok
        RELAY["MediaMTX retransmissor<br/>+ proxy WHIP"]:::fail
        YOLO["yolo_gs.py"]:::exp
        ST --- MTX
        MTX --> RELAY
        MTX -- RTSP --> YOLO
    end

    subgraph ORG["Servidor da competição 192.168.50.3"]
        BRK["Broker MQTT :1883"]:::org
        WHIP["MediaMTX WHIP/WHEP :8889"]:::org
        PAINEL["Painel :8080"]:::org
    end

    PI <-- "MQTT rover/rover03/#" --> BRK
    ST <-- "MQTT cmd/* e telemetria" --> BRK
    YOLO -. "detection" .-> BRK
    PI -- "H.264 MPEG-TS UDP :5000" --> MTX
    RELAY -. "WebRTC/WHIP" .-> WHIP
    WHIP -. "WHEP câmera da arena" .-> ST
    WHIP --> PAINEL
```

### Responsabilidades

| Nó | Responsabilidade | Código |
|---|---|---|
| ESP32 | PWM dos motores, leitura dos encoders, PI de velocidade por roda, servos, watchdog de 200 ms, telemetria a 20 Hz | [`firmware/rover03_v3/src/main.cpp`](../firmware/rover03_v3/src/main.cpp) |
| Raspberry Pi | Cliente MQTT, conversão de comandos em `v`, `w`, `q1`, `q2`, homem-morto, máquina de estados do contrato, AprilTag, captura e codificação do vídeo | `~/rover/robo_agente.py` no Pi (código indisponível, ver [raspberry_pi](../raspberry_pi/README.md)) |
| Ground station | Painel de teleoperação, validação dos payloads do contrato, recepção do vídeo, retransmissão WHIP, exibição da arena | [`rover/station.py`](../rover/station.py), [`rover/ui/`](../rover/ui/), [`rover/video.py`](../rover/video.py) |
| `yolo_gs.py` | Inferência YOLO sobre o RTSP local e publicação única de `detection` | [`yolo_gs.py`](../yolo_gs.py) |
| Servidor da organização | Broker, painel dos juízes, WHIP/WHEP, câmera da arena | Fora do repositório |

## 2.3 Fluxo dos comandos de movimentação

```mermaid
sequenceDiagram
    autonumber
    participant Op as Operador
    participant UI as Painel (navegador)
    participant ST as Station (Python)
    participant B as Broker oficial
    participant PI as robo_agente.py
    participant E as ESP32

    Op->>UI: mantém seta pressionada
    loop a cada 100 ms enquanto há comando
        UI->>ST: POST /api/control (vel, linear, angular, seq, issued_ms)
        ST->>ST: valida faixa [-1,1], sequência e idade (≤ 250 ms)
        ST->>B: rover/rover03/cmd/vel (ts, linear, angular), QoS 0, sem retain
        B->>PI: entrega
        PI->>PI: v = linear x 0,25 m/s, w = angular x 1,5 rad/s
    end
    loop 20 Hz
        PI->>E: linha JSON com seq, v, w, q1, q2
        E->>E: PI por roda a cada 100 ms
    end
    Op->>UI: solta a seta
    UI->>ST: vel 0,0
    ST->>B: cmd/vel com linear = 0 e angular = 0
    Note over PI: sem cmd/vel por 0,4 s → v = w = 0 (homem-morto)
    Note over E: sem linha válida por 200 ms → motores parados (watchdog)
```

**Compensação do giro.** No firmware V3 os conjuntos motor+encoder "esquerdo" e "direito" estão fisicamente trocados; o robô anda para frente corretamente, mas gira ao contrário do `angular` recebido. Na prova, a correção foi feita no painel: o botão e a tecla "←" enviam `angular` negativo e "→" envia `angular` positivo ([`rover/ui/index.html`](../rover/ui/index.html), mapa `keyboardDirections` em [`rover/ui/app.js`](../rover/ui/app.js)). O modo autônomo **não** era compensado na versão documentada do agente (09/12); há indícios de que foi corrigido no Pi no dia da prova ([12.6](12-navegacao-autonoma.md#126-o-que-falta-para-uma-autonomia-confiável)). Ver [7.10](07-firmware-esp32.md#710-versões-do-firmware).

## 2.4 Fluxo dos comandos dos servomotores

```mermaid
flowchart LR
    classDef ok fill:#d4edda,stroke:#1e7e34,color:#000
    classDef pend fill:#fff3cd,stroke:#b8860b,color:#000
    A["Painel: Mover junta<br/>joint = pa | elevacao<br/>ângulo 0–180"]:::ok --> B["Station<br/>cmd/arm_joint<br/>{ts, joint, angle} QoS 1"]:::ok
    P["Painel: presets<br/>HOME READY COLLECT<br/>TRANSPORT RELEASE"]:::ok --> C["Station<br/>cmd/arm_preset<br/>{ts, preset} QoS 1"]:::ok
    B --> D["robo_agente.py<br/>pa → q1 ; elevacao → q2<br/>(aceito só em MANUAL)"]:::pend
    C --> D
    D --> E["Serial JSON<br/>q1, q2 em graus"]:::ok
    E --> F["ESP32<br/>constrain Q1 0–90<br/>constrain Q2 0–45"]:::ok
    F --> G["servo1.write(q1) GPIO 18<br/>servo2.write(q2) GPIO 19<br/>pulso 500–2500 µs"]:::ok
```

A caixa amarela indica que a tradução feita pelo agente precisa ser conferida no código do Pi (ver [8.6](08-raspberry-pi.md#86-mqtt-tópicos-assinados) e [PENDENCIAS_ENTREGA.md](PENDENCIAS_ENTREGA.md)). Não há sensor de posição nas pás: o valor `q1`/`q2` devolvido na telemetria é o **ângulo comandado** depois da saturação, não uma medição.

## 2.5 Fluxo da telemetria

```mermaid
flowchart LR
    classDef ok fill:#d4edda,stroke:#1e7e34,color:#000
    classDef warn fill:#f8d7da,stroke:#b02a37,color:#000
    E["ESP32 a cada 50 ms<br/>v_ref v_med w_med ref_e vel_e ref_d vel_d<br/>pwm_e pwm_d enc_e enc_d q1 q2 bateria falhas"]:::ok --> PI["robo_agente.py"]:::ok
    PI --> S["status online/offline<br/>QoS 1 retain + Last Will"]:::ok
    PI --> M["mode {ts,mode}<br/>QoS 1 retain"]:::ok
    PI --> T["state {ts,state}<br/>QoS 1 retain"]:::ok
    PI --> MI["mission {ts,tags}<br/>QoS 1 retain"]:::ok
    PI --> BAT["battery {ts,v,pct,i}<br/>sem sensor real"]:::warn
    S & M & T & MI & BAT --> BR["Broker oficial"]
    BR --> GS["Station: painel Telemetria"]
    BR --> J["Painel dos juízes"]
```

O campo `bateria` vem do GPIO 34, que ficou sem divisor resistivo. O valor é ruído e não representa a tensão real da bateria (ver [5.8](05-projeto-eletrico.md#58-medição-de-bateria)).

## 2.6 Fluxo da transmissão de vídeo local

```mermaid
flowchart LR
    classDef ok fill:#d4edda,stroke:#1e7e34,color:#000
    C["Câmera USB<br/>/dev/video0"]:::ok --> A["robo_agente.py<br/>OpenCV 640x480"]:::ok
    A -- "quadros BGR via stdin" --> F["ffmpeg libx264<br/>baseline, sem B-frames, 1 fatia<br/>GOP = fps, 1200 kbps"]:::ok
    F -- "MPEG-TS UDP :5000" --> M["MediaMTX local<br/>path pov"]:::ok
    M -- "WebRTC 127.0.0.1:8891" --> P["Painel: POV do rover"]:::ok
    M -- "RTSP 127.0.0.1:8555/pov" --> Y["yolo_gs.py (opcional)"]
    D["rover/rover03/gs/video<br/>{host, port} ou GS_HOST"] -. "destino" .-> A
```

O agente só envia vídeo quando conhece o destino: pela variável `GS_HOST` no `rover.env` ou pela mensagem `rover/rover03/gs/video`. Sem destino, o log do agente mostra `video=None`.

## 2.7 Integração de vídeo planejada com a arena

```mermaid
flowchart LR
    classDef ok fill:#d4edda,stroke:#1e7e34,color:#000
    classDef fail fill:#f8d7da,stroke:#b02a37,color:#000
    classDef org fill:#e2e3e5,stroke:#6c757d,color:#000
    M["MediaMTX local<br/>RTSP :8555/pov"]:::ok --> R["MediaMTX retransmissor<br/>forward → whip://127.0.0.1:porta/uuid/rover/rover03/whip"]:::fail
    R --> X["WhipProxy (rover/video.py)<br/>injeta Authorization Basic rover03:senha"]:::fail
    X -- "HTTP POST SDP" --> W["Servidor :8889<br/>/rover/rover03/whip"]:::org
    R -. "mídia WebRTC UDP :8189" .-> W
    W --> P["Painel oficial<br/>arena.html?path=rover/rover03"]:::org
    W2["Servidor :8889<br/>/arena/whep"]:::org -. "WebRTC" .-> I["iframe da station<br/>http://192.168.50.3:8080/arena.html"]:::fail
```

Os dois caminhos em vermelho dependem de WebRTC entre o notebook e o servidor. Nenhum deles funcionou na prova. No caso da câmera da arena, os indícios apontam para uma configuração sem `arena_url`, e não para uma falha de WebRTC; a análise está em [16.5](16-resultados-da-competicao.md#165-análise-das-falhas-de-vídeo).

## 2.8 Máquina de estados do rover

Estados e modos do contrato, como implementados no `robo_agente.py` (documentação de 09/12/2026).

```mermaid
stateDiagram-v2
    direction LR
    [*] --> IDLE
    IDLE --> NAVEGACAO: MANUAL, robô em movimento
    NAVEGACAO --> IDLE: MANUAL, robô parado
    IDLE --> BUSCA: cmd/mode AUTONOMO, ESP32 conectado
    BUSCA --> BUSCA_ARTEFATO: tag confirmada em 3 quadros
    BUSCA_ARTEFATO --> BUSCA: tag perdida por mais de 0,5 s
    BUSCA_ARTEFATO --> ARTEFATO_ENCONTRADO: alinhado a 0,25 m da tag
    ARTEFATO_ENCONTRADO --> COLETA: cmd/mode MANUAL
    COLETA --> BUSCA: cmd/mode AUTONOMO, tag COLETADA
    BUSCA --> IDLE: cmd/stop ou perda do broker
    BUSCA_ARTEFATO --> IDLE: cmd/stop ou perda do broker
    note right of NAVEGACAO
        Modo MANUAL: usado na prova
        depois do primeiro alvo
    end note
    note right of BUSCA_ARTEFATO
        Modo AUTONOMO: experimental,
        usado na prova até o primeiro alvo
    end note
```

Segundo os integrantes, a prova começou em **AUTONOMO**; ao chegar ao primeiro alvo, o robô passou **automaticamente** para **MANUAL** e ficou nesse modo até o fim. Na versão de 09/12, a transição `ARTEFATO_ENCONTRADO → COLETA` exigia um comando do operador; a troca automática indica uma alteração posterior, que não pôde ser conferida no código.

Pela lógica documentada do agente, em `MANUAL` o estado publicado é `IDLE` (parado) ou `NAVEGACAO` (em movimento); `COLETA` só é publicado quando o operador passa para MANUAL a partir de `ARTEFATO_ENCONTRADO`. Como o registro do artefato coletado foi feito no sistema oficial durante a prova é uma informação a confirmar ([PENDENCIAS_ENTREGA.md](PENDENCIAS_ENTREGA.md)). Pilotar em `NAVEGACAO` com modo `MANUAL` gera, por desenho do contrato, o alerta de autonomia para o juiz; o agente reporta esse estado com fidelidade.

## 2.9 Sequência de operação manual

```mermaid
sequenceDiagram
    autonumber
    participant Op as Operador
    participant GS as Ground station
    participant B as Broker
    participant R as Rover
    Op->>GS: inicia station --video com .env da arena
    GS->>B: conecta (usuário rover03)
    R->>B: status=online, mode=MANUAL, state=IDLE (retidos)
    B->>GS: telemetria → painel "Rover online"
    Op->>B: uma vez: gs/video com host = IP do notebook e port = 5000, retido
    R->>GS: vídeo UDP → POV no painel
    loop Navegação até o artefato
        Op->>GS: setas (10 Hz)
        GS->>B: cmd/vel
        B->>R: cmd/vel → rodas
    end
    Op->>GS: presets / Mover junta (pá inferior, pá superior)
    GS->>B: cmd/arm_preset / cmd/arm_joint
    B->>R: servos
    Op->>GS: Parada de emergência (Esc) quando necessário
    GS->>B: cmd/stop (QoS 1)
```

## 2.10 Fluxo de aproximação autônoma (experimental)

```mermaid
flowchart TD
    classDef exp fill:#fff3cd,stroke:#b8860b,color:#000
    S([AUTONOMO]):::exp --> B{"Tag candidata<br/>visível?"}:::exp
    B -- não --> G["Gira 0,5 rad/s por 0,6 s<br/>pausa 0,6 s"]:::exp --> B
    B -- sim --> C{"Confirmada em<br/>3 quadros?"}:::exp
    C -- não --> B
    C -- sim --> F["Filtra tx, tz (α = 0,5)<br/>ang = atan2(tx, tz)"]:::exp
    F --> A{"|ang| ≥ 0,25 rad?"}:::exp
    A -- sim --> R["v = 0<br/>w = sat(−1,5·ang, ±0,8)"]:::exp --> L
    A -- não --> V["v = min(0,12 ; 0,3·(tz − 0,25)), v ≥ 0<br/>w = sat(−1,5·ang, ±0,8)"]:::exp --> L
    L{"Tag perdida<br/>> 0,5 s?"}:::exp -- sim --> B
    L -- não --> P{"|tz − 0,25| ≤ 0,03 m<br/>e |ang| < 0,25?"}:::exp
    P -- não --> F
    P -- sim --> E["Para: ARTEFATO_ENCONTRADO<br/>mission: ENCONTRADA"]:::exp
```

Parâmetros do `robo_agente.py` segundo a documentação de 09/12/2026. Testado com o ESP32 e as rodas no ar, e usado na prova até o primeiro alvo, por relato dos integrantes. Ver [12. Navegação autônoma](12-navegacao-autonoma.md).
