# 8. Raspberry Pi

Anterior: [7. Firmware ESP32](07-firmware-esp32.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [9. Ground station](09-ground-station.md)

> **Fonte e limite desta página.** O agente embarcado é o `robo_agente.py`, que roda no Raspberry Pi como serviço `rover-agente`. **O código não está neste repositório**: existe apenas no Pi (`~/rover/`). Esta página foi escrita a partir do documento de estado do projeto (`ROVER03_ESTADO_DO_PROJETO.md`, 09/12/2026), que descreve o agente em detalhe. O grupo **não tem mais acesso ao robô**, e nenhuma cópia do código foi encontrada no notebook; por isso ele não pôde ser incluído nem conferido. Alterações feitas no Pi entre 09/12 e a competição não estão refletidas aqui. Houve alterações, feitas por SSH e sem registro: um integrante se lembra de ter editado arquivos no Pi, mas não do conteúdo. Os indícios apontam para a passagem automática para `MANUAL` ao chegar ao alvo ([12.2](12-navegacao-autonoma.md#122-sequência-de-estados)) e para o sentido do giro em modo autônomo ([12.6](12-navegacao-autonoma.md#126-o-que-falta-para-uma-autonomia-confiável)).
>
> O agente de referência deste repositório (`python -m rover agent`, documentado em [docs/legado](legado/README.md)) **não roda no robô**.

## 8.1 Hardware e sistema operacional

| Item | Valor |
|---|---|
| Placa | Raspberry Pi 3 Model B v1.2 (Wi-Fi somente 2,4 GHz) |
| Sistema | Raspberry Pi OS atual, em cartão SD novo (o cartão do laboratório tinha Raspbian 8 Jessie com Python 3.4, antigo demais). Versão exata: [A CONFIRMAR] (`cat /etc/os-release`) |
| Nome na rede | `robotica1` (acesso por `robotica1.local` via mDNS) |
| Dispositivos | ESP32 em `/dev/ttyUSB0`; câmera USB em `/dev/video0` (índice 0) |
| Acesso | SSH (com senha; não havia chave SSH configurada em 11/12) ou VNC |

## 8.2 Organização dos arquivos no Pi

| Caminho | Conteúdo |
|---|---|
| `~/rover/robo_agente.py` | Agente principal (MQTT, controle, câmera, AprilTag, vídeo) |
| `~/rover/rover.env` | Configuração com a senha MQTT (permissão 600). **Nunca versionar** |
| `~/rover/rover.env.exemplo` | Modelo sem segredos (ver [`raspberry_pi/rover.env.example`](../raspberry_pi/rover.env.example)) |
| `~/rover/rover-agente.service` | Modelo da unidade systemd |
| `~/rover/instalar_pi.sh` | Instalação de dependências e do serviço |
| `~/rover/calibracao.npz` | Calibração da câmera (cópia) |
| `~/SegueTag/venv/` | Ambiente Python usado pelo serviço (OpenCV headless, pupil-apriltags, pyserial, numpy, paho-mqtt) |
| `~/SegueTag/teste_apriltag.py`, `segue_tag.py`, `testador.py`, `calibracao.npz` | Testes de visão e de serial sem o agente |

**A câmera e a serial só podem ser abertas por um processo de cada vez.** O agente é o único dono das duas. Antes de usar `segue_tag.py`, `testador.py` ou `teste_apriltag.py`, pare o serviço: `sudo systemctl stop rover-agente`.

## 8.3 Instalação

Partindo de um Raspberry Pi OS atualizado, com os arquivos do agente em `~/rover/`:

```bash
sudo apt update && sudo apt install -y python3-venv ffmpeg mosquitto-clients
python3 -m venv ~/SegueTag/venv
~/SegueTag/venv/bin/pip install --timeout 300 --retries 10 \
    opencv-python-headless numpy pyserial paho-mqtt pupil-apriltags
cd ~/rover
cp rover.env.exemplo rover.env && chmod 600 rover.env && nano rover.env
bash instalar_pi.sh                   # instala ffmpeg e dependências no venv e cria o serviço
```

Observações registradas na integração:

- "externally-managed-environment" ao usar `pip`: o `pip` chamado era o do sistema. Use sempre o `pip` do venv (`~/SegueTag/venv/bin/pip`); não use `--break-system-packages`.
- O OpenCV do Pi é *headless* (sem janelas); por isso a calibração da câmera foi feita no notebook.
- Downloads lentos do OpenCV: `--timeout 300 --retries 10` ou baixar o `.whl` pelo navegador.
- `instalar_pi.sh` aceita outro Python: `PYTHON=/caminho/python bash instalar_pi.sh`.

## 8.4 Configuração (`~/rover/rover.env`)

Modelo com placeholders em [`raspberry_pi/rover.env.example`](../raspberry_pi/rover.env.example):

| Variável | Exemplo | Descrição |
|---|---|---|
| `ROVER_ID` | `rover03` | ID da equipe (usuário MQTT e caminho do vídeo) |
| `MQTT_HOST` | `192.168.50.3` (competição) | Broker. Antes do dia da prova o servidor estava em `192.168.50.171`; na prova, `192.168.50.3` |
| `MQTT_PORT` | `1883` | — |
| `MQTT_PASSWORD` | `<senha da equipe>` | Entregue pela organização. Não versionar |
| `SERIAL_PORT` | `/dev/ttyUSB0` | ESP32 |
| `CAMERA` | `0` | Índice da câmera |
| `GS_HOST` | *(opcional)* | IP da ground station. Se definido, tem prioridade sobre `gs/video` |
| `VIDEO_PORT` | `5000` | Porta UDP da ground station |
| `VIDEO_FPS` | `15` | Use 10 se a CPU saturar |
| `VIDEO_KBPS` | `1200` | Limitado internamente a 1350 kbps |
| `VIDEO_ENCODER` | `sw` | `sw` = libx264 (validado); `hw` = h264_v4l2m2m (não testado) |
| `DESCARGA_TAG` | *(opcional)* | ID da tag da área de descarga |
| `CALIBRACAO` | *(opcional)* | Caminho do `calibracao.npz` |

Opções de linha de comando para teste: `--sem-camera` e `--sem-video`.

## 8.5 Estrutura do agente

Quatro threads:

| Thread | Função |
|---|---|
| MQTT | Cliente paho-mqtt 2.x; keepalive de 2 s; reconexão automática a cada 1–8 s |
| Controle (20 Hz) | Decide `v`, `w`, `q1`, `q2`; escreve na serial; lê a telemetria do ESP32; publica estado e bateria |
| Câmera e AprilTag | Captura 640×480, detecta tags, mantém o último quadro |
| Vídeo | Entrega quadros ao ffmpeg no ritmo de `VIDEO_FPS` |

O `ts` publicado usa o relógio do Pi corrigido pelo `ts` do `arena/state` (o Pi 3 não tem relógio de tempo real e, sem internet, fica com a hora errada).

## 8.6 MQTT: tópicos assinados

O agente assina `rover/rover03/cmd/#`, `rover/rover03/gs/video` e `arena/state`. **Comandos retidos são ignorados.** O `ts` dos comandos não é validado (usa-se a hora de chegada).

| Tópico | Payload | Efeito |
|---|---|---|
| `cmd/vel` | `{"linear":-1..1,"angular":-1..1}` | Em MANUAL: `v = linear × 0,25 m/s`, `w = angular × 1,5 rad/s`. Ignorado em AUTONOMO |
| `cmd/stop` | `{}` | Zera as rodas, força MANUAL e IDLE. Não exige rearme |
| `cmd/mode` | `{"mode":"MANUAL"\|"AUTONOMO"}` | Troca e confirma em `mode`. Recusa AUTONOMO sem ESP32 conectado |
| `cmd/arm` | `{"preset":...}`, `{"joint":"pa"\|"elevacao"\|"avanco","angle":graus}` ou `{"joints":[q1,q2]}` | Somente em MANUAL. `pa` → q1; `elevacao` e `avanco` → q2. Presets aceitam também nomes em português (Coleta, Transporte, Descarga) |
| `cmd/gripper` | `{"action":"open"\|"close"}` | `open` → preset RELEASE; `close` → COLLECT |
| `cmd/target` | `{"tag":N}` ou `{"tag":null}` | Extensão da equipe: restringe a autonomia a uma tag |
| `gs/video` | `{"host":"IP","port":5000}` (retido) | Destino do vídeo |

> **Ponto a confirmar.** A ground station publica as juntas e os presets nos tópicos `cmd/arm_joint` e `cmd/arm_preset` (extensões dentro de `rover/rover03/`), não em `cmd/arm`. O documento de 09/12 descreve o formato `{"joint","angle"}` como "o formato da station", e as pás foram comandadas pelo painel na prova; portanto o agente instalado trata esses comandos. O tópico exato tratado e os valores dos presets só poderiam ser conferidos no `robo_agente.py`, que está indisponível.

## 8.7 MQTT: tópicos publicados

| Tópico | Payload | QoS / retain | Frequência |
|---|---|---|---|
| `status` | `online`; Last Will `offline` | 1 / retain | Ao conectar |
| `mode` | `{"ts","mode"}` | 1 / retain | A cada mudança (confirmação do `cmd/mode`) |
| `state` | `{"ts","state"}` | 1 / retain | A cada mudança |
| `battery` | `{"ts","v","pct","i"}` | (contrato: 0 / sem retain) | ≈ 1,4 Hz, só após receber `bateria` do ESP32 |
| `mission` | `{"ts","tags":[{"id","status"}]}` | retain | Publicado **antes** do `state` correspondente |
| `pi/ip` | `{"ts","ip"}` | retain | Extensão; só na versão mais recente do agente |

`battery`: percentual entre `BAT_V_MIN = 6,6 V` e `BAT_V_MAX = 8,4 V`, `i = 0`. Essa faixa é de uma bateria 2S, mas o robô usa uma 3S. Como o GPIO 34 também não tem divisor, o valor publicado não representa a bateria (ver [5.8](05-projeto-eletrico.md#58-medição-de-bateria)).

## 8.8 Comunicação com o ESP32

- Abre `SERIAL_PORT` a 115200 baud e espera ~2 s (o ESP32 reinicia ao abrir a porta).
- Envia `{"seq","v","w","q1","q2"}` a **20 Hz**; cada mensagem é ordem e sinal de vida para o watchdog de 200 ms.
- Lê a telemetria JSON (20 Hz) e usa `bateria`; o log mostra `esp32=True` quando há comunicação.
- O protocolo está em [7.8](07-firmware-esp32.md#78-protocolo-serial).

## 8.9 Câmera e AprilTags

| Parâmetro | Valor |
|---|---|
| Resolução | 640×480 (a calibração só vale nessa resolução) |
| Calibração | `fx = 820,09`, `fy = 824,42`, `cx = 339,27`, `cy = 262,83` px; erro médio de reprojeção 0,363 px |
| Família | tag25h9 (o código começou com tag36h11 e não detectava nada) |
| Tamanho | 0,042 m (lado do quadrado preto, sem a margem branca; o valor inicial de 0,025 dava distâncias com 64% do real) |
| Detector | `pupil_apriltags.Detector(families="tag25h9", quad_decimate=2.0)` com `estimate_tag_pose=True` |
| Desempenho | ≈ 30 fps no Pi 3 com a detecção sozinha (limite da câmera) |
| Convenção | `tx` > 0 com a tag à direita do centro da imagem; `tz` = distância para frente |

Detalhes em [11. Visão computacional](11-visao-computacional.md).

## 8.10 Modos, estados e controle manual

- **MANUAL** (usado na prova depois do primeiro alvo): `cmd/vel` define `v` e `w`; homem-morto de **0,4 s** (o contrato exige no máximo 0,5 s). Estado publicado: `NAVEGACAO` em movimento e `IDLE` parado; `COLETA` se o operador entrou em MANUAL a partir de `ARTEFATO_ENCONTRADO`; `IDLE` na fase de descarga.
- **AUTONOMO** (experimental; usado na prova até o primeiro alvo, por relato): busca e aproximação por AprilTag; ver [12. Navegação autônoma](12-navegacao-autonoma.md).

Máquina de estados em [2.8](02-arquitetura-do-sistema.md#28-máquina-de-estados-do-rover).

## 8.11 Vídeo

O agente escreve quadros BGR 640×480 no stdin do ffmpeg, repetindo o último quadro se a câmera atrasar:

```text
ffmpeg ... -c:v libx264 -profile:v baseline -preset ultrafast -tune zerolatency -threads 1
       -b:v 1200k -maxrate 1200k -bufsize 120k -g FPS -keyint_min FPS -bf 0 -sc_threshold 0
       -x264-params slices=1:repeat-headers=1:sliced-threads=0
       -f mpegts udp://HOST:5000?pkt_size=1316
```

Conferido com ffprobe: H.264 Constrained Baseline, 640×480, sem B-frames, keyframe a cada 1 s, SPS/PPS em todo keyframe (padrão da seção 4.1 do contrato).

**Destino:** `GS_HOST` no `rover.env` ou a mensagem retida `rover/rover03/gs/video` `{"host":"<IP da ground station>","port":5000}`. Sem destino, o vídeo não é enviado e o log mostra `video=None`. Procedimento em [14.9](14-manual-de-operacao.md#149-configuração-do-destino-de-vídeo).

**CPU do Pi 3:** a AprilTag e o libx264 juntos não foram medidos. Se houver saturação, reduza `VIDEO_FPS` para 10.

## 8.12 Reconexão e comportamentos de segurança

| Evento | Comportamento |
|---|---|
| Sem `cmd/vel` por 0,4 s em MANUAL | `v = w = 0` |
| Perda do broker | Zera as rodas, força MANUAL e IDLE; o modo autônomo não volta sozinho. Detecção em poucos segundos (keepalive 2 s) |
| Broker volta | Reconexão automática a cada 1–8 s, sem reiniciar o serviço |
| Agente trava ou morre | Watchdog de 200 ms do ESP32 para os motores |
| SIGTERM / `systemctl stop` | Envia zeros ao ESP32 e publica `offline` |
| `cmd/mode AUTONOMO` sem ESP32 | Recusado; o modo atual é reafirmado |

## 8.13 Serviço systemd, inicialização e logs

O `instalar_pi.sh` gera `/etc/systemd/system/rover-agente.service` com `User=` o usuário do Pi, `SupplementaryGroups=dialout video`, `EnvironmentFile=~/rover/rover.env` e `Restart=always`, e habilita o serviço no boot. O conteúdo exato da unidade não está disponível.

```bash
systemctl status rover-agente
journalctl -u rover-agente -f              # log ao vivo
journalctl -u rover-agente -n 50 --no-pager
sudo systemctl restart rover-agente        # após editar o .py ou o rover.env
sudo systemctl stop rover-agente           # libera câmera e serial
sudo systemctl start rover-agente
```

No início, o log mostra "conectado ao broker", "ESP32 conectado em /dev/ttyUSB0" e "camera aberta". Depois, uma linha a cada 5 s:

```text
modo=MANUAL estado=IDLE mqtt=True esp32=True video=192.168.50.x tags=[]
```

## 8.14 Rede

- O Wi-Fi do Pi 3 só opera em 2,4 GHz. Na competição, a rede `ARENA-5G` foi detectada pelo Pi em **2437 MHz** (canal 6 de 2,4 GHz), apesar do nome.
- Cadastrar uma rede sem perder o acesso atual:

```bash
sudo nmcli connection add type wifi con-name arena ssid "<SSID>" \
     wifi-sec.key-mgmt wpa-psk wifi-sec.psk "<SENHA_DO_WIFI>" connection.autoconnect-priority 10
nmcli connection show --active             # anote a conexão atual
sudo nmcli connection up arena             # a sessão SSH cai; reconecte pela nova rede
nmcli -f SSID,FREQ,SIGNAL device wifi list # confere a frequência da rede
```

- Encontrar o Pi na nova rede: `ssh <usuario>@robotica1.local`, ou ler o tópico retido `rover/rover03/pi/ip` (se a versão instalada o publica), ou consultar o roteador.
- Plano B: cabo Ethernet direto entre o notebook e o Pi (`robotica1.local`).

## 8.15 Desligamento seguro

```bash
sudo systemctl stop rover-agente     # zera os motores e publica offline
sudo shutdown -h now                 # aguarde o LED verde parar de piscar antes de cortar a energia
```

A montagem tem um módulo com botão ligado ao GPIO do Pi, compatível com um botão de desligamento. A função, o pino e o software correspondente não foram confirmados [A CONFIRMAR]. Até isso ser verificado, use `shutdown`. Cortar a energia sem `shutdown` pode corromper o cartão SD.

## 8.16 Diagnóstico rápido

| Verificação | Comando |
|---|---|
| Serviço ativo e últimas linhas | `systemctl status rover-agente` |
| ESP32 presente | `ls -l /dev/ttyUSB*` |
| Câmera presente | `v4l2-ctl --list-devices` |
| Reset do hub USB / desconexões | `dmesg -w` (procure `USB disconnect`, `reset`) |
| Subtensão | `vcgencmd get_throttled` (`0x0` = sem eventos) |
| Rede atual e frequência | `nmcli -f ACTIVE,SSID,FREQ device wifi list` |
| Alcance do broker | `nc -vz 192.168.50.3 1883` |
| Mensagens do robô | `mosquitto_sub -h <broker> -u rover03 -P "$MQTT_PASSWORD" -t 'rover/rover03/#' -v` (após `set -a; . ~/rover/rover.env; set +a`) |
| CPU | `top` |
