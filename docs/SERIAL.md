# Protocolo Pi–ESP32 v1

Serial de oito bits, sem paridade, um stop bit. O baud rate precisa coincidir em ambos os perfis. A compilação desabilitada de referência usa 115200 apenas para diagnóstico.

```text
1|sessao|id|TIPO|campo1|campo2|CRC16\n
1|sessao|id|ACK|campo1|CRC16\n
1|sessao|id|ERR|INVALID|CRC16\n
```

CRC-16/CCITT-FALSE sobre os bytes ASCII anteriores ao último separador, com polinômio `0x1021`, início `0xFFFF`, sem reflexão e sem XOR final. O CRC são quatro dígitos hexadecimais em caixa alta. O limite é 256 bytes com LF. Cada campo tem até 32 caracteres ASCII em `[A-Za-z0-9_.-]`. Sessão e ID são decimais, com IDs de 1 a 2³¹−1. Zero identifica operações sem sessão de atuação. Mensagens com CRC incorreto ou enquadramento inválido são descartadas. A resposta a uma mensagem enquadrada, mas recusada, usa `ERR`.

| Operação | Sessão e campos |
|---|---|
| `GET_STATUS` | Sessão zero. Resposta `perfil, pronto, armado, desafio` com flags 0 ou 1 |
| `GET_TELEMETRY` | Sessão zero. Resposta `V, %, A, distância_m, captura, armado, ticks...`. Captura é 0, 1 ou `NA`. Distância pode ser `NA`. Ticks são contagens assinadas por canal |
| `ARM` | Nova sessão não nula, com o desafio atual obtido de `GET_STATUS`. Exige perfil configurado, intertravamento liberado, faixa de alimentação válida e placa desarmada. O desafio muda após uso |
| `HEARTBEAT` | Sessão ativa sem campos. Renova apenas o prazo do enlace |
| `SET_VELOCITY` | Sessão ativa, linear e angular normalizadas. Rampas, PID e desvio de encoder tratados no firmware |
| `SET_MOTOR_SPEED` | Sessão ativa, um duty cycle normalizado e assinado para cada canal e duração opcional entre 1 e 180 ms. O agente reduz a duração na teleoperação para respeitar o prazo do último comando válido |
| `SET_SERVO_ANGLE` | Sessão ativa, canal inteiro de 0 a 2 e ângulo físico em graus |
| `SET_COLLECTOR_POSITION` | Sessão ativa e três ângulos físicos em ordem de canal. Os limites são validados em conjunto antes de aplicar |
| `STOP`, `EMERGENCY_STOP` | Sessão zero, sem campos. Zera PWM, desabilita atuação e encerra sessão |

Comandos de atuação precisam de IDs estritamente crescentes na sessão. Não são repetidos depois de timeout. O Pi fecha a porta após erro de transporte, verifica o estado periodicamente e exige rearme explícito. Leituras de status ou telemetria não renovam o watchdog. Comandos de movimento renovam o acionamento por até 180 ms. Quando estacionário, o agente mantém a sessão com `HEARTBEAT`, sem estender o acionamento. Se o enlace perder comandos válidos por 200 ms, o ESP32 encerra a sessão. O loop Arduino tem ainda o watchdog de tarefa e a linha elétrica de habilitação deve iniciar inativa.

A confirmação serial comprova que o comando foi aceito pelo firmware. A confirmação de posição mecânica da pá e a medição do tempo de parada da roda são ensaios físicos.
