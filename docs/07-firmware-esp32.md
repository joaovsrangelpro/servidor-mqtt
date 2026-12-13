# 7. Firmware ESP32

Anterior: [6. Instruções de montagem](06-instrucoes-de-montagem.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [8. Raspberry Pi](08-raspberry-pi.md)

Fonte: [`firmware/rover03_v3/src/main.cpp`](../firmware/rover03_v3/src/main.cpp) — **variante final "V3 + calibração dos servos"**. Todas as constantes e equações abaixo foram extraídas desse arquivo.

> O firmware em [`firmware/esp32/`](../firmware/esp32/) é o de referência do repositório e **não roda no robô** (ver [firmware/README.md](../firmware/README.md)).

## 7.1 Organização do código

O firmware é um único arquivo Arduino (PlatformIO, placa `esp32dev`) com laço cooperativo, sem RTOS explícito:

| Bloco | Funções | Período |
|---|---|---|
| Recepção serial | `leSerial()` → `processaComando()` | A cada iteração do `loop()` |
| Watchdog | `verificaWatchdog()` | A cada iteração |
| Servos | `aplicaServos()` | A cada iteração |
| Controle | `cicloControle()` → `calculaVelocidades()`, `controlePI()`, `acionaMotor()` | 100 ms (`CONTROLE_MS`) |
| Telemetria | `enviaTelemetria()` | > 50 ms (`TELEMETRIA_MS`), ≈ 20 Hz |
| Encoders | `isrEncoderE()`, `isrEncoderD()` (ISR em IRAM) | Em cada borda de A ou B |

Dependências: `bblanchon/ArduinoJson@^7.0.0` e `madhephaestus/ESP32Servo@^3.0.0`.

## 7.2 Pinagem

Ver a tabela completa em [5.3](05-projeto-eletrico.md#53-pinagem-do-esp32-firmware-final). Resumo:

| Função | Constantes | GPIO |
|---|---|---|
| Motor "E" (IN1, IN2) | `MOTOR_E_IN1`, `MOTOR_E_IN2` | 14, 32 |
| Motor "D" (IN1, IN2) | `MOTOR_D_IN1`, `MOTOR_D_IN2` | 27, 26 |
| Encoder "E" (A, B) | `ENC_E_A`, `ENC_E_B` | 21, 22 |
| Encoder "D" (A, B) | `ENC_D_A`, `ENC_D_B` | 4, 13 |
| Servos Q1, Q2 | `PINO_SERVO1`, `PINO_SERVO2` | 18, 19 |
| Bateria (ADC) | `PINO_BATERIA` | 34 (não ligado) |

## 7.3 Constantes

| Constante | Valor | Situação |
|---|---|---|
| `L_RODAS` | 0,12 m | Estimada ("confirmar") |
| `RAIO_RODA` | 0,02808 m | Medida (diâmetro 56,16 mm) |
| `CONTAGENS_VOLTA` | 219 | Medida (quadratura completa) |
| `ENC_E_SINAL`, `ENC_D_SINAL` | −1, −1 | Motores espelhados no chassi |
| `PWM_MAX` | 255 | Resolução padrão de 8 bits do `analogWrite` |
| `V_MAX` | 0,30 m/s | Velocidade atribuída ao PWM máximo na antecipação (não medida) |
| `KP`, `KI` | 300, 600 | Não calibrados com o robô no peso final |
| `INTEGRAL_MAX` | 0,3 | Anti-windup |
| `FILTRO_ALFA` | 0,5 | Filtro da velocidade medida |
| `CONTROLE_MS` | 100 ms | Período do controle |
| `Q1_MIN`, `Q1_MAX` | 0°, 90° | **Calibração final** |
| `Q2_MIN`, `Q2_MAX` | 0°, 45° | **Calibração final** |
| `WATCHDOG_MS` | 200 ms | — |
| `TELEMETRIA_MS` | 50 ms | — |
| `BATERIA_FATOR` | 0,0085 | Provisório; sem divisor instalado |

## 7.4 Ponte H e PWM

Cada motor usa um par de entradas da DRV8833, sem pino de enable (`acionaMotor`):

| PWM calculado | IN1 do par | IN2 do par | Efeito |
|---|---|---|---|
| `pwm > 0` | `analogWrite(pwm)` | 0 | Frente |
| `pwm < 0` | 0 | `analogWrite(−pwm)` | Ré |
| `pwm = 0` | 0 | 0 | Roda livre (*coast*) |

O PWM é saturado em ±255. A frequência do PWM é a padrão do `analogWrite` do core Arduino-ESP32 (não é configurada no código). A linha `analogWriteResolution(8)` foi removida durante a integração, porque no core 3.x essa função exige o pino como parâmetro; a resolução padrão já é de 8 bits.

## 7.5 Leitura dos encoders

Leitura em **quadratura completa (×4)**: cada mudança em A ou B gera interrupção (`attachInterrupt(..., CHANGE)` nos quatro pinos, com `INPUT_PULLUP`). A ISR forma o índice de 4 bits com o estado anterior e o atual de (A, B) e soma o valor da tabela:

```
TABELA_QUAD = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0}
estado = ((estado << 2) | (A << 1 | B)) & 0x0F
contagem += TABELA_QUAD[estado]
```

Transições inválidas (dois bits mudando de uma vez) somam 0 e são tratadas como ruído.

## 7.6 Velocidade das rodas e cinemática diferencial

**Velocidade de cada roda** (`calculaVelocidades`, a cada Δt ≈ 0,1 s), com `s` = sinal do encoder, `R` = raio e `N` = contagens por volta:

$$
v_k^{\text{bruta}} = s \cdot \Delta n_k \cdot \frac{2\pi R}{N} \cdot \frac{1}{\Delta t},
\qquad
\hat v_k = \alpha\, v_k^{\text{bruta}} + (1-\alpha)\,\hat v_{k-1},\quad \alpha = 0{,}5
$$

**Cinemática direta** (odometria), com `L` = distância entre rodas:

$$
v_{\text{med}} = \frac{\hat v_e + \hat v_d}{2},
\qquad
\omega_{\text{med}} = \frac{\hat v_d - \hat v_e}{L}
$$

**Cinemática inversa** (`cicloControle`), com ω > 0 = giro anti-horário visto de cima:

$$
v_e^{\text{ref}} = v - \omega\,\frac{L}{2},
\qquad
v_d^{\text{ref}} = v + \omega\,\frac{L}{2}
$$

## 7.7 Controle de velocidade (PI com antecipação)

Para cada roda (`controlePI`):

$$
e = v^{\text{ref}} - \hat v,
\qquad
I \leftarrow \operatorname{sat}_{\pm 0{,}3}\!\left(I + e\,\Delta t\right)
$$

$$
u = \underbrace{\frac{v^{\text{ref}}}{V_{\max}}\,255}_{\text{antecipação}} + K_P\,e + K_I\,I,
\qquad
\text{PWM} = \operatorname{sat}_{\pm 255}\big(\operatorname{int}(u)\big)
$$

- Se $|v^{\text{ref}}| < 0{,}001$ m/s, o motor é desligado (PWM = 0) e o integrador é zerado.
- Contribuição máxima do integrador: $K_I \cdot I_{\max} = 600 \times 0{,}3 = 180$ unidades de PWM.
- Um erro de 0,1 m/s produz $K_P \cdot 0{,}1 = 30$ unidades de PWM na parcela proporcional.
- Os ganhos foram mantidos deliberadamente sem calibração fina porque o peso do robô ainda iria mudar. Na bancada, com rodas no ar, o controle funcionou; em velocidades muito baixas, o atrito pode não ser vencido até o integrador compensar.
- Não há rampa de aceleração no firmware.

### Limites de velocidade

O firmware não impõe limite explícito a `v` e `ω`; o limite efetivo é a saturação do PWM. Na teleoperação, o agente do Pi limita `v` a 0,25 m/s e `ω` a 1,5 rad/s (ver [5.9.2](05-projeto-eletrico.md#592-estimativas) para a saturação na combinação de ambos).

## 7.8 Protocolo serial

USB serial a **115200 baud**, uma mensagem JSON por linha terminada em `\n`.

**Pi → ESP32 (comando):**

```json
{"seq":105,"v":0.20,"w":-0.10,"q1":45,"q2":20}
```

| Campo | Unidade | Obrigatório | Tratamento |
|---|---|---|---|
| `v` | m/s (+ = frente) | Sim | Referência linear |
| `w` | rad/s (+ = anti-horário) | Sim | Referência angular |
| `q1` | graus | Não | Saturado em [0, 90]; ausente = mantém o anterior |
| `q2` | graus | Não | Saturado em [0, 45]; ausente = mantém o anterior |
| `seq` | — | Não | Ignorado (útil para depuração) |

A mensagem só é aceita se contiver `v` **e** `w`; JSON inválido é ignorado. Cada mensagem válida renova o watchdog. O Pi deve enviar continuamente, a 20 Hz.

**ESP32 → Pi (telemetria, ≈ 20 Hz):**

```json
{"v_ref":0.2,"v_med":0.19,"w_med":0.0,"ref_e":0.2,"vel_e":0.19,"ref_d":0.2,"vel_d":0.2,
 "pwm_e":150,"pwm_d":142,"enc_e":1214,"enc_d":1132,"q1":45,"q2":20,"bateria":0.03,"falhas":[]}
```

| Campo | Significado |
|---|---|
| `v_ref` | Velocidade linear pedida (m/s) |
| `v_med`, `w_med` | Velocidades linear e angular medidas pelos encoders |
| `ref_e`, `ref_d` | Referências de cada roda (m/s) |
| `vel_e`, `vel_d` | Velocidades filtradas de cada roda (m/s) |
| `pwm_e`, `pwm_d` | PWM aplicado (−255 a 255) |
| `enc_e`, `enc_d` | Contagens acumuladas, com o sinal corrigido |
| `q1`, `q2` | **Ângulos comandados** após a saturação (não são medidos) |
| `bateria` | Leitura do GPIO 34 × 0,0085 (ruído: pino sem divisor) |
| `falhas` | `[]` normal; `["watchdog"]` sem comando válido |

Ao abrir a porta serial, o ESP32 reinicia (DTR); aguarde cerca de 2 s antes de enviar comandos.

## 7.9 Watchdog e perda de comunicação

Se passar mais de **200 ms** sem mensagem válida:

1. `v` e `ω` de referência são zerados;
2. na primeira detecção, `paraMotores()` zera os PWM e os integradores;
3. `falhas` passa a conter `"watchdog"`;
4. `cicloControle()` continua medindo velocidades, mas não aciona os motores;
5. **os servos mantêm o último ângulo** (zerá-los poderia bater o mecanismo).

A próxima mensagem válida desativa o watchdog. Esse mecanismo cobre travamento ou queda do agente, desconexão do cabo USB e reset do hub USB do Pi.

Ao ligar, os servos vão para **0°/0°** (variante final; na V3 original iam para 90°/90°).

## 7.10 Versões do firmware

```mermaid
flowchart LR
    classDef used fill:#d4edda,stroke:#1e7e34,color:#000
    classDef no fill:#e2e3e5,stroke:#6c757d,color:#000
    A["V2 / 2b<br/>borda só do canal A<br/>~48 contagens/volta"]:::no --> B["V3 original (10/11/2026)<br/>quadratura ×4, PI, 219 cont./volta<br/>servos 0–180°, início 90°/90°<br/>= flash do ESP32 em 10/12"]:::no
    B --> C["V3-lados (10/12)<br/>troca motor+encoder E↔D<br/>NÃO usada"]:::no
    B --> D["V3 + calibração dos servos (10/12, 19:38)<br/>Q1 0–90°, Q2 0–45°, início 0°/0°<br/>VARIANTE FINAL"]:::used
```

| Variante | Arquivo | Diferença | Uso |
|---|---|---|---|
| V3 original | [`historico/main_v3_original.cpp`](../firmware/rover03_v3/historico/main_v3_original.cpp) | Base. Confirmada byte a byte contra a flash do ESP32 (backup de 10/12/2026: SHA-256 da aplicação idêntico ao `firmware.bin` do projeto original) | Instalada até 10/12 |
| V3-lados | [`historico/main_v3_correcao_lados.cpp`](../firmware/rover03_v3/historico/main_v3_correcao_lados.cpp) | Troca os conjuntos (motor 14/32 + encoder 21/22) ↔ (motor 27/26 + encoder 4/13). Corrige o sentido do giro sem alterar o andar para frente | **Não usada** |
| **V3 + calibração dos servos** | [`src/main.cpp`](../firmware/rover03_v3/src/main.cpp) | `Q1_MAX` 180 → 90; `Q2_MAX` 180 → 45; posição inicial 90/90 → 0/0; saturação aplicada também na recepção (`constrain` em `processaComando`) | **Final** |

**Correções de calibração implementadas antes da competição:**

1. **Contagens por volta:** de 48 (versão 2b, que contava só as bordas do fio A) para **219**, medidas com quadratura completa. O documento de estado alertava que um `main.cpp` em circulação ainda tinha 96; a comparação com a flash confirmou que o binário instalado usa 219.
2. **Limites dos servos:** 0–90° (pá inferior) e 0–45° (pá superior), posição inicial 0°/0°.
3. **Sentido do giro:** **não** corrigido no firmware. A ground station inverte as setas ←/→ (botões e teclado). Na versão de 09/12, o modo autônomo do Pi não tinha essa compensação e girava ao contrário; há indícios de que isso foi corrigido no agente no dia da prova, mas o código não pôde ser conferido ([12.6](12-navegacao-autonoma.md#126-o-que-falta-para-uma-autonomia-confiável)).

**Gravação da variante final.** A variante final foi compilada em 10/12/2026 às 19:39. Não há log de upload nem leitura posterior da flash no material disponível. Os limites de 0–90° e 0–45° foram informados pelos integrantes como os da calibração final. Para comprovar que essa variante está no ESP32, use um dos procedimentos de [PENDENCIAS_ENTREGA.md](PENDENCIAS_ENTREGA.md) (teste de saturação com `q1 180` ou `esptool verify-flash`).

## 7.11 Compilação e gravação

```bash
cd firmware/rover03_v3
pio run                                   # compila (ambiente esp32dev)
pio run -t upload --upload-port /dev/cu.usbserial-0001   # macOS; Linux: /dev/ttyUSB0; Windows: COMx
pio device monitor -b 115200              # telemetria (envia nada; o watchdog mantém os motores parados)
```

- Compilação conferida em 12/12/2026, sem gravação: sem erros (só avisos de funções obsoletas da ArduinoJson), RAM 7,1%, flash 23,8%, com plataforma 55.3.312, ArduinoJson 7.4.3 e ESP32Servo 3.2.1.
- O `platformio.ini` da variante final não fixa a versão da plataforma; o binário pode mudar conforme a instalação. Para reprodutibilidade, use o ambiente fixado em [`historico/platformio_v3_correcao_lados.ini`](../firmware/rover03_v3/historico/platformio_v3_correcao_lados.ini) (Arduino-ESP32 3.3.12, ArduinoJson 7.4.3, ESP32Servo 3.2.1, `-O0`, `upload_speed = 115200`).
- Se travar em `Connecting...`, segure **BOOT**.
- A placa do robô tem cristal medido em 41,01 MHz; a 460800 baud o esptool corrompeu leituras. Use 115200.
- Pare o serviço do Pi antes de gravar com o ESP32 ligado nele: `sudo systemctl stop rover-agente`.
- Backup e restauração integral da flash: `Backup_ESP32_Rover03/LEIA-ME_RESTAURACAO.md` (fora do repositório; ver pendências).

## 7.12 Ferramentas de bancada

| Ferramenta | Uso | Move o robô? |
|---|---|---|
| [`ferramentas/monitor_passivo.py`](../firmware/rover03_v3/ferramentas/monitor_passivo.py) `[porta] [segundos]` | Lê a telemetria sem enviar comandos e mostra a variação dos encoders | Não |
| [`ferramentas/testador.py`](../firmware/rover03_v3/ferramentas/testador.py) | Substitui o Pi: envia `v`, `q1`, `q2` a 20 Hz; comandos `0.2`, `0`, `q1 90`, `q2 45`, `parar`. **Inicia com q1 = q2 = 90** | Sim |
| [`ferramentas/teste_giro.py`](../firmware/rover03_v3/ferramentas/teste_giro.py) `--rodas-no-ar --w 1.0 --s 2` | Envia `v = 0`, `w = W` por S segundos e depois zeros | Sim (rodas no ar) |

## 7.13 Limitações conhecidas do firmware

- `L_RODAS` estimada; afeta `w_med` e a divisão `ω·L/2`.
- Ganhos PI não calibrados no peso final; sem rampa de aceleração.
- O buffer serial (`String`) cresce até receber `\n`, sem limite de tamanho.
- A saída nFAULT da DRV8833 não é lida.
- A telemetria de bateria é ruído (sem divisor).
- Os ângulos `q1`/`q2` reportados são comandos, não medições.
