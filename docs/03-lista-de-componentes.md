# 3. Lista de componentes (BOM)

Anterior: [2. Arquitetura](02-arquitetura-do-sistema.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [4. Projeto mecânico](04-projeto-mecanico.md)

## 3.1 Critérios desta lista

- Cada item indica a **fonte da informação**: `FW` (firmware V3), `EST` (documento de estado do projeto, 09/12/2026), `BKP` (leitura do ESP32 com esptool, 10/12/2026), `REL` (relato dos integrantes no enunciado desta revisão) `GS` (código da ground station) ou `FOTO` (fotografias e vídeos dos integrantes, 10 e 11/12/2026; ver [galeria](19-galeria.md)).
- **[A CONFIRMAR]** marca modelo, quantidade ou especificação sem evidência no material disponível. O grupo não tem mais acesso ao robô, então o que depende de inspeção ou medição **permanece sem confirmação**. A lista consolidada está em [PENDENCIAS_ENTREGA.md](PENDENCIAS_ENTREGA.md).
- Especificações de catálogo são **nominais** e estão identificadas como tal; não são medições do grupo.
- Itens identificados por `FOTO` foram reconhecidos por etiqueta, serigrafia ou forma. Onde a leitura é parcial, isso está escrito.
- **Não há seção de custos**: nenhum valor de compra verificável foi encontrado no material disponível.

## 3.2 Computação embarcada e eletrônica de controle

| Componente | Modelo | Qtd. | Especificação relevante | Função no projeto | Fonte |
|---|---|---|---|---|---|
| Computador embarcado | Raspberry Pi 3 Model B v1.2 | 1 | Wi-Fi somente 2,4 GHz; alimentação recomendada 5,1 V / 2,5 A (micro-USB) | Agente MQTT, máquina de estados, AprilTag, captura e codificação de vídeo | EST, FOTO |
| Caixa do Raspberry Pi | Caixa plástica branca, com portas USB e Ethernet acessíveis | 1 | — | Proteção mecânica da placa | FOTO |
| Cartão microSD | [A CONFIRMAR] | 1 | Raspberry Pi OS atual (substituiu o cartão do laboratório com Raspbian 8 Jessie) | Sistema operacional do Pi | EST |
| Microcontrolador | ESP32 DevKit (chip ESP32-D0WD rev. 1.0, dual core 240 MHz, flash 4 MB) | 1 | Ponte USB-serial CP2102; cristal medido em 41,01 MHz (nominal 40 MHz) | Controle dos motores, encoders, servos e watchdog | BKP, FW |
| Placa de expansão do ESP32 | Placa com bornes de parafuso verdes nos dois lados (3V3, EN, P34, P13, GND, 5V…). Modelo [A CONFIRMAR] | 1 | Topo do ESP32 isolado com fita amarela | Ligar os fios ao ESP32 sem solda | FOTO |
| Placa de bornes auxiliar | Vermelha, serigrafia "Screw Shield V2" | 1 | Uso exato [A CONFIRMAR] | Derivação de fios na região do driver | FOTO |
| Driver de motores | Placa HW-627 com CI DRV8833 | 1 | Nominal (datasheet DRV8833): VM 2,7–10,8 V; 1,5 A RMS por ponte; 2 A de pico; proteções internas de sobrecorrente, sobretemperatura e subtensão | Duas pontes H para os motores de tração | EST |

## 3.3 Sensores

| Componente | Modelo | Qtd. | Especificação relevante | Função no projeto | Fonte |
|---|---|---|---|---|---|
| Encoder de roda | Encoder óptico embutido no motor LEGO NXT | 2 | Saídas A/B em quadratura; alimentado em 3,3 V pelo ESP32; **219 contagens por volta da roda** em quadratura completa (medido: 218,2 e 219,4) | Velocidade de cada roda para o PI e odometria | EST, FW |
| Câmera | Webcam USB genérica com 6 LEDs brancos ao redor da lente. Inscrição na lente: "F=3.85mm", "Focus Range 30mm". Etiqueta do laboratório: "DEE – PUC Webcam 17" | 1 | Usada a 640×480; calibrada (fx = 820,09 px, fy = 824,42 px, erro de reprojeção 0,363 px) | POV do operador e detecção de AprilTags | EST, FOTO |
| Medição de bateria | Entrada ADC GPIO 34 | — | **Não instalada**: faltou o divisor resistivo; leitura atual é ruído | (prevista) telemetria `battery` | EST, FW |

## 3.4 Atuadores

| Componente | Modelo | Qtd. | Especificação relevante | Função no projeto | Fonte |
|---|---|---|---|---|---|
| Motor de tração | LEGO Mindstorms NXT (servomotor interativo, com redução interna e encoder) | 2 | Nominal 9 V. Corrente de rotor travado da ordem de 2 A (valor de referência registrado em EST; não medido pelo grupo) | Tração diferencial | EST |
| Servomotor | Tower Pro MG996R | 2 | Nominal de catálogo: 4,8–7,2 V; ~9,4 kgf·cm a 4,8 V e ~11 kgf·cm a 6 V; corrente de travamento da ordem de 2,5 A a 6 V. Comandado com pulsos de 500–2500 µs | Q1 = pá inferior (GPIO 18); Q2 = pá superior (GPIO 19) | FW, EST, FOTO |

## 3.5 Alimentação

| Componente | Modelo | Qtd. | Especificação relevante | Função no projeto | Fonte |
|---|---|---|---|---|---|
| Bateria do robô | LiPo FLOUREON 3S, 11,1 V, 4500 mAh | 1 | 3S: 11,1 V nominal, 12,6 V carregada. Taxa de descarga lida como 30C, com pouca nitidez. Cabo de balanceamento de 4 vias. **Excede os 10,8 V da DRV8833**, que precisa de regulador | Energia de todo o robô | FOTO |
| Conversor abaixador | Módulo LM2596 DC-DC com trimpot de ajuste (capacitores de 100 µF/50 V e 220 µF/35 V) | 4 | Nominal do CI LM2596: 3 A, entrada até 40 V. **Tensão ajustada e carga de cada módulo: não medidas nem registradas** (ver [5.7.2](05-projeto-eletrico.md#572-configuração-embarcada-usada-na-competição)) | Gerar as tensões dos ramos a partir da bateria | FOTO |
| Chave geral | Chave de alavanca, corpo laranja, inscrição "16A 250VAC" (leitura parcial) | 1 | Corrente nominal em CC não indicada | Liga e desliga a distribuição de energia | FOTO |
| Interruptor secundário | Interruptor de balancim redondo, verde, marcado I/O | 1 | Circuito comandado: [A CONFIRMAR] | [A CONFIRMAR] | FOTO |
| Distribuição de energia | Placa com conectores amarelos do tipo XT60 | 1 | Há um componente preto na placa que não foi identificado. **Não há evidência de fusível** | Derivar a bateria para os reguladores | FOTO |
| Conector da bateria | Tipo T (Deans) | 1 par | **Cores do chicote invertidas entre bateria e robô**: ver [5.7.3](05-projeto-eletrico.md#573-polaridade-do-conector-da-bateria) | Conexão da bateria | FOTO |
| Fontes de bancada | Fonte de 9 V (DRV8833) e fonte de 5–6 V (servos) | 2 | Usadas nos testes de bancada até 09/12. Em 11/12, o robô foi alimentado por um canal de 12,00 V | Ensaios | EST |
| Capacitor de desacoplamento dos servos | Eletrolítico ~1000 µF — **recomendado, instalação [A CONFIRMAR]** | — | Entre + e − da alimentação dos servos, próximo a eles | Evitar reinício do ESP32 em picos de corrente | EST |
| Módulo com botão | Módulo com botão preto ligado ao GPIO do Raspberry Pi | 1 | Visível na montagem de 10/12. Pino, função e software: [A CONFIRMAR] | Compatível com um botão de desligamento, **sem confirmação** | FOTO |

## 3.6 Estrutura mecânica e peças impressas

| Componente | Modelo / material | Qtd. | Especificação relevante | Função no projeto | Fonte |
|---|---|---|---|---|---|
| Chassi do rover | Peças impressas: Chassi central, duas laterais e 1º Andar ([`cad/`](../cad/README.md)). Material: [A CONFIRMAR] | 1 conjunto | Distância entre rodas usada no firmware: **0,12 m (estimada, não medida)** | Base estrutural | FW, FOTO |
| Rodas de tração | Rodas LEGO com pneu de borracha e cubo cinza | 2 | Diâmetro **56,16 mm medido** (raio 28,08 mm) | Tração dianteira | EST, FW, FOTO |
| Apoio traseiro | Rodízio esférico metálico | 1 | Modelo e diâmetro: [A CONFIRMAR] | Terceiro ponto de apoio | FOTO |
| Torre de eletrônica | Placas e colunas impressas em 3D, translúcidas. Material: [A CONFIRMAR] | 1 conjunto | Dois níveis acima do chassi, com extensão traseira para o ESP32 | Suporte do Raspberry Pi, ESP32, driver e chaves | FOTO |
| Painel dos reguladores | Placa branca vertical na lateral direita | 1 | Quatro LM2596 fixados com cola quente | Suporte dos conversores | FOTO |
| Mastro da câmera | Coluna impressa com disco no topo | 1 | Câmera presa com fita | Elevar a câmera | FOTO |
| Caixa da bateria | Caixa preta impressa, aberta em cima, sobre os motores | 1 | Os servos são fixados na face dianteira | Alojar a bateria e apoiar os servos | FOTO |
| Pá inferior | Bandeja impressa com abas laterais | 1 | Faixa lógica 0–90°. Encurtada com serra em 11/12 | Mecanismo de coleta (GDL 1) | FW, FOTO |
| Pá superior | Lâmina impressa, cortada e colada em segmentos para formar uma curva | 1 | Faixa lógica 0–45°. Borda com cola quente e faixa de fita amarela | Mecanismo de coleta (GDL 2) | FW, FOTO |
| Suportes verticais das pás | Duas colunas impressas com furo para eixo | 2 | — | Mancais da pá superior | FOTO |
| Eixo da pá superior | Haste cilíndrica de madeira | 1 | Diâmetro: [A CONFIRMAR] | Eixo de rotação | FOTO |
| Bielas | Braços pretos articulados com parafuso. A da pá inferior usa disco e braço perfurados de servo e cola quente | 2 conjuntos | Um por servo | Transmitir o movimento do servo à pá | FOTO |
| Arquivos STL | 23 arquivos em [`cad/stl/`](../cad/README.md) | 25 peças | Estado de 12/12/2026. As pás são as originais, sem os cortes. Veja a [lista de adaptações](../ENG4061%20-%20especificacoes%20de%20montagem.md#8-do-modelo-ao-robô-real) | Fabricação | Modelo 3D |

## 3.7 Fixadores, cabos e conectores

| Componente | Modelo | Qtd. | Especificação relevante | Função no projeto | Fonte |
|---|---|---|---|---|---|
| Cabo USB Pi ↔ ESP32 | Cabo branco, marca Kapbom, USB-A em uma ponta (conector do lado do ESP32 [A CONFIRMAR]) | 1 | Também alimenta o ESP32 | Comunicação serial e alimentação | EST |
| Cabo da câmera | USB (integrado à câmera) | 1 | — | Vídeo | EST |
| Cabos dos motores NXT | Cabo NXT de 6 vias (branco, preto, vermelho, verde, amarelo, azul), terminação adaptada [A CONFIRMAR] | 2 | Ver pinagem em [5.5](05-projeto-eletrico.md#55-motores-e-encoders-lego-nxt) | Potência do motor e sinais do encoder | EST |
| Miniprotoboard | Branca, permaneceu na montagem final | 1 | Houve mau contato dos encoders na protoboard durante os testes | Interligação da HW-627, sinais e terra comum | EST, FOTO |
| Jumpers e fios | [A CONFIRMAR] | — | — | Sinais e alimentação | — |
| Ligação EEP ↔ VCC na HW-627 | Jumper/fio | 1 | Mantém o nSLEEP da DRV8833 em nível alto | Habilitar o driver | EST |
| Parafusos, porcas, espaçadores | M4, M3 e M2,5. Lista **do projeto** em [especificações de montagem](../ENG4061%20-%20especificacoes%20de%20montagem.md#34-lista-de-compras); os usados no robô não foram inventariados | — | Colunas impressas entre o chassi e a torre | Fixação | FOTO |
| Cola quente, fita crepe e fita amarela | — | — | Usadas em reguladores, servos, câmera, ESP32 e pá superior | Fixação e isolação na montagem final | FOTO |
| Abraçadeiras de nylon | — | — | — | Organização dos cabos | FOTO |

## 3.8 Materiais auxiliares e ferramentas de software

| Item | Uso | Fonte |
|---|---|---|
| Tabuleiro de calibração (xadrez, quadrados de 25 mm) | Calibração intrínseca da câmera | EST |
| AprilTags família tag25h9, lado do quadrado preto 42 mm | Alvos da navegação autônoma (experimental) | EST |
| Impressora 3D e fatiador | Fabricação das peças impressas — modelo da impressora e material [A CONFIRMAR] | — |
| PlatformIO (pioarduino, Arduino-ESP32 3.3.x), ArduinoJson 7, ESP32Servo 3 | Firmware | FW |
| Python 3.10+ (station), Python 3.11 (`.venv-vision`), paho-mqtt 2.x | Ground station e YOLO | GS |
| MediaMTX 1.21.4 | Vídeo na ground station | GS |
| FFmpeg com libx264 (no Raspberry Pi) | Codificação H.264 | EST |
| OpenCV, pupil-apriltags | AprilTag e captura | EST |
| Ultralytics YOLO11s, PyTorch | Detecção de artefatos (experimental) | GS |

## 3.9 Licenças de terceiros

| Software | Licença declarada no pacote instalado | Uso |
|---|---|---|
| MediaMTX | MIT (arquivo LICENSE do binário) | Binário externo, não versionado |
| Eclipse Paho MQTT Python | EPL-2.0 ou BSD-3-Clause (EDL-1.0) | Dependência pip |
| ArduinoJson | MIT | Dependência PlatformIO |
| ESP32Servo | Não declarada no pacote baixado pelo PlatformIO (verificar no repositório upstream) | Dependência PlatformIO |
| Ultralytics YOLO | AGPL-3.0 | Dependência pip da visão (experimental) |
| pupil-apriltags | MIT | Dependência pip |
| OpenCV | Apache-2.0 | Dependência pip |

O repositório **não possui arquivo de licença próprio**. A escolha de uma licença é decisão do grupo (ver pendências). O uso do Ultralytics sob AGPL-3.0 deve ser considerado caso o código de visão seja redistribuído.
