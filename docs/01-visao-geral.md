# 1. Visão geral do projeto

[Índice](../README.md#documentação-detalhada) · Próximo: [2. Arquitetura do sistema](02-arquitetura-do-sistema.md)

## 1.1 Contexto

O rover03 é o robô do grupo na disciplina **ENG4061 – Projeto de Robótica** (PUC-Rio, 2026.2). O projeto da turma, chamado "Rover Perseverance", simula uma missão de exploração planetária. Numa arena com artefatos impressos em 3D e AprilTags, cada equipe opera um rover que precisa:

1. localizar os artefatos (as AprilTags só orientam o robô e não valem pontos);
2. identificá-los com visão computacional (YOLO) e publicar a detecção;
3. coletá-los com uma ferramenta própria;
4. levá-los até a área de descarga.

A interface entre a equipe e a organização é fixada pelo [contrato oficial](../contrato_competicao.md): telemetria e comandos por MQTT, vídeo H.264 retransmitido por WebRTC/WHIP e um painel oficial acompanhado pelos juízes. A aproximação do artefato e a navegação até a descarga devem ser autônomas; pilotar manualmente nessas fases gera penalidade de tempo. A coleta e a descarga podem ser manuais.

A competição foi realizada em **11/12/2026**.

## 1.2 Objetivos

| Objetivo | Situação final |
|---|---|
| Construir um rover diferencial com mecanismo de coleta | Atingido: dois motores LEGO NXT com encoders e mecanismo de duas pás articuladas com servos MG996R |
| Controle de velocidade das rodas em malha fechada | Implementado no ESP32 (PI por roda com encoders). Ganhos não calibrados com o robô no peso final |
| Integração MQTT conforme o contrato oficial | Atingido: estados e artefatos registrados no sistema oficial durante a prova |
| Teleoperação pela ground station | Atingido: modo usado na prova depois do primeiro alvo |
| Vídeo do robô no painel oficial (WHIP) | **Não atingido** na prova (o POV funcionou apenas na ground station local) |
| Câmera da arena na ground station | **Não atingido** na prova |
| Detecção de artefatos com YOLO | Desenvolvido e testado offline e na bancada; **não usado** na prova |
| Aproximação autônoma por AprilTag | Parcialmente atingido: levou o robô ao primeiro alvo da prova, segundo os integrantes. Sem vídeo ou log dessa fase |

## 1.3 O robô em uma página

![rover03 na configuração final](assets/photos/rover03-vista-geral.jpg)

*Fotografia de 11/12/2026, após a prova. Mais imagens na [galeria](19-galeria.md).*

- **Locomoção:** acionamento diferencial com dois motores LEGO NXT (com encoder óptico embutido), driver de motores DRV8833 (placa HW-627) e rodas de 56,16 mm de diâmetro medido.
- **Mecanismo de coleta:** duas pás articuladas com rotação independente (2 graus de liberdade atuados), cada uma movida por um servo MG996R por meio de uma biela. Limites lógicos finais: pá inferior 0–90°, pá superior 0–45°.
- **Controle de baixo nível:** ESP32 DevKit com o firmware V3 (PI de velocidade por roda, servos, watchdog de 200 ms).
- **Energia:** bateria LiPo 3S de 11,1 V e 4500 mAh, com quatro conversores LM2596.
- **Computação embarcada:** Raspberry Pi 3 Model B com câmera USB a 640×480, rodando o agente `robo_agente.py` como serviço systemd.
- **Ground station:** aplicação Python deste repositório (`python -m rover station`) com painel web, MediaMTX para o vídeo e, opcionalmente, o `yolo_gs.py` para detecção.

## 1.4 O que é deste repositório e o que não é

O repositório nasceu como um software de referência completo (agente, firmware, simulação e ground station), escrito em novembro de 2026, antes do contrato oficial e para um hardware genérico. Durante a integração, o grupo manteve somente parte dele:

| Componente | Usado no rover03? | Onde está |
|---|---|---|
| Ground station (`rover/station.py`, `rover/ui/`, `rover/video.py`, `rover/contract.py`, `rover/mqtt.py`) | **Sim** | Este repositório |
| `yolo_gs.py` (YOLO na ground station) | Testado; não usado na prova | Este repositório |
| Firmware V3 do ESP32 | **Sim** | [`firmware/rover03_v3/`](../firmware/rover03_v3/) (importado nesta revisão) |
| Agente do Raspberry Pi `robo_agente.py` | **Sim** | Somente no Raspberry Pi (`~/rover/`). **Indisponível**: o grupo não tem mais acesso ao robô (ver [PENDENCIAS_ENTREGA.md](PENDENCIAS_ENTREGA.md)) |
| Agente de referência (`rover/agent.py`, `navigation.py`, `drive.py`, `collector.py`, `perception.py`, `wire.py`, `sim.py`) | Não | Este repositório (simulação e testes) |
| Firmware de referência (`firmware/esp32/`) | Não | Este repositório |

Essa distinção é seguida em toda a documentação: o que é descrito como **as-built** refere-se ao firmware V3, ao `robo_agente.py` e à ground station.

## 1.5 Projeto original × implementação final

| Aspecto | Projeto original (pré-projeto e software de referência) | Implementação final (as-built) |
|---|---|---|
| Mecanismo de coleta | Pá e vassoura com 3 graus de liberdade (`pa`, `avanco`, `elevacao`) | Duas pás articuladas, 2 graus de liberdade (pá inferior Q1, pá superior Q2) |
| Driver de motores | Ponte genérica DIR/PWM (inicialmente identificada como L298N) | DRV8833 (HW-627), entradas em pares IN1/IN2 sem pino de enable |
| Protocolo Pi–ESP32 | Quadros com sessão e CRC-16 | Uma linha JSON por mensagem, 115200 baud |
| Sensores adicionais | Sensor frontal de distância, sensor de captura, intertravamento | Não instalados |
| Medição de bateria | ADC com divisor resistivo | Pino ADC previsto (GPIO 34), **divisor não instalado** |
| YOLO | No Raspberry Pi | Na ground station (`yolo_gs.py`), não usado na prova |
| Operação na prova | Autonomia na aproximação e na navegação | Autonomia até o primeiro alvo; depois, operação **manual** pela ground station |

## 1.6 Resultado na competição (resumo)

O rover participou da prova em 11/12/2026 e **coletou uma peça da categoria `exotico`**. Segundo os integrantes, ele chegou ao primeiro alvo em modo autônomo e passou automaticamente para o modo manual; dali em diante, foi operado manualmente pela ground station. Os vídeos mostram o robô transportando a peça presa entre as pás e soltando-a na área de descarga, marcada com fita vermelha. A comunicação MQTT com o broker oficial funcionou: o rover atualizou seus estados e foi possível registrar artefatos coletados no sistema da competição. A câmera embarcada apareceu na ground station local, mas não no painel oficial; a câmera da arena não apareceu na ground station. O YOLO não foi usado na prova. Detalhes e análise em [16. Resultados da competição](16-resultados-da-competicao.md).
