# Relatório de implementação ENG4061

**Validação local em 23 de novembro de 2026**

A pasta `Servidor MQTT` estava vazia e sem metadados Git no início. O contrato `docs/contrato_competicao.md` e os componentes de referência não foram localizados nos materiais consultados. A implementação segue o briefing recebido. O formato exato dos comandos, manifesto, relógio de arena, missão e autenticação WHIP precisa ser conferido no contrato. Os requisitos de interface estão concentrados em [MQTT](MQTT.md) e `rover/contract.py`.

## Arquitetura e arquivos principais

| Camada | Implementação |
|---|---|
| Integração | `rover/agent.py` combina controle, percepção, serial, estado da arena e segurança |
| MQTT e arena | `rover/mqtt.py` usa Paho no enlace real e broker em memória em simulação. `rover/contract.py` valida tópicos, payloads, relógio e manifesto |
| Controle físico | `rover/drive.py` contém cinemática, odometria, PID e adaptadores. `rover/collector.py` controla as três juntas, presets e trajetórias |
| Firmware | `rover/wire.py` e `firmware/esp32/protocol.cpp` implementam os dois lados do protocolo. `firmware/esp32/esp32.ino` fornece GPIO, PWM, quadratura, ADC, intertravamento e watchdog |
| Visão e navegação | `rover/perception.py` processa câmera, YOLO, caixas rastreadas e AprilTags. `rover/navigation.py` executa busca, aproximação, captura, retorno e descarga |
| Operação e vídeo | `rover/station.py` e `rover/ui/` servem painel local com comandos e câmeras. `rover/video.py` gera H.264 no Pi, separa a visualização da retransmissão e protege as credenciais da sinalização |
| Simulação | `rover/sim.py` fornece a planta e o enlace simulado. `rover/scenarios.py` executa o mesmo agente com tempo controlado e falhas injetadas |
| Configuração e ensaios | `config/`, `.env.example`, `platformio.ini`, `scripts/`, `tests/` e `rover/calibration.py` |

## Resultados executados

- **42 testes automatizados passaram em 43,9 s.** Incluem testes unitários, firmware nativo com quadros gerados em Python, serial por pseudo-terminal, autenticação TCP e WebSocket, Last Will, reconexão, ground station HTTP, vídeo local, WHIP autenticado e percepção.
- **Firmware ESP32 de referência compilado.** Arduino-ESP32 3.3.0, ambiente `compile-reference`. O firmware gerado usa 22.072 bytes de RAM e 327.699 bytes de flash. O utilitário opcional de detalhamento de tamanho retornou um erro de opção da ferramenta, e o PlatformIO concluiu a compilação e produziu `firmware.bin`.
- **Visão testada com arquivos reais da disciplina.** O modelo executou inferência em uma imagem do dataset e mapeou um cilindro. Uma AprilTag sintética verificou direção, distância e reprojeção com intrínsecos conhecidos. O dataset lista 32 rótulos e o checkpoint expõe 30. O mapeamento físico dos outros quatro tipos externos está pendente de confirmação.
- **Vídeo inspecionado no bitstream real.** FFmpeg e `trace_headers` verificaram Constrained Baseline 640×480, 24 e 30 FPS, uma fatia por quadro, zero B-frames, GOP de um segundo e SPS/PPS em cada IDR. Os fluxos sintéticos de 24 e 30 FPS mediram 1.094 e 1.315 kbps. O MediaMTX 1.21.4 recebeu H.264 por WHIP Basic no servidor de teste. A retransmissão voltou após reiniciar o servidor, e a visualização local continuou disponível.
- **Missão simulada concluída em 18,45 s de tempo simulado.** Passou por inicialização, conexão MQTT, teleoperação, autonomia, detecção, aproximação, confirmação de captura, transporte, descarga e nova busca. O homem-morto cortou o PWM em **400 ms** na simulação. Também foram reproduzidos perda de MQTT, perda serial, pausa da arena, obstrução de encoder, perda de alvo e parada de emergência.
- **Painel conferido no Chrome.** Um ensaio em navegador headless exibiu as duas câmeras simuladas, rearmou o rover, confirmou teleoperação por teclado e troca para AUTONOMO e disparou a parada de emergência.

