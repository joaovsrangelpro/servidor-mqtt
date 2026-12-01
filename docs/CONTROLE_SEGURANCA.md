# Controle, calibração e segurança

## Prioridade e paradas

A ordem de decisão é intertravamento físico e watchdog, parada MQTT e falhas do agente, modo efetivamente ativo e comando do controlador daquele modo. O ESP32 inicia com a linha de habilitação inativa. Antes de armar, Raspberry Pi e ESP32 precisam declarar o mesmo perfil, o broker deve estar conectado e a percepção física precisa estar atualizada. O ESP32 verifica alimentação, corrente e intertravamento.

| Evento | Ação |
|---|---|
| Botão elétrico, limite de alimentação ou erro nas saídas | ESP32 desabilita acionamento e invalida sessão |
| Ausência de `cmd/vel` durante movimento manual | Agente pede parada a partir de 400 ms desde a recepção do último comando válido. Ao renovar o PWM, também limita a validade no ESP32 pelo tempo restante |
| MQTT desconectado ou nova geração do cliente | Agente desarma, volta a MANUAL e descarta movimento pendente |
| Canal serial indisponível ou ausência de comandos válidos | ESP32 zera saída de tração após 180 ms sem comandos de movimento e encerra sessão após 200 ms sem comandos válidos |
| `cmd/stop` | Pi processa antes de outros comandos, zera e desarma |
| Salto de encoder, roda sem feedback, coleta bloqueada, percepção vencida em autonomia ou fase de missão expirada | Agente desarma, mantém a pose estimada e aguarda rearme |

A parada interrompe a atuação. Instale o intertravamento normalmente fechado e o estado elétrico padrão do gate conforme os drivers reais. Verifique que abrir o circuito ou reiniciar o microcontrolador desenergiza a tração. Proteja mecanicamente a pá e a vassoura contra queda quando a energia de servo for interrompida. Toda retomada exige liberação física, verificação do robô e comando local explícito de rearme. A sessão volta a MANUAL e exige comandos novos.

## Locomoção

Cada canal pertence ao lado esquerdo ou direito. A configuração aceita dois canais agrupados ou quatro individuais. A velocidade de cada roda usa raio efetivo, distância entre lados, relação de transmissão e CPR de quadratura. A saturação preserva a razão esquerda/direita. O controlador aplica rampas, feedforward e PID com saturação e contenção da integral. Comandos de parada zeram a saída sem esperar a rampa. O driver ESP32 aplica o limite de PWM e usa polaridade de motor e encoder por canal.

### Calibração de bancada

Comece com as rodas suspensas, o estágio de potência isolado e o operador junto ao botão elétrico. Confira alimentação, continuidade, polaridade e os sinais de encoder. Feche a potência somente após verificar que o firmware desabilitado e o intertravamento mantêm as saídas inativas.

Pare o agente antes de usar a ferramenta de pulso. Com os perfis calibráveis habilitados e a bancada pronta, faça um pulso em apenas um canal. Escolha o menor duty que permita observar o sentido. O utilitário limita a magnitude a 0,15, aceita 50–250 ms, reaplica o watchdog e envia parada ao sair.

```bash
.venv/bin/python -m rover.calibration pulse --channel 0 --duty 0.10 --seconds 0.15 --confirm rodas-suspensas
```

Compare o sentido real e a contagem com os nomes do canal, ajuste a inversão no firmware e repita para cada lado. Para resolução, gire um número conhecido de voltas ou meça o deslocamento, contabilizando a redução e bordas de quadratura. Para velocidade por PWM e alinhamento, registre a velocidade estável e os deslocamentos de cada lado em vários duty cycles. Use um CSV com `channel,pwm,seconds,ticks,travel_m,left_m,right_m`. Os dois últimos campos são opcionais.

```bash
.venv/bin/python -m rover.calibration analyze medicao.local.csv
.venv/bin/python -m rover.calibration pid degrau.local.csv --target-seconds 0.5
```

O ajuste de PI usa um degrau de PWM partindo do repouso e um CSV com `time_s,pwm,speed_mps`. O resultado estima ganho, constante de tempo e ganhos iniciais. Ajuste o PID em baixa velocidade, reavalie o limite de corrente e confira a resposta em vários pisos e cargas. Nenhum ganho estimado é gravado automaticamente.

## Mecanismo

As três juntas usam ângulos lógicos, limites e conversão por inversão. Os presets e os passos de varredura são configuráveis. O planejador rejeita segmentos que cruzam regiões proibidas em `forbidden_joint_regions` e limita a velocidade de percurso. No firmware, os limites físicos, a velocidade de cada servo e a faixa de pulsos também são configurados.

Configure o ângulo seguro de cada junta. Se a geometria permitir, use os mesmos ângulos no preset `HOME` para recolher o mecanismo fisicamente sob comando manual. A parada de emergência desenergiza a atuação. Ao rearmar, verifique a posição real das juntas antes de prosseguir. Sistemas sem retorno de posição usam uma estimativa por comandos enviados, cuja validade depende de montagem inicial, alimentação e ausência de obstrução.

### Ensaio do homem-morto e do watchdog

Meça no ESP32 com um analisador lógico ou osciloscópio. Observe simultaneamente o último comando válido no enlace, o PWM e a linha de habilitação. Em MANUAL, envie velocidade contínua, interrompa o fluxo sem pressionar STOP e cronometre o intervalo até o PWM ser desativado. Repita com tráfego MQTT inválido, UI travada e CPU do Pi sob carga. O critério informado é até 500 ms. Use também uma câmera ou encoder independente para registrar a inércia até a imobilização.

Com carga controlada, teste separadamente perda de MQTT, perda de serial, desligamento do Pi, botão local e recuperação da rede. Verifique que retomar conectividade nunca religa tração sem rearme. Registre versão do firmware, configurações, instrumentos e o pior tempo observado.
