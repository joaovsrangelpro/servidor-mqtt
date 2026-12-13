# rover03: rover de competição com coleta de artefatos

**ENG4061 – Projeto de Robótica · PUC-Rio · 2026.2**

[▶ Vídeo](https://youtu.be/nCnAPGk_e5o) · [Montagem](docs/06-instrucoes-de-montagem.md) · [Modelos 3D](cad/README.md) · [Resultados](docs/16-resultados-da-competicao.md) · [Galeria](docs/19-galeria.md) · [Toda a documentação](#documentação-detalhada)

![rover03 na configuração final](docs/assets/photos/rover03-vista-geral.jpg)

*Robô após a competição, 11/12/2026. [Ver a galeria completa](docs/19-galeria.md).*

O rover03 é um robô móvel com duas pás articuladas para coletar objetos. Ele usa um ESP32 para controlar motores e servos, um Raspberry Pi 3B para comunicação e vídeo, e uma ground station no navegador. Na competição de 11/12/2026, chegou ao primeiro alvo em modo autônomo, passou para o controle manual e **coletou uma peça da categoria `exotico`**.

## Vídeo de apresentação

[![Assista à apresentação do rover03 no YouTube](https://i.ytimg.com/vi/nCnAPGk_e5o/hqdefault.jpg)](https://youtu.be/nCnAPGk_e5o)

[Assistir no YouTube](https://youtu.be/nCnAPGk_e5o)

## Integrantes

- João Victor Rangel
- Gabriel Fayad
- Thiago Saavedra
- Raphael Zylberman

## Contexto

Na competição da disciplina, cada equipe opera um rover em uma arena com artefatos impressos em 3D e marcadores AprilTag. O robô deve localizar, identificar, coletar e descarregar os artefatos. A comunicação segue um [contrato oficial](contrato_competicao.md): MQTT para comandos e estados, e vídeo para o painel dos juízes.

## Objetivos

1. Construir um rover com um mecanismo de coleta próprio.
2. Controlar a velocidade das rodas com realimentação dos encoders.
3. Integrar robô, ground station e servidor da competição por MQTT.
4. Transmitir o vídeo do robô.
5. Desenvolver detecção de artefatos (YOLO) e aproximação autônoma (AprilTag).

## Descrição do robô

O robô tem tração dianteira diferencial, com dois motores LEGO NXT, e um rodízio esférico atrás. A torre impressa em 3D leva o Raspberry Pi, o ESP32, os reguladores e a câmera. A bateria e as pás ficam na frente.

| Característica | Valor |
|---|---|
| Locomoção | 2 motores NXT com encoder, rodas de 56,16 mm |
| Coleta | 2 pás independentes, 2 graus de liberdade |
| Controle das rodas | PI por roda, no ESP32 |
| Velocidade manual máxima configurada | 0,25 m/s e 1,5 rad/s |
| Energia | LiPo 3S, 11,1 V, 4500 mAh, com 4 conversores LM2596 |
| Vídeo | H.264, 640×480, 15 fps (configuração padrão) |
| Paradas automáticas | 200 ms (ESP32) e 0,4 s (agente do Pi) |

## Arquitetura

```mermaid
flowchart LR
    classDef ok fill:#d4edda,stroke:#1e7e34,color:#000
    classDef exp fill:#fff3cd,stroke:#b8860b,color:#000
    classDef fail fill:#f8d7da,stroke:#b02a37,color:#000
    OP["Operador"]:::ok --> GS["Ground station<br/>Python + navegador"]:::ok
    GS <-- MQTT --> B["Broker oficial"]:::ok
    B <-- MQTT --> PI["Raspberry Pi 3B<br/>robo_agente.py"]:::ok
    CAM["Câmera USB"]:::ok --> PI
    PI -- "vídeo UDP" --> GS
    PI -- "serial JSON" --> ESP["ESP32<br/>firmware V3"]:::ok
    ESP --> M["Motores NXT"]:::ok
    ESP --> S["Servos das pás"]:::ok
    GS -. "WHIP" .-> P["Painel oficial"]:::fail
    GS -. "RTSP" .-> Y["YOLO"]:::exp
```

Verde: usado na competição. Amarelo: experimental. Vermelho: não funcionou na competição. Detalhes em [2. Arquitetura](docs/02-arquitetura-do-sistema.md).

## Componentes principais

| Função | Componente |
|---|---|
| Computador embarcado | Raspberry Pi 3 Model B v1.2 |
| Microcontrolador | ESP32 DevKit |
| Driver dos motores | DRV8833 (placa HW-627) |
| Motores | 2 LEGO NXT com encoder |
| Servos | 2 Tower Pro MG996R |
| Câmera | Webcam USB |
| Bateria | LiPo FLOUREON 3S, 4500 mAh |
| Reguladores | 4 módulos LM2596 |

Lista completa em [3. Lista de componentes](docs/03-lista-de-componentes.md).

## Mecanismo de coleta

Cada pá é movida por um servo, por meio de uma biela. A inferior (0 a 90°) desce até o piso e levanta a peça. A superior (0 a 45°) fecha sobre ela. Para soltar, as pás se abrem e o robô recua.

![Posições das pás](docs/assets/photos/mecanismo-posicoes-das-pas.jpg)

Detalhes em [4. Projeto mecânico](docs/04-projeto-mecanico.md).

## Ground station

O painel abre no navegador do notebook. Ele mostra o vídeo do robô e a telemetria, e envia comandos de movimento, das pás e de parada de emergência.

![Painel da ground station](docs/assets/photos/ground-station-pov.jpg)

Detalhes em [9. Ground station](docs/09-ground-station.md).

## Modos de operação

| Modo | Descrição | Situação |
|---|---|---|
| Manual | Teleoperação por teclado ou botões | **Usado na competição**, na maior parte da prova |
| Autônomo | Busca e aproximação de AprilTags | Experimental. Usado na competição **até o primeiro alvo**, segundo os integrantes |
| Detecção com YOLO | Identificação de artefatos na ground station | Experimental. Não usada na competição |

## Resultados na competição

| Resultado | Situação |
|---|---|
| Coleta de uma peça `exotico` e descarga na área de descarga | ✅ |
| MQTT com o servidor oficial; estados e artefatos registrados | ✅ |
| Vídeo do robô na ground station | ✅ |
| Vídeo do robô no painel oficial | ❌ Causa não comprovada |
| Câmera da arena na ground station | ❌ Provável falta de configuração |
| Aproximação autônoma do primeiro alvo, com passagem automática para manual | ✅ Uma vez, por relato dos integrantes |
| Restante da prova em modo autônomo | Não tentado: operação manual |
| Detecção com YOLO | Não usada |

![Transporte e soltura da peça](docs/assets/photos/competicao-sequencia.jpg)

Análise completa em [16. Resultados da competição](docs/16-resultados-da-competicao.md).

## Limitações conhecidas

- O **código do agente do Raspberry Pi não está neste repositório** e o grupo não tem mais acesso ao robô. A documentação descreve o agente, mas o robô não pode ser reproduzido por completo.
- As **tensões dos reguladores não foram medidas** e o destino de cada um não foi registrado.
- O firmware gira o robô ao contrário do comando. O painel compensa isso na teleoperação. No modo autônomo, a correção provavelmente foi feita no Raspberry Pi no dia da prova, sem registro ([12.6](docs/12-navegacao-autonoma.md#126-o-que-falta-para-uma-autonomia-confiável)).
- A tensão da bateria mostrada no painel não é real.
- O chicote da bateria tem **as cores invertidas**. Leia [5.7.3](docs/05-projeto-eletrico.md#573-polaridade-do-conector-da-bateria) antes de ligar.
- A montagem real usa **adaptações improvisadas** (cola quente, fita, pás serradas e coladas) e difere do modelo 3D. Veja a [lista de adaptações](ENG4061%20-%20especificacoes%20de%20montagem.md#8-do-modelo-ao-robô-real).
- USB e Wi-Fi apresentaram instabilidade nos testes.

Lista e propostas em [17. Limitações e trabalhos futuros](docs/17-limitacoes-e-trabalhos-futuros.md).

## Guia rápido

Conhecer o painel, sem robô e sem instalar dependências (Python 3.10 ou mais recente):

```bash
git clone https://github.com/joaovsrangelpro/servidor-mqtt.git
cd servidor-mqtt
./scripts/simulate.sh          # abra http://127.0.0.1:8080
```

A simulação usa um agente de referência, diferente do que roda no robô.

Operar o robô, com o MediaMTX instalado:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
install -m 600 .env.example .env        # preencha com os dados da equipe
cp config/gs.json config/gs.local.json  # preencha arena_url e arena_kind
set -a; . ./.env; set +a
.venv/bin/python -m rover station --video --config config/gs.local.json
```

Compilar o firmware usado no robô:

```bash
cd firmware/rover03_v3 && pio run
```

Executar os testes:

```bash
ROVER_PYTHON=.venv/bin/python ./scripts/test.sh
```

Passo a passo em [13. Instalação](docs/13-instalacao-e-configuracao.md) e [14. Manual de operação](docs/14-manual-de-operacao.md).

## Documentação detalhada

| Documento | Conteúdo |
|---|---|
| [1. Visão geral](docs/01-visao-geral.md) | Contexto, objetivos e o que mudou no projeto |
| [2. Arquitetura do sistema](docs/02-arquitetura-do-sistema.md) | Diagramas de todos os fluxos |
| [3. Lista de componentes](docs/03-lista-de-componentes.md) | BOM completa |
| [4. Projeto mecânico](docs/04-projeto-mecanico.md) | Chassi, torre e mecanismo de coleta |
| [5. Projeto elétrico](docs/05-projeto-eletrico.md) | Pinagem, alimentação e proteções |
| [6. Instruções de montagem](docs/06-instrucoes-de-montagem.md) | **Passo a passo com fotografias** |
| [7. Firmware ESP32](docs/07-firmware-esp32.md) | Controle, protocolo serial e versões |
| [8. Raspberry Pi](docs/08-raspberry-pi.md) | Agente, serviço e rede |
| [9. Ground station](docs/09-ground-station.md) | Painel, comandos e vídeo |
| [10. Comunicação MQTT](docs/10-comunicacao-mqtt.md) | Tópicos, payloads e brokers |
| [11. Visão computacional](docs/11-visao-computacional.md) | Câmera, AprilTag e YOLO |
| [12. Navegação autônoma](docs/12-navegacao-autonoma.md) | Lei de controle e validação |
| [13. Instalação e configuração](docs/13-instalacao-e-configuracao.md) | Preparar o ambiente |
| [14. Manual de operação](docs/14-manual-de-operacao.md) | Ligar, operar e desligar |
| [15. Testes e validação](docs/15-testes-e-validacao.md) | Matriz de validação |
| [16. Resultados da competição](docs/16-resultados-da-competicao.md) | Resultados e análise crítica |
| [17. Limitações e trabalhos futuros](docs/17-limitacoes-e-trabalhos-futuros.md) | Prioridades |
| [18. Solução de problemas](docs/18-solucao-de-problemas.md) | Diagnóstico por sintoma |
| [19. Galeria](docs/19-galeria.md) | Fotografias |
| [Especificações de montagem (modelo 3D)](ENG4061%20-%20especificacoes%20de%20montagem.md) | Peças impressas, parafusos e diferenças para o robô real |
| [Modelos 3D](cad/README.md) | Arquivos STL |
| [Modelos YOLO](models/README.md) e [dataset](ENG4061%20-%20Object%20Detection.v1i.yolov11.zip) | Pesos treinados e 606 imagens rotuladas |
| [Pendências da entrega](docs/PENDENCIAS_ENTREGA.md) | O que falta confirmar e o que não pode mais ser verificado |

Complementos: [contrato oficial](contrato_competicao.md), [guia de comandos](COMANDOS.md), [YOLO na ground station](docs/YOLO_GS.md), [melhorias do YOLO](docs/YOLO_MELHORIAS.md) e [documentação legada](docs/legado/README.md).

## Estrutura do repositório

```text
├── README.md
├── COMANDOS.md                 Guia de comandos da ground station
├── contrato_competicao.md      Contrato oficial da competição
├── cad/                        Modelos 3D das peças impressas (STL)
├── config/                     Configurações da ground station e do YOLO
├── docs/                       Documentação técnica
│   ├── assets/photos/          Fotografias
│   └── legado/                 Documentos do software de referência
├── firmware/
│   ├── rover03_v3/             Firmware usado no robô
│   └── esp32/                  Firmware de referência (não usado no robô)
├── models/                     Modelos YOLO treinados
├── ENG4061 - Object Detection….zip   Dataset do YOLO (606 imagens)
├── raspberry_pi/               Configuração do agente do robô (código indisponível)
├── rover/                      Ground station e agente de referência
├── scripts/                    Simulação, broker local e testes
├── tests/                      Testes automatizados
├── tools/                      Ferramentas do dataset e do YOLO
└── yolo_gs.py                  Detecção YOLO (experimental)
```

Os arquivos que tratam do robô construído e os do software de referência estão separados em [1.4](docs/01-visao-geral.md#14-o-que-é-deste-repositório-e-o-que-não-é).