### Comandos executados

```bash
.venv/bin/python -m rover scenarios
PLATFORMIO_CORE_DIR="$PWD/.build/pio-core" .venv/bin/pio run -e compile-reference
ROVER_INTEGRATION=1 MEDIAMTX_BIN="$PWD/.build/mediamtx/mediamtx" \
ROVER_MODEL="../Deveres de casa/ENG4061_modelo_best.pt" \
ROVER_DATASET="../Deveres de casa/ENG4061 - Object Detection.v1i.yolov11.zip" \
ROVER_PYTHON=.venv/bin/python ./scripts/test.sh
node --check rover/ui/app.js
python3 -m compileall -q rover tests
```

O caminho local de MediaMTX e o diretório de cache do PlatformIO descrevem o ambiente de teste. Em outra instalação, use os binários no PATH ou ajuste os caminhos. A suíte padrão pula integrações opcionais quando suas dependências ou arquivos estiverem ausentes.

## Matriz de homologação

| Item informado da seção 6 | Evidência local | Hardware | Servidor oficial |
|---|---|---|---|
| 1. Conexão MQTT e Last Will | Teste automatizado com broker local autenticado, TCP/WebSocket, Last Will QoS 1 e retain verificado em simulação | Pendente | Pendente |
| 2. Estado, modo e bateria | Testes automatizados de tópicos, tipos, QoS, retain e mudanças durante missão simulada | Pendente. Validar medidores e amostras | Pendente |
| 3. Vídeo no painel | Teste automatizado de H.264, recepção WHIP e reconexão após reiniciar o servidor local | Pendente. Validar câmera e Pi | Pendente. Testar no painel dos juízes |
| 4. POV local e câmera da arena | Teste HTTP e duas câmeras simuladas verificadas no Chrome. POV H.264 recebido localmente | Pendente. Configurar câmera da arena | Pendente |
| 5. Detecções e estados | Inferência com o modelo real, tag sintética e telemetria em simulação | Pendente. Confirmar classes e calibração | Pendente |
| 6. Alerta de autonomia | Simulação da exigência e teste que rejeita modo e movimento manuais durante navegação protegida | Pendente na arena | Pendente |
| 7. Recebimento e confirmação de comandos | Testes de parser, ACK serial, modo confirmado e efeitos de comandos em simulação | Pendente | Pendente. Conferir payloads oficiais |
| 8. Homem-morto até 500 ms | **400 ms** no teste determinístico até PWM zero. Watchdog também testado no firmware nativo | Pendente. Medir PWM, gate e imobilização física | Pendente |

## Continuação

Execute a simulação com `./scripts/simulate.sh` e abra `http://127.0.0.1:8080`. Para a próxima integração, preencha os perfis do Pi e do ESP32 e confirme o destino e a taxonomia oficial. Calibre as juntas, rodas, corrente, alcance e câmera. Valide o intertravamento com a potência isolada, use rodas suspensas nos primeiros pulsos e homologue o tempo de corte e a operação na arena.

- [Instruções de execução](../../README.md)
- [Tabela de parâmetros e procedimento de bancada](HARDWARE_PENDENTE.md)
- [Medição de segurança e calibração](CONTROLE_SEGURANCA.md)
- [Referência de sinais e PWM do Arduino-ESP32](https://docs.espressif.com/projects/arduino-esp32/en/latest/api/ledc.html)
- [Publicação MPEG-TS](https://mediamtx.org/docs/publish/mpeg-ts) e [retransmissão WebRTC no MediaMTX](https://mediamtx.org/docs/forward/webrtc)
