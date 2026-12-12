# 9. Ground station

Anterior: [8. Raspberry Pi](08-raspberry-pi.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [10. Comunicação MQTT](10-comunicacao-mqtt.md)

A ground station é a parte deste repositório usada na competição. Ela roda no notebook do operador (macOS, Apple Silicon, na prova) e é iniciada com `python -m rover station`.

![Painel com o vídeo do robô e a área da arena indisponível](assets/photos/ground-station-pov.jpg)

![Controles de teleoperação, mecanismo de coleta e telemetria](assets/photos/ground-station-controles.jpg)

*Quadros de um vídeo de 11/12/2026, 11:48, durante um teste no chão antes da prova. À esquerda, o vídeo do robô funciona; à direita, a arena mostra "Fonte indisponível". Não há captura de tela direta do painel.*

## 9.1 Arquitetura

```mermaid
flowchart LR
    classDef ok fill:#d4edda,stroke:#1e7e34,color:#000
    classDef fail fill:#f8d7da,stroke:#b02a37,color:#000
    NAV["Navegador<br/>index.html + app.js"]:::ok -- "GET /api/status a cada 350 ms" --> HTTP["ThreadingHTTPServer<br/>127.0.0.1:8080"]:::ok
    NAV -- "POST /api/control<br/>X-Rover-Control: token" --> HTTP
    HTTP --> ST["Station<br/>rover/station.py"]:::ok
    ST -- "encode_command<br/>rover/contract.py" --> MQ["PahoClient<br/>rover/mqtt.py"]:::ok
    MQ <--> BR["Broker MQTT"]
    ST --> VS["VideoStation<br/>rover/video.py"]:::ok
    VS --> L["MediaMTX local"]:::ok
    VS --> R["MediaMTX retransmissor + WhipProxy"]:::fail
    NAV -- "iframe WebRTC 127.0.0.1:8891/pov" --> L
    NAV -- "iframe arena_url" --> A["Página da arena (servidor)"]:::fail
```

| Módulo | Função |
|---|---|
| [`rover/__main__.py`](../rover/__main__.py) | CLI: `station`, `mqtt-monitor`, `video-send`, `sim`, `scenarios` etc. |
| [`rover/station.py`](../rover/station.py) | Estado agregado, servidor HTTP do painel, validação e publicação dos comandos |
| [`rover/contract.py`](../rover/contract.py) | Esquemas, QoS e validação estrita dos payloads do contrato |
| [`rover/mqtt.py`](../rover/mqtt.py) | Cliente Paho (MQTT 3.1.1, sessão limpa, keepalive 3 s, reconexão 1–8 s), monitor de pacotes |
| [`rover/video.py`](../rover/video.py) | MediaMTX local, retransmissor WHIP e proxy de autenticação |
| [`rover/ui/`](../rover/ui/) | Painel web (HTML, CSS, JavaScript sem dependências externas) |
| [`config/gs.json`](../config/gs.json) | Configuração padrão; [`config/gs.lab.json`](../config/gs.lab.json) usa a porta 8081, para bancada. A cópia local `config/gs.local.json` (ignorada pelo Git) tem a URL da arena |

## 9.2 Backend

- **Servidor HTTP** apenas em `127.0.0.1` (porta `http_port`, padrão 8080). Rotas: `/`, `/app.js`, `/style.css`, `/api/status` (GET) e `/api/control` (POST).
- **Proteções:** o cabeçalho `Host` precisa ser `127.0.0.1:<porta>` ou `localhost:<porta>`; o POST exige o token `X-Rover-Control` gerado a cada inicialização (embutido na página), `Origin` igual ao host, `Content-Type: application/json` e corpo de 1 a 2048 bytes. Respostas incluem `X-Frame-Options: DENY` e `Cache-Control: no-store`.
- **Telemetria aceita:** `status`, `state`, `mode`, `battery`, `detection` (últimas 12) e `mission`, além de `arena/state`. Payloads fora do contrato são descartados silenciosamente.
- **Comandos:** validados por `encode_command` antes da publicação; `ts` é acrescentado no envio; nenhum comando é publicado com retain.
- **Credenciais:** lidas do ambiente (`MQTT_HOST`, `MQTT_PORT`, `MQTT_TRANSPORT`, `MQTT_PASSWORD`, `WHIP_HOST`, `WHIP_AUTH`, `WHIP_PASSWORD`); as senhas são removidas do ambiente dos subprocessos (MediaMTX, FFmpeg).

## 9.3 Frontend

O painel tem duas áreas:

| Área | Elementos |
|---|---|
| Câmeras | **POV do rover** (WebRTC do MediaMTX local), estado do vídeo, botão **Ativar WHIP** e estado da retransmissão; **Arena** (iframe ou imagem de `arena_url`), botões **Recarregar câmera** e **Abrir em nova aba**, rodada, tempo e pontuação |
| Operação | **Teleoperação** (modos, setas, limite de velocidade), **Mecanismo de coleta** (junta, ângulo, presets), **Telemetria** (estado, modo, bateria, AprilTags), **Detecções** e **Manifesto da arena** |
| Cabeçalho | Indicador MQTT/rover e **Parada de emergência** |

## 9.4 Seleção de modo

Botões **Manual** e **Autônomo** publicam `cmd/mode`. O botão destacado mostra o modo **confirmado** pelo rover (tópico `mode`), não o solicitado. O botão Manual fica **desabilitado** em `NAVEGACAO` e `BUSCA_ARTEFATO`, com o aviso "Navegação em curso. O rover exige modo autônomo nesta etapa." Nessa situação, use a **Parada de emergência**. Observação: em MANUAL o agente publica `NAVEGACAO` quando o robô se move; enquanto isso, o botão Manual aparece desabilitado, o que não impede a teleoperação.

## 9.5 Teleoperação

| Item | Comportamento |
|---|---|
| Entradas | Setas do teclado, botões na tela (pressionar e segurar) ou gamepad com botão de habilitação |
| Taxa | `cmd/vel` a cada 100 ms enquanto há comando; zeros ao soltar |
| Limite manual | Controle deslizante de 10% a 100% (padrão 45%) que multiplica `linear` e `angular` |
| Habilitação | Só envia com rover online, modo MANUAL confirmado e janela do navegador em foco |
| Homem-morto local | Perder o foco, esconder a aba ou soltar todas as teclas envia zero |
| Sequência e idade | Cada pedido leva `source`, `seq` crescente e `issued_ms`; a station rejeita pedidos fora de ordem ou com mais de 250 ms |
| Parada | Botão **Parada de emergência** ou tecla **Esc** → `cmd/stop` (QoS 1) |

**Compensação do giro invertido (usada na prova).** Com o firmware V3, o robô gira ao contrário do `angular` recebido. O painel compensa só na teleoperação manual:

| Controle | `angular` enviado | Resultado no rover03 |
|---|---|---|
| Botão ← e tecla ← | negativo | Gira para a esquerda |
| Botão → e tecla → | positivo | Gira para a direita |

Implementação: `data-drive` trocado nos botões de [`index.html`](../rover/ui/index.html) e mapa `keyboardDirections` em [`app.js`](../rover/ui/app.js). O gamepad **não** é compensado. Se o firmware `historico/main_v3_correcao_lados.cpp` for gravado, desfaça os dois ajustes juntos.

**Gamepad** (`gamepad` em `config/gs*.json`): índice 0, botão de habilitação 4, eixo linear 1, eixo angular 0, ambos invertidos, zona morta 0,15. Não há registro de uso de gamepad na prova.

## 9.6 Controle das pás

| Controle | Publica | Payload |
|---|---|---|
| **Mover junta** — "Rotação da pá inferior" | `cmd/arm_joint` (QoS 1) | `{"ts","joint":"pa","angle":<graus>}` |
| **Mover junta** — "Rotação da pá superior" | `cmd/arm_joint` (QoS 1) | `{"ts","joint":"elevacao","angle":<graus>}` |
| **Inicial / Preparar / Coletar / Transportar / Descarregar** | `cmd/arm_preset` (QoS 1) | `{"ts","preset":"HOME"\|"READY"\|"COLLECT"\|"TRANSPORT"\|"RELEASE"}` |

O campo "Ângulo lógico" aceita 0 a 180; o ESP32 satura em 0–90° (pá inferior) e 0–45° (pá superior). Os controles das pás só ficam habilitados em MANUAL com o rover online. O identificador `avanco` (terceira junta do conceito original) foi retirado do painel.

## 9.7 Telemetria e estado do rover

| Campo do painel | Origem | Observação |
|---|---|---|
| Indicador | Conexão da station ao broker + `status` | "MQTT desconectado", "Rover offline" ou "Rover online" |
| Estado | `state` | Exibido só com o rover online |
| Modo ativo | `mode` | — |
| Bateria | `battery` | Mostra `% / V / A`. No rover03 o valor **não é real** (sem divisor de tensão) |
| AprilTags | `mission` | `#id STATUS` |
| Detecções | `detection` | Artefato, confiança, tag |
| Manifesto, rodada, tempo, pontuação | `arena/state` | Tempo = `elapsed_ms + (agora − t_ref)` com a rodada em curso |

## 9.8 Registro de artefatos

A station **não publica** `detection`; ela só exibe as publicações recebidas. No projeto, a publicação de `detection` era responsabilidade do `yolo_gs.py` (ver [11.6](11-visao-computacional.md#116-integração-experimental-com-a-ground-station)), que não foi usado na prova. Os integrantes informaram que foi possível registrar artefatos coletados no sistema da competição; o mecanismo usado para isso (publicação manual, `mission`/`state` do agente ou ação do juiz) deve ser confirmado ([PENDENCIAS_ENTREGA.md](PENDENCIAS_ENTREGA.md)).

## 9.9 Vídeo: câmera local, MediaMTX e WHIP

**MediaMTX local** (configuração gerada por `mediamtx_config`), com as portas de `config/gs*.json`:

| Serviço | Endereço | Uso |
|---|---|---|
| Entrada MPEG-TS | `udp+mpegts://0.0.0.0:5000` (opcionalmente restrita a `expected_pi_ip`) | Recebe o vídeo do Pi |
| RTSP | `127.0.0.1:8555/pov` (TCP) | Cópia local para o `yolo_gs.py` e para o retransmissor |
| WebRTC | `127.0.0.1:8891/pov` (ICE UDP em `127.0.0.1:8190`) | POV no painel |
| API | `127.0.0.1:9997` | Estado do caminho (`ready`) |

**Retransmissão WHIP** (botão **Ativar WHIP**, habilitado com o POV disponível):

1. `whip_target()` lê `WHIP_HOST` (só host e porta; padrão 8889), `WHIP_AUTH` (`basic`, `bearer` ou `none`) e `WHIP_PASSWORD`.
2. Um `WhipProxy` local escuta em `127.0.0.1:<porta aleatória>/<uuid>/rover/rover03/whip` e repassa para `http://WHIP_HOST:8889/rover/rover03/whip`, acrescentando `Authorization: Basic base64(rover03:senha)` (ou `Bearer rover03:senha`). A credencial fica só na memória.
3. Um segundo MediaMTX lê `rtsp://127.0.0.1:8555/pov` e o publica com `forward` para o proxy, **sem recodificar**.
4. O painel mostra o estado: "Aguardando sinalização", "SDP aceito pelo servidor" (HTTP 201), "WebRTC conectado" (conexão ICE estabelecida), "Resposta WHIP 4xx/5xx", "Falha de sinalização WHIP" (erro de rede/tempo) ou "Retransmissor reiniciando".

Validação local: WHIP com autenticação Basic contra um MediaMTX de teste e reconexão após reinício do servidor (teste `test_mediamtx_whip_basic_and_independent_local_preview`, aprovado nesta auditoria). **Na competição, o vídeo não chegou ao painel oficial** (ver [16.5](16-resultados-da-competicao.md#165-análise-das-falhas-de-vídeo)).

## 9.10 Visualização da arena

A área **Arena** carrega o `arena_url` do arquivo passado em `--config`:

| Arquivo | Porta | `arena_url` | Resultado |
|---|---|---|---|
| `config/gs.json` | 8080 | `null` | "Fonte indisponível" |
| `config/gs.lab.json` | 8081 | `null` | "Fonte indisponível" |
| `config/gs.local.json` (local, preparado para a prova) | 8080 | `http://192.168.50.3:8080/arena.html`, em `frame` | Tenta abrir a câmera da arena |

**Os indícios apontam que a station foi iniciada com o `gs.lab.json` no dia da prova**: é o arquivo das últimas inicializações registradas contra o broker oficial, e os vídeos das 11:48 e 13:31 mostram a porta 8081. Com ele, a câmera da arena não poderia aparecer (ver [16.5](16-resultados-da-competicao.md#165-análise-das-falhas-de-vídeo)).

A URL é lida **somente na inicialização**. A página é recarregada automaticamente quando a conexão MQTT volta, ou pelo botão **Recarregar câmera**. **Na competição, a câmera da arena não apareceu** (ver [16.5](16-resultados-da-competicao.md#165-análise-das-falhas-de-vídeo)).

## 9.11 Execução

**Desenvolvimento (simulação integrada, sem dependências):**

```bash
./scripts/simulate.sh              # http://127.0.0.1:8080, rover e arena simulados
```

**Desenvolvimento com broker local:** ver [13.6](13-instalacao-e-configuracao.md#136-broker-local-de-desenvolvimento).

**Rede da competição**, com a câmera da arena configurada (procedimento completo em [14.10](14-manual-de-operacao.md#1410-procedimento-usado-na-competição-arena-5g)):

```bash
set -a; . ./.env; set +a                         # MQTT_HOST, MQTT_PASSWORD, WHIP_* (sem eco)
export MEDIAMTX_BIN="$PWD/.build/mediamtx/mediamtx"   # se o MediaMTX não estiver no PATH
.venv/bin/python -m rover station --video --config config/gs.local.json --port 8080
open http://127.0.0.1:8080
```

Este é o comando recomendado. O que foi usado no dia está em [9.10](#910-visualização-da-arena). O ambiente da station era o `.venv-local` (Python 3.14); qualquer venv com `requirements.txt` instalado serve.

## 9.12 Limitações observadas na interface

| Limitação | Causa (código) | Efeito |
|---|---|---|
| **Mensagem de erro de JSON** no aviso do painel (ex.: "Unexpected end of JSON input" no Chrome, "JSON.parse: unexpected end of data" no Firefox) | Em `control()` ([`app.js`](../rover/ui/app.js)), toda resposta não-OK é lida com `response.json()`. As respostas 403 e 404 da station têm corpo **vazio** (`text/plain`), então o parse falha e a exceção do navegador aparece no lugar do motivo real | Esconde a causa verdadeira. Situações que geram 403: station reiniciada com a aba antiga aberta (o token muda a cada inicialização), acesso por endereço diferente de `127.0.0.1`/`localhost` (ex.: IP do Mac ou `.local`), cabeçalho `Origin` diferente. Solução operacional: **recarregar a página** e acessar sempre por `http://127.0.0.1:8080` |
| Botão Manual desabilitado em `NAVEGACAO` | Regra do contrato aplicada ao estado publicado; em MANUAL o agente publica `NAVEGACAO` enquanto o robô se move | Pode confundir o operador; não impede a teleoperação |
| Campo de ângulo aceita 0–180 | Validação genérica da station; os limites reais estão no firmware | O operador não vê que o valor foi saturado (a telemetria do ESP32 não chega ao painel) |
| "Fonte indisponível" não explica o motivo | Com `arena_url` nulo, `showCamera()` retorna sem mensagem específica ([`app.js`](../rover/ui/app.js)) | Uma configuração incompleta parece falha de rede |
| Câmera da arena só recarrega ao reconectar o MQTT ou pelo botão | `showCamera(..., reconnected)` | Se o notebook entrou na rede depois de abrir o painel, a arena fica em branco até recarregar |
| Gamepad sem compensação do giro | A compensação foi feita só para teclado e botões | Giro invertido se usar gamepad |
| Bateria exibida não é real | Sem divisor no ESP32 | Valor sem significado |

A ocorrência da mensagem de erro de JSON durante a prova deve ser confirmada pelos integrantes; o mecanismo acima foi identificado na leitura do código desta auditoria e não foi corrigido (fora do escopo desta etapa).
