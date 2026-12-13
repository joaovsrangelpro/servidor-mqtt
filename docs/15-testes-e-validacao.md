# 15. Testes e validação

Anterior: [14. Manual de operação](14-manual-de-operacao.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [16. Resultados da competição](16-resultados-da-competicao.md)

## 15.1 Como ler esta página

| Classificação | Significado |
|---|---|
| **Validado** | Funcionou no robô final ou na competição, na condição em que foi usado |
| **Parcialmente validado** | Funcionou em bancada, simulação ou condição incompleta |
| **Implementado, mas não validado** | Existe no código, sem teste que comprove o funcionamento no robô |
| **Não concluído** | Não foi feito, ou falhou quando necessário |

| Código da evidência | Origem |
|---|---|
| `AUD` | Teste executado **nesta revisão**, em 12/12/2026 |
| `DOC` | Resultado registrado pelo grupo no documento de estado (09/12) ou nos relatórios do YOLO |
| `VID` | Vídeos e fotografias de 10 e 11/12/2026 |
| `PROVA` | Relato dos integrantes ou vídeo da competição |

Um teste em bancada de um subsistema **não valida** o robô completo.

## 15.2 Testes executados nesta revisão

| Teste | Comando | Resultado |
|---|---|---|
| Suíte padrão | `ROVER_PYTHON=.venv-vision/bin/python ./scripts/test.sh` | 75 testes: 69 aprovados, 6 pulados |
| Integração local: MQTT TCP e WebSocket, autenticação, Last Will, reconexão, painel HTTP, WHIP | `ROVER_INTEGRATION=1 … ./scripts/test.sh -k Loopback` | 5 aprovados (43 s) |
| Modelo YOLO carregado com dados reais | `./scripts/test.sh -k PhysicalVision`, com `ROVER_MODEL` e `ROVER_DATASET` | 1 aprovado |
| Sintaxe do painel | `node --check rover/ui/app.js` | Sem erros |
| Compilação do firmware final | `pio run`, em cópia temporária de `firmware/rover03_v3` | Sem erros; RAM 7,1%, flash 23,8% |

Esses testes cobrem a ground station, o `yolo_gs.py` e o software de referência. **Não cobrem** o `robo_agente.py` nem o robô físico, que não estavam disponíveis. A compilação mostra que o código é válido, não qual versão está gravada no ESP32.

## 15.3 Matriz de validação

### Locomoção e baixo nível

| Requisito | Procedimento de teste | Evidência | Resultado | Limitação |
|---|---|---|---|---|
| Motores giram nos dois sentidos | Robô suspenso, comandos para frente, trás e giro | `VID` Teste de Movimento 1 | **Validado** | Giro invertido no firmware, compensado no painel |
| Encoders contam corretamente | 5 voltas manuais em cada roda | `DOC`: 218,2 e 219,4 contagens por volta | **Validado** | Houve mau contato na protoboard |
| Controle de velocidade em malha fechada | Degrau de velocidade com as rodas no ar | `DOC` | **Parcialmente validado** | Sem ajuste no chão com o peso final |
| Deslocamento no chão com bateria | Condução pela ground station | `VID` Teste no Chão 1 a 3; `PROVA` | **Validado** | Velocidade e trajetória não medidas |
| Watchdog de 200 ms | Interromper o envio de comandos | `DOC` | **Parcialmente validado** | Não repetido na configuração final |
| Homem-morto de 0,4 s | Parar o `cmd/vel` | `DOC`, com ESP32 simulado | **Parcialmente validado** | Tempo real não medido no robô |
| Comunicação serial Pi–ESP32 | Operação contínua | `DOC`; `PROVA` | **Validado** | Houve resets do hub USB |

### Mecanismo de coleta

| Requisito | Procedimento de teste | Evidência | Resultado | Limitação |
|---|---|---|---|---|
| Servos respeitam os comandos | 0, 30 e máximo (Q1); 0, 25 e máximo (Q2) | `VID` Teste de Movimento 2 e Pós-Montagem | **Validado** | Ângulos físicos só estimados por imagem |
| Limites de 90° e 45° | Comandar acima do limite | Código do firmware | **Implementado, mas não validado** | Sem registro de teste de saturação |
| Capturar uma peça | Peça azul no carpete | `VID` Captura 1 | **Validado** | Uma tentativa registrada com sucesso |
| Capturar outra forma | Ampulheta azul no carpete | `VID` Captura 2 | **Não concluído** | O vídeo não mostra captura bem-sucedida |
| Transportar e soltar uma peça | Condução manual na arena | `VID` e `PROVA` | **Validado** | Uma peça, com operação manual |
| Presets das pás | Botões do painel | — | **Implementado, mas não validado** | Sem calibração em 09/12 |

### Comunicação e ground station

| Requisito | Procedimento de teste | Evidência | Resultado | Limitação |
|---|---|---|---|---|
| Formatos, QoS e retenção do contrato | Testes automatizados | `AUD` | **Validado** para a station | Não verifica o agente do Pi |
| Autenticação, Last Will e reconexão | Broker local | `AUD` | **Parcialmente validado** | Broker local, não o oficial |
| Comunicação com o broker oficial | Operação na prova | `PROVA` | **Validado** | Sem logs salvos |
| Registro de estados e artefatos | Operação na prova | `PROVA` | **Validado** | Procedimento de registro não documentado |
| Teleoperação pelo painel | Testes no chão e prova | `VID`; `PROVA` | **Validado** | Só teclado e botões; gamepad não testado |
| Tensão da bateria | Leitura no painel | `VID`: 0,00 V e cerca de 3,4 V | **Não concluído** | Divisor resistivo não instalado |

### Vídeo

| Requisito | Procedimento de teste | Evidência | Resultado | Limitação |
|---|---|---|---|---|
| H.264 no formato do contrato | `ffprobe` | `DOC` | **Validado** | Medido antes da prova |
| Câmera do robô no painel local | Abrir o POV | `VID` 11/12, 11:48; `PROVA` | **Validado** | Latência não medida |
| Retransmissão WHIP com servidor local | Teste automatizado com autenticação | `AUD` | **Parcialmente validado** | Servidor de teste, na mesma máquina |
| Câmera do robô no painel oficial | Uso na prova | `PROVA` | **Não concluído** | Falhou; causa não comprovada |
| Câmera da arena na station | Uso na prova | `PROVA` | **Não concluído** | Falhou; provável configuração ausente |

### Visão e autonomia (experimentais)

| Requisito | Procedimento de teste | Evidência | Resultado | Limitação |
|---|---|---|---|---|
| Calibração da câmera | Tabuleiro, 640×480 | `DOC`: erro de 0,363 px | **Validado** | Vale só para essa câmera e resolução |
| Detecção e distância da AprilTag | Distância conferida com trena | `DOC`; `VID` 10/12 | **Validado** em bancada | Não testado com o robô em movimento |
| Desempenho do YOLO no dataset | Conjunto de teste de 56 imagens | `DOC` ([11.5](11-visao-computacional.md#115-métricas-disponíveis)) | **Parcialmente validado** | Imagens parecidas entre treino e teste |
| YOLO com a câmera real | Peças sobre a mesa | `DOC`; `VID` 10/12 | **Parcialmente validado** | Uma cena, confiança instável |
| Publicação automática de `detection` | Lógica com dados simulados | `AUD` | **Implementado, mas não validado** | Nunca publicou no broker oficial |
| Modo autônomo com o robô suspenso | Tag na mesa, câmera na mão | `VID` 11/12, 10:30 | **Parcialmente validado** | Não é uma aproximação real |
| Aproximação autônoma no chão | Uso na prova, até o primeiro alvo | `PROVA` (relato) | **Parcialmente validado** | Uma ocorrência, sem vídeo, log ou medida. Compensação do giro não conferida |
| Passagem automática para `MANUAL` no alvo | Uso na prova | `PROVA` (relato) | **Parcialmente validado** | Uma ocorrência. Não consta da versão do agente de 09/12 |
| Missão autônoma completa | — | Nenhuma | **Não concluído** | Depois do primeiro alvo, a prova foi manual |

### Alimentação

| Requisito | Procedimento de teste | Evidência | Resultado | Limitação |
|---|---|---|---|---|
| Robô funciona com bateria | Testes no chão e prova | `VID`; `PROVA` | **Validado** | Autonomia não medida |
| Consumo | Visor da fonte de 12 V | `VID`: cerca de 0,37 a 0,44 A | **Parcialmente validado** | Leitura pontual; sem picos |
| Estabilidade do USB e do Wi-Fi | Uso integrado | Relato de resets e quedas | **Não concluído** | Causa não identificada |

## 15.4 Testes dos dias 10 e 11/12/2026

| Horário | Teste | Observação |
|---|---|---|
| 10/12, 16:45 | AprilTag na página do `yolo_gs.py` | Tag 1 reconhecida, 10 a 11 fps |
| 10/12, 19:18 | YOLO com peças físicas | 15 fps, 33 a 36 ms |
| 11/12, 10:00 | Movimento 1 | Rodas suspensas |
| 11/12, 10:19 | Movimento 2 | Pás, com fonte de bancada |
| 11/12, 10:22 | Modo autônomo | Não seguia a tag. Corrigido depois, no Pi, sem registro da mudança |
| 11/12, 10:30 | Modo autônomo 1 | Robô suspenso |
| 11/12, 11:07 e 11:08 | Movimento e pás após a montagem | Sobre a bancada, com fonte |
| 11/12, 11:48 | Robô no chão, com bateria | Controlado pela ground station |
| 11/12, 13:30 a 13:35 | Captura e transporte no carpete | Uma captura bem-sucedida |
| 11/12, 14:53 e 14:54 | **Competição** | Transporte e soltura da peça exótica. A fase autônoma inicial não foi filmada |

| Rodas suspensas | No chão, com bateria | Captura no carpete |
|---|---|---|
| ![Teste com rodas suspensas](assets/photos/teste-rodas-suspensas.jpg) | ![Teste no chão](assets/photos/teste-chao-bateria.jpg) | ![Captura de peça azul](assets/photos/teste-captura-carpete.jpg) |

## 15.5 Principais lacunas

1. O `robo_agente.py` não tem testes automatizados neste repositório, e seu código não pôde ser revisado: o grupo não tem mais acesso ao robô.
2. Nenhum teste mediu tempo de parada, latência do vídeo ou precisão de trajetória no robô final.
3. A cadeia completa (robô, rede, servidor oficial e painel) só foi exercitada na prova.
4. A aproximação autônoma no chão tem um único caso relatado, sem registro. O modo autônomo e o YOLO nunca operaram juntos no chão.
5. As tensões dos reguladores não foram medidas.
