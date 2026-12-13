# 5. Projeto elétrico e eletrônico

Anterior: [4. Projeto mecânico](04-projeto-mecanico.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [6. Instruções de montagem](06-instrucoes-de-montagem.md)

## 5.1 Convenções

| Marcação | Significado |
|---|---|
| **[DS]** | Valor nominal de datasheet ou catálogo. Não medido pelo grupo |
| **[EST]** | Estimativa teórica calculada neste documento |
| **[MED]** | Valor medido pelo grupo (com a origem indicada) |
| **[LIM]** | Limite de operação que não deve ser ultrapassado |
| **[A CONFIRMAR]** | Sem evidência suficiente; ver [PENDENCIAS_ENTREGA.md](PENDENCIAS_ENTREGA.md) |

A pinagem desta página foi conferida contra [`firmware/rover03_v3/src/main.cpp`](../firmware/rover03_v3/src/main.cpp) (variante final). As ligações físicas de cada pino da DRV8833 e as cores dos cabos vêm do documento de estado do projeto (09/12/2026). Bateria, reguladores, chaves e conectores foram identificados nas fotografias e nos vídeos de 10 e 11/12/2026.

## 5.2 Arquitetura elétrica funcional

```mermaid
flowchart LR
    classDef pend fill:#fff3cd,stroke:#b8860b,color:#000
    classDef ok fill:#d4edda,stroke:#1e7e34,color:#000

    BAT["Bateria LiPo 3S<br/>11,1 V, 4500 mAh"]:::ok
    SW["Chave geral"]:::ok
    DIST["Placa de distribuição<br/>conectores tipo XT60"]:::ok
    REG["4x LM2596<br/>tensão e destino de cada um<br/>não registrados"]:::pend

    BAT -- "conector tipo T" --> SW --> DIST --> REG

    PI["Raspberry Pi 3B"]:::ok
    ESP["ESP32 DevKit"]:::ok
    DRV["HW-627 / DRV8833"]:::ok
    ML["Motor NXT<br/>conjunto 'E' do firmware"]:::ok
    MR["Motor NXT<br/>conjunto 'D' do firmware"]:::ok
    S1["Servo MG996R Q1<br/>pá inferior"]:::ok
    S2["Servo MG996R Q2<br/>pá superior"]:::ok
    CAM["Câmera USB"]:::ok

    REG -. "5 V, micro-USB" .-> PI
    PI -- "USB: dados + 5 V" --> ESP
    PI -- USB --> CAM
    REG -. "VCC (e EEP), ≤ 10,8 V" .-> DRV
    ESP -- "GPIO 14, 32 → IN4, IN3" --> DRV
    ESP -- "GPIO 27, 26 → IN2, IN1" --> DRV
    DRV -- "OUT3/OUT4: branco, preto" --> ML
    DRV -- "OUT1/OUT2: branco, preto" --> MR
    ML -- "A amarelo → GPIO 21<br/>B azul → GPIO 22" --> ESP
    MR -- "A amarelo → GPIO 4<br/>B azul → GPIO 13" --> ESP
    ESP -- "3V3 → verde (encoders)" --> ML & MR
    REG -. "5–6 V, vermelho" .-> S1 & S2
    ESP -- "GPIO 18 → laranja" --> S1
    ESP -- "GPIO 19 → laranja" --> S2

    GND(("GND comum")):::ok
    PI --- GND
    ESP --- GND
    DRV --- GND
    S1 --- GND
    S2 --- GND
    ML -- "vermelho" --- GND
    MR -- "vermelho" --- GND
    REG --- GND
    BAT --- GND
```

Diagrama funcional (não é esquema elétrico com componentes passivos). As setas tracejadas indicam a divisão provável dos ramos. A ordem entre chave e distribuição e a ligação de cada regulador foram deduzidas das fotografias. O grupo não tem mais acesso ao robô para conferi-las.

## 5.3 Pinagem do ESP32 (firmware final)

| GPIO | Constante no firmware | Direção | Interface | Ligado a | Função |
|---|---|---|---|---|---|
| 14 | `MOTOR_E_IN1` | Saída | PWM (`analogWrite`, 8 bits) | DRV8833 IN4 | Motor "E": PWM para frente |
| 32 | `MOTOR_E_IN2` | Saída | PWM | DRV8833 IN3 | Motor "E": PWM para trás |
| 27 | `MOTOR_D_IN1` | Saída | PWM | DRV8833 IN2 | Motor "D": PWM para frente |
| 26 | `MOTOR_D_IN2` | Saída | PWM | DRV8833 IN1 | Motor "D": PWM para trás |
| 21 | `ENC_E_A` | Entrada (pull-up interno) | Interrupção `CHANGE` | Encoder "E", fio amarelo (canal A) | Quadratura |
| 22 | `ENC_E_B` | Entrada (pull-up interno) | Interrupção `CHANGE` | Encoder "E", fio azul (canal B) | Quadratura |
| 4 | `ENC_D_A` | Entrada (pull-up interno) | Interrupção `CHANGE` | Encoder "D", fio amarelo (canal A) | Quadratura |
| 13 | `ENC_D_B` | Entrada (pull-up interno) | Interrupção `CHANGE` | Encoder "D", fio azul (canal B) | Quadratura |
| 18 | `PINO_SERVO1` | Saída | PWM de servo (ESP32Servo, 500–2500 µs) | Servo Q1, fio laranja | Pá inferior |
| 19 | `PINO_SERVO2` | Saída | PWM de servo (500–2500 µs) | Servo Q2, fio laranja | Pá superior |
| 34 | `PINO_BATERIA` | Entrada analógica (somente entrada) | ADC | **Não ligado** (sem divisor) | Medição de bateria prevista |
| USB (UART0, GPIO 1/3) | `Serial` | Bidirecional | CP2102, 115200 baud | Raspberry Pi | Comandos e telemetria JSON |

**Pinos evitados de propósito:** GPIO 0, 2, 5, 12 e 15 (pinos de *strapping* do boot; o GPIO 2 também tem LED em muitas placas e atrapalha a gravação se o encoder o mantiver em nível alto). O GPIO 34 só funciona como entrada.

**"E" e "D" no firmware × lado físico.** Os nomes vêm do firmware V3. Com esse firmware, o robô anda para frente corretamente, mas gira ao contrário do comandado. O diagnóstico registrado na integração é que o conjunto "E" (motor 14/32 + encoder 21/22) está fisicamente à direita. A fiação não foi alterada; a compensação foi feita no painel da ground station. Ao reproduzir o robô, **ligue cada motor e o seu próprio encoder no mesmo conjunto** e siga o procedimento de identificação de lados de [6.6](06-instrucoes-de-montagem.md#etapa-6--inicialização-e-calibração).

## 5.4 Driver DRV8833 (placa HW-627)

| Pino da placa | Ligação | Observação |
|---|---|---|
| VCC | Alimentação dos motores, **9 V na bancada** | **[LIM]** 2,7–10,8 V [DS]. 12 V danifica o CI |
| GND | Terra comum | Com ESP32, fontes e encoders |
| IN1, IN2 | GPIO 26, GPIO 27 | Ponte do motor "D" |
| IN3, IN4 | GPIO 32, GPIO 14 | Ponte do motor "E" |
| OUT1, OUT2 | Motor "D" (fios branco e preto do NXT) | — |
| OUT3, OUT4 | Motor "E" (fios branco e preto do NXT) | — |
| EEP (nSLEEP) | **Ligado ao VCC** | O jumper J2 da placa não manteve o pino alto; os motores só funcionaram com EEP em VCC [MED: observado na integração] |
| ULT (nFAULT) | Não ligado | Saída de falha (dreno aberto). Se for ligada a um GPIO, meça antes a tensão no pino: um pull-up para VCC danificaria o ESP32 |

**Lógica de acionamento (firmware):** para frente, PWM no IN1 do par e 0 no IN2; para trás, o inverso; parado, 0 nos dois (modo de roda livre/*coast* do DRV8833). Não há pino de enable.

**Especificação nominal [DS] (TI DRV8833):** 1,5 A RMS por ponte e 2 A de pico, com proteção interna de sobrecorrente, sobretemperatura e subtensão.

## 5.5 Motores e encoders LEGO NXT

Cabo NXT de 6 vias:

| Cor | Função | Ligação |
|---|---|---|
| Branco | Potência do motor (M1) | OUTx da DRV8833 |
| Preto | Potência do motor (M2) | OUTx da DRV8833 |
| Vermelho | GND do encoder | Terra comum |
| Verde | Alimentação do encoder | **3V3 do ESP32** (assim os sinais saem em 3,3 V, sem conversor de nível) |
| Amarelo | Canal A do encoder | GPIO 21 ("E") ou GPIO 4 ("D") |
| Azul | Canal B do encoder | GPIO 22 ("E") ou GPIO 13 ("D") |

Se um motor girar ao contrário do esperado, inverta os fios branco e preto **ou** os pinos IN do par no firmware, e confira o sinal do encoder correspondente (`ENC_*_SINAL`). Na integração, todas as correções de lado e polaridade foram feitas no código.

Durante os testes, houve **mau contato nos fios do encoder na protoboard** (um lado parava de contar ou contava valores como 6 ou 36). O primeiro suspeito quando um encoder trava é o encaixe dos fios.

## 5.6 Servomotores MG996R

| Fio | Ligação |
|---|---|
| Marrom | GND comum |
| Vermelho | **5–6 V de fonte separada**. Nunca pelo 3V3/5V do ESP32 nem pela linha dos motores |
| Laranja | Sinal: GPIO 18 (Q1, pá inferior) ou GPIO 19 (Q2, pá superior) |

Recomendação registrada: se o ESP32 reiniciar quando um servo se mover, instalar um capacitor eletrolítico de cerca de 1000 µF entre + e − da alimentação dos servos, próximo a eles. A instalação desse capacitor na montagem final é [A CONFIRMAR].

## 5.7 Alimentação, comunicação USB e terra comum

### 5.7.1 Configuração validada em bancada (até 09/12/2026)

| Ramo | Fonte | Consumidores |
|---|---|---|
| 5 V lógico | USB do Raspberry Pi | ESP32 (pela porta USB, que também transporta a serial) |
| Motores | Fonte de bancada de 9 V | DRV8833 → motores NXT |
| Servos | Fonte de bancada de 5–6 V | 2× MG996R |
| Raspberry Pi | Fonte de 5,1 V / 2,5 A no micro-USB | Pi, câmera, ESP32 |

**Todos os terras precisam estar interligados:** GND do ESP32, GND da DRV8833, negativo da fonte dos motores, negativo da fonte dos servos e fios vermelhos dos encoders. Sem a referência comum, os sinais de PWM e de encoder não têm referência e os motores não respondem.

### 5.7.2 Configuração embarcada usada na competição

A alimentação embarcada foi identificada nas fotografias de 11/12/2026:

| Elemento | Identificação | Situação |
|---|---|---|
| Bateria | LiPo FLOUREON 3S, 11,1 V, 4500 mAh | Confirmada pela etiqueta e pelo cabo de balanceamento de 4 vias |
| Conector | Tipo T (Deans) | Confirmado. Cores do chicote invertidas (ver [5.7.3](#573-polaridade-do-conector-da-bateria)) |
| Chave geral | Alavanca, corpo laranja, "16A 250VAC" | Presente. Corrente nominal em CC não indicada |
| Interruptor verde | Balancim redondo, I/O | Presente. Circuito comandado [A CONFIRMAR] |
| Distribuição | Placa com conectores amarelos do tipo XT60 | Presente |
| Conversores | 4 módulos LM2596 | Presentes. Tensões não medidas; cargas não registradas |
| Fusível | — | Não identificado |

![Quatro reguladores LM2596 no painel lateral](assets/photos/reguladores-lm2596-painel.jpg)

![Chave geral, conector da bateria e interruptor verde, vistos de cima](assets/photos/distribuicao-energia-chaves.jpg)

O que se pode afirmar sobre os ramos:

- Uma bateria 3S carregada chega a 12,6 V. A DRV8833 aceita no máximo 10,8 V [DS], então **não pode ser ligada direto à bateria**. Sua tensão de alimentação na prova não foi registrada.
- Uma das saídas dos reguladores termina em um plugue micro-USB, compatível com a entrada do Raspberry Pi.
- Cada LM2596 fornece até 3 A [DS]. O Raspberry Pi 3B pede fonte de 2,5 A, e os dois MG996R travados somam cerca de 5 A [EST]. Um único módulo não cobre esse pico dos servos.

**Divisão dos quatro módulos.** Não foi anotada, e não pode mais ser verificada. Um integrante supõe, de memória e sem certeza, que dois módulos alimentavam os motores, um para cada. Isso não identifica os motores: a HW-627 tem uma única entrada `VCC` para as duas pontes, o que não combina com um regulador para cada motor de tração. Se a lembrança se referir aos **servomotores**, a divisão seria esta:

| Módulo | Carga provável | Base |
|---|---|---|
| 1 | Raspberry Pi | Plugue micro-USB visível nas fotografias |
| 2 | Servo da pá inferior | Hipótese |
| 3 | Servo da pá superior | Hipótese |
| 4 | DRV8833 (os dois motores de tração) | Hipótese: ela precisa de um regulador, por causa do limite de 10,8 V |

É uma divisão **compatível com os requisitos dos componentes, não a ligação confirmada** do robô.

**Ao reproduzir o robô**, ajuste cada LM2596 em vazio, com multímetro, **antes** de ligar a carga: 5,1 V para o Raspberry Pi, 5 a 6 V para os servos e até 9 V para a DRV8833, tensão validada em bancada. Esses valores são os requisitos dos componentes, não as medições do robô original.

### 5.7.3 Polaridade do conector da bateria

> **Atenção.** No robô construído, o fio **vermelho** da bateria encontra o fio **preto** do robô, e vice-versa. A cor do fio do lado do robô **não indica a polaridade**.

![Conector da bateria com as cores do chicote invertidas](assets/photos/conector-bateria-polaridade.jpg)

Antes de conectar uma bateria, identifique o positivo com um multímetro e siga-o até a entrada `IN+` dos reguladores. Não confie na cor. A inversão da polaridade pode destruir os conversores e tudo o que está depois deles. Em uma reprodução, refaça o chicote com vermelho no positivo e preto no negativo.

### 5.7.4 Comunicação USB serial

- O ESP32 aparece no Pi como `/dev/ttyUSB0` (ponte CP2102) e no Mac como `/dev/cu.usbserial-0001`.
- 115200 baud, 8N1, uma mensagem JSON por linha terminada em `\n`.
- **Ao abrir a porta serial, o ESP32 reinicia** (linha DTR). O agente espera cerca de 2 s antes de enviar comandos. O `monitor_passivo.py` abre a porta com DTR/RTS desligados para não reiniciar a placa.
- A câmera USB e o ESP32 compartilham o hub USB interno do Raspberry Pi 3B (o mesmo CI que fornece a Ethernet).

## 5.8 Medição de bateria

O firmware lê o GPIO 34 e multiplica por `BATERIA_FATOR = 0.0085` (valor provisório). **O divisor resistivo nunca foi instalado**: o pino está flutuando e o campo `bateria` da telemetria oscila entre 0 e cerca de 3,4. O agente converte esse valor em percentual com `BAT_V_MIN = 6,6 V` e `BAT_V_MAX = 8,4 V` (faixa provisória de uma bateria 2S) e publica `i = 0` (não há sensor de corrente). Essa faixa **não corresponde à bateria usada**, que é 3S (cerca de 9,0 a 12,6 V). Portanto, o tópico `battery` publicado na prova **não representa a bateria real**.

Os vídeos de 11/12 mostram no painel leituras de `0% / 0.00 V` e de cerca de 3,4 V, coerentes com um pino flutuante.

Para uma revisão futura, um divisor que leve a tensão máxima da bateria a no máximo ~3,0 V no pino (o ADC do ESP32 é pouco linear perto de 3,3 V) e uma calibração com multímetro resolveriam o problema (ver [17](17-limitacoes-e-trabalhos-futuros.md)).

## 5.9 Dimensionamento: corrente e potência

### 5.9.1 Valores de referência

| Grandeza | Valor | Tipo |
|---|---|---|
| DRV8833: corrente por ponte | 1,5 A RMS; 2 A pico | [DS] |
| DRV8833: tensão de motor | 2,7–10,8 V | [DS] [LIM] |
| Motor NXT: corrente de rotor travado | ≈ 2 A a 9 V | Valor de referência registrado no documento de estado; não medido |
| MG996R: corrente de travamento | ≈ 2,5 A a 6 V | [DS] catálogo de fabricantes genéricos |
| MG996R: corrente em movimento | ≈ 0,5–0,9 A a 6 V | [DS] catálogo |
| Raspberry Pi 3B: fonte recomendada | 5,1 V / 2,5 A | [DS] |

### 5.9.2 Estimativas

**Margem do driver.** Um motor NXT travado (≈ 2 A) atinge o pico do DRV8833 e excede sua corrente contínua (1,5 A) [EST]. Bloqueios prolongados das rodas (encosto em parede ou artefato) tendem a acionar a proteção de sobrecorrente do CI, desligando a ponte temporariamente. O documento de estado já classificava a DRV8833 como "no limite" para os NXT sob carga.

**Pior caso de potência (limite superior teórico, cargas travadas simultaneamente) [EST]:**

| Ramo | Cálculo | Potência |
|---|---|---|
| Motores | 2 × 2 A × 9 V | 36 W |
| Servos | 2 × 2,5 A × 6 V | 30 W |
| Raspberry Pi (capacidade da fonte) | 2,5 A × 5,1 V | 12,8 W |
| **Total** | | **≈ 79 W** |

Esse valor não ocorre em operação normal; serve para dimensionar fusível, bitola de cabos e corrente de pico dos reguladores. A fonte dos servos deve suportar pelo menos 5 A de pico para os dois MG996R travados [EST].

**Velocidades [EST].** Com a escala do agente (0,25 m/s e 1,5 rad/s):

- roda a 0,25 m/s → ω = v/r = 0,25 / 0,02808 ≈ 8,9 rad/s ≈ 85 rpm;
- giro de 1,5 rad/s com L = 0,12 m → diferença de ±0,09 m/s em cada roda;
- comando simultâneo de linear e angular máximos → roda externa a 0,34 m/s, acima de `V_MAX = 0,30 m/s`: a antecipação já passa de 255 e o PWM satura. O controle perde autoridade nessa combinação.

**Resolução do encoder [EST].** 2π·0,02808/219 ≈ 0,806 mm por contagem. No período de controle de 100 ms, uma contagem equivale a ≈ 8,1 mm/s; a 0,25 m/s há ≈ 31 contagens por período.

### 5.9.3 Medições

Os vídeos de 11/12 mostram o visor da fonte de bancada durante os testes do robô montado:

| Situação | Tensão no visor | Corrente no visor | Potência calculada |
|---|---|---|---|
| Robô andando na bancada (11:07) | 12,00 V | 0,385 a 0,413 A | 4,6 a 5,0 W |
| Pás em movimento, rodas paradas (11:08) | 12,00 V | 0,365 a 0,438 A | 4,4 a 5,3 W |

São leituras pontuais em vídeo, sem registro contínuo. O visor não capta picos curtos de partida ou travamento, e não está documentado quais cargas estavam nesse canal. **Não use esses valores para dimensionar fusível ou reguladores.**

Com 11,1 V × 4,5 Ah ≈ 50 Wh e perto de 5 W, a autonomia teórica ficaria em torno de 10 h [EST]. É um limite otimista, sem carga real de condução. A autonomia não foi medida.

Não há medições de tensão sob carga, temperatura ou corrente de pico.

## 5.10 Proteções elétricas existentes

| Proteção | Situação |
|---|---|
| Proteções internas da DRV8833 (sobrecorrente, sobretemperatura, subtensão) | Presentes no CI [DS]; saída nFAULT não monitorada |
| Watchdog de 200 ms no ESP32 | Implementado e testado em bancada |
| Homem-morto de 0,4 s e parada por perda do broker no agente | Implementados (agente do Pi) |
| Chave geral | Presente: corta a alimentação manualmente |
| Fusível | **Não identificado** nas fotografias [A CONFIRMAR] |
| Proteção contra inversão de polaridade | Não identificada. Risco agravado pelas cores invertidas do chicote ([5.7.3](#573-polaridade-do-conector-da-bateria)) |
| Proteção contra descarga excessiva da LiPo | Não identificada. A tensão da bateria não é medida pelo robô |
| Botão de desligamento do Raspberry Pi | Há um módulo com botão ligado ao GPIO do Pi na montagem de 10/12. **Função e software não confirmados** |

## 5.11 Problemas de interferência e alimentação observados

Relatados pelos integrantes para os testes de integração:

- **Instabilidade da comunicação USB**, incluindo **reinicialização do hub USB do Raspberry Pi**.
- **Instabilidade do Wi-Fi.**

Não há logs (`dmesg`, `journalctl`) dessas ocorrências no material disponível. Análise técnica:

1. No Raspberry Pi 3B, as portas USB e a Ethernet passam por um único hub interno. Um reset desse hub desconecta **ao mesmo tempo** o ESP32 (`/dev/ttyUSB0`) e a câmera (`/dev/video0`). O agente perde a serial (o watchdog do ESP32 para os motores em 200 ms) e a captura de vídeo.
2. Causas compatíveis com o sintoma (hipóteses, não comprovadas):
   - **queda de tensão no 5 V do Pi** quando motores e servos puxam corrente, se as alimentações compartilham bateria/regulador ou retorno de terra (o Pi 3B sinaliza subtensão abaixo de ~4,63 V);
   - **ruído conduzido pelo terra comum**, com correntes de motor e servo retornando pelo mesmo caminho dos sinais USB;
   - **ruído irradiado** pelos cabos de motor (PWM) próximos aos cabos USB;
   - consumo do ESP32 e da câmera alimentados pelas portas USB do Pi.
3. Diagnóstico recomendado: `dmesg -w` durante movimentos (procure `usb ... reset`, `USB disconnect`), `vcgencmd get_throttled` (bit 0 = subtensão atual, bit 16 = subtensão desde o boot) e repetir o teste com o Pi alimentado por fonte independente.

## 5.12 Recomendações para revisões futuras

Estas recomendações **não fazem parte da montagem realizada**:

1. Fonte dedicada e bem dimensionada para o Raspberry Pi (regulador de 5,1 V com folga de corrente), separada da alimentação dos atuadores; terra em estrela, com retorno dos motores e servos direto à bateria.
2. Capacitores de desacoplamento junto à DRV8833 e aos servos; ferrites nos cabos USB.
3. Cabos de motor trançados e afastados dos cabos USB e da câmera.
4. Hub USB alimentado externamente para o ESP32 e a câmera, ou comunicação Pi–ESP32 por UART dos GPIO (3,3 V), eliminando a dependência do hub interno.
5. Ponte H com folga para a corrente de travamento do NXT, ou limitação de corrente; monitorar nFAULT com divisor/pull-up adequado.
6. Divisor resistivo calibrado no GPIO 34 e, se possível, sensor de corrente (ex.: INA219) para publicar `battery` real.
7. Fusível no positivo da bateria, alarme de tensão para LiPo 3S e chicote refeito com as cores corretas.
8. Substituir a protoboard por placa soldada ou conectores com trava.
