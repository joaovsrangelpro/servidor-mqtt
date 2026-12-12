# 18. Solução de problemas

Anterior: [17. Limitações e trabalhos futuros](17-limitacoes-e-trabalhos-futuros.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [19. Galeria](19-galeria.md)

**Como ler as correções:** ✅ funcionou no projeto ou foi confirmada no código; 🔧 recomendada, sem registro de uso no robô.

**Diagnóstico em 1 minuto:** a linha do agente resume o robô. Comece por ela.

```bash
journalctl -u rover-agente -n 5 --no-pager
# modo=MANUAL estado=IDLE mqtt=True esp32=True video=192.168.50.x tags=[]
```

| Campo com problema | Vá para |
|---|---|
| Não consigo entrar no Pi | [18.1](#181-rede-e-ssh) |
| `mqtt=False` | [18.2](#182-mqtt) |
| `esp32=False` | [18.3](#183-esp32-e-comunicação-serial) |
| `video=None` ou tela preta | [18.5](#185-vídeo) |

## 18.1 Rede e SSH

| Sintoma | Possíveis causas | Diagnóstico | Correção |
|---|---|---|---|
| Pi inacessível por SSH | Redes diferentes; Pi ainda iniciando; `.local` não resolve | `ping robotica1.local`; conferir a rede do notebook | ✅ Pôr os dois na mesma rede e usar o IP. 🔧 Cabo Ethernet direto |
| IP mudou | DHCP ou outra rede | Lista do roteador; tópico `rover/rover03/pi/ip`, se publicado | ✅ Usar `robotica1.local`. Atualizar também `gs/video` quando o IP do **notebook** mudar |
| `Broken pipe` | Sessão ociosa; queda de Wi-Fi; troca de rede no Pi | Coincide com mudança de rede? | ✅ Reconectar. Usar `-o ServerAliveInterval=5 -o ServerAliveCountMax=3`. O agente continua rodando: é um serviço |
| `No route to host` | Notebook e Pi em redes diferentes; Pi desligado; isolamento entre clientes | `ipconfig getifaddr en0`; `route -n get <ip>` | ✅ Corrigir a rede. No macOS, conferir a permissão de rede local do terminal |
| `Connection refused` na porta 22 | IP de outro aparelho; SSH desativado | `ssh -v` | 🔧 Conferir o IP; ativar SSH com `raspi-config` |
| `Permission denied` | Usuário ou senha errados | — | 🔧 Conferir o usuário; configurar chave SSH |
| Wi-Fi cai ou oscila | Sinal fraco; canal cheio; interferência; subtensão | `nmcli -f SSID,FREQ,SIGNAL device wifi list` | 🔧 Aproximar do roteador, afastar cabos de potência, conferir a alimentação |
| O Pi não vê a rede | Rede só em 5 GHz | Mesma lista, coluna `FREQ` | ✅ Usar rede de 2,4 GHz. O nome `ARENA-5G` enganava: operava em 2437 MHz |

## 18.2 MQTT

| Sintoma | Possíveis causas | Diagnóstico | Correção |
|---|---|---|---|
| `mqtt=False` no agente | IP antigo do broker; outra rede; senha | `nc -vz 192.168.50.3 1883` no Pi; `MQTT_HOST` no `rover.env` | ✅ Corrigir o endereço (mudou de `.171` para `.3`) e reiniciar o serviço |
| Painel mostra "MQTT desconectado" | `.env` não carregado; broker errado | `echo $MQTT_HOST` no terminal da station | ✅ `set -a; . ./.env; set +a` antes de iniciar |
| `Connection refused` na 1883 | Broker parado; porta errada; túnel SSH caído | `nc -vz <host> 1883` | ✅ Iniciar o broker ou o túnel. O Mosquitto sem configuração só aceita conexões locais |
| Erro de autorização | Usuário ou senha | `mosquitto_sub` com `-u rover03 -P "$MQTT_PASSWORD"` | ✅ Usuário é o ID da equipe. Com broker anônimo, use `--local-broker` e remova a senha |
| Conecta e cai repetidamente | Dois clientes com o mesmo ID; Wi-Fi instável | Procurar outra station ou agente abertos | 🔧 Encerrar a cópia |
| "Rover offline" com o agente ligado | Robô e station em brokers diferentes | Comparar o `MQTT_HOST` dos dois | ✅ Usar o mesmo broker |
| Robô não obedece | Modo `AUTONOMO`; comando retido (é ignorado); janela sem foco | `mqtt-monitor` mostra `cmd/vel`? | ✅ Voltar a `MANUAL`; clicar na página; não usar `-r` em comandos |

## 18.3 ESP32 e comunicação serial

| Sintoma | Possíveis causas | Diagnóstico | Correção |
|---|---|---|---|
| `esp32=False` | Cabo USB; porta mudou; outro programa usando a serial | `ls -l /dev/ttyUSB*`; `sudo fuser -v /dev/ttyUSB0` | ✅ Recolocar o cabo; parar outros programas; conferir `SERIAL_PORT` |
| A porta some e volta como `ttyUSB1` | Reset do hub USB | `dmesg -w` | 🔧 Usar caminho fixo em `/dev/serial/by-id/`; ver [18.4](#184-usb-alimentação-e-interferência) |
| `Permission denied` na serial | Usuário fora do grupo | `groups` | 🔧 `sudo usermod -aG dialout <usuario>` e novo login |
| ESP32 reinicia ao abrir a porta | Linha DTR | Esperado | ✅ Aguardar 2 s |
| ESP32 reinicia quando a pá se move | Queda de tensão | Acontece só com carga? | 🔧 Capacitor de cerca de 1000 µF nos servos; alimentação separada |
| Texto ilegível | Velocidade errada | — | ✅ 115200 baud |
| `watchdog` em `falhas` | Nenhum comando nos últimos 200 ms | O agente está rodando? | ✅ Normal com o agente parado. Com ele ativo, verificar a serial |
| Falha ao gravar | Porta ocupada; boot | `Connecting...` sem fim | ✅ Parar o agente, segurar BOOT e usar 115200 |
| Um encoder não conta | Mau contato | Girar a roda com o `monitor_passivo.py` | ✅ Refazer o encaixe na protoboard |
| Motores não giram | EEP sem tensão; sem fonte; sem terra comum | Medir EEP e VCC | ✅ Ligar EEP ao VCC; conferir a chave geral e o GND |
| Robô gira ao contrário | Lados trocados no firmware V3 | [7.10](07-firmware-esp32.md#710-versões-do-firmware) | ✅ Usar teclado ou botões do painel, que compensam. O gamepad não compensa |

## 18.4 USB, alimentação e interferência

| Sintoma | Possíveis causas | Diagnóstico | Correção |
|---|---|---|---|
| ESP32 e câmera somem juntos | Reset do hub USB do Pi 3B | `dmesg \| grep -i "usb\|reset"` | 🔧 Reiniciar o serviço; depois tratar alimentação e cabos |
| Só a câmera some | Cabo; câmera em uso por outro programa | `v4l2-ctl --list-devices`; `sudo fuser -v /dev/video0` | ✅ Parar o outro programa: câmera e serial aceitam um processo por vez |
| Pi reinicia ou mostra subtensão | Regulador insuficiente; cabo fino; pico dos motores | `vcgencmd get_throttled` (diferente de `0x0`) | 🔧 Regulador dedicado de 5,1 V com folga; cabo curto |
| Falhas só com os motores ligados | Interferência eletromagnética ou queda de tensão | Alimentar o Pi por fonte separada: se a falha sumir, é alimentação; se continuar, suspeitar de interferência | 🔧 Afastar e trançar cabos de motor; ferrites; terra em estrela |
| Motores fracos ou param sob carga | Proteção da DRV8833; bateria baixa | Medir a tensão sob carga | 🔧 Reduzir a velocidade e não forçar contra paredes |
| LM2596 muito quente | Corrente alta; pouca ventilação | Medir corrente e tensão de saída | 🔧 Dividir a carga; usar regulador maior |
| Nada liga | Chave geral; conector; polaridade | Medir a tensão após a chave | 🔧 **Desconectar a bateria antes de investigar.** Cores invertidas: [5.7.3](05-projeto-eletrico.md#573-polaridade-do-conector-da-bateria) |
| Bateria em 0% no painel | Não há divisor no GPIO 34 | — | ✅ Ignorar o valor e medir com multímetro |

## 18.5 Vídeo

| Sintoma | Possíveis causas | Diagnóstico | Correção |
|---|---|---|---|
| `video=None` | Destino não configurado | Ler `rover/rover03/gs/video` | ✅ Publicar o destino ([14.9](14-manual-de-operacao.md#149-configuração-do-destino-de-vídeo)) |
| Destino definido, mas sem imagem | IP antigo do notebook; firewall; `--video` ausente | `sudo tcpdump -ni en0 udp port 5000` | ✅ Atualizar o IP; liberar UDP 5000; iniciar com `--video` |
| RTSP responde `404 Not Found` | MediaMTX ativo, mas sem ninguém publicando em `pov` | `curl -s http://127.0.0.1:9997/v3/paths/list` | ✅ Fazer o vídeo do robô chegar; conferir o caminho `/pov` |
| RTSP responde `Connection refused` | MediaMTX parado; porta errada | `lsof -nP -iTCP:8555 -sTCP:LISTEN` | ✅ Iniciar a station com `--video`. A porta é **8555**, não 8554 |
| `Address already in use` | Outra station ou outro MediaMTX aberto | `lsof -nP -iTCP:8080 -sTCP:LISTEN`; `lsof -nP -iUDP:5000` | ✅ Encerrar com Ctrl+C a instância antiga ou usar `--port` para o painel |
| Vídeo travando | Wi-Fi; CPU do Pi | `top` no Pi | 🔧 `VIDEO_FPS=10` |
| Câmera da arena em "Fonte indisponível" | `arena_url` ausente no arquivo usado | `curl -s http://127.0.0.1:8080/api/status \| python3 -m json.tool \| grep arena_url` | ✅ Iniciar com `--config config/gs.local.json` e conferir a URL |
| Arena configurada, mas em branco | Notebook em outra rede; câmera inativa; página bloqueada em quadro | **Abrir em nova aba** | 🔧 Se abrir na nova aba, o bloqueio é do quadro. Se não, é rede ou servidor |

No macOS, a porta 5000 também é usada pelo Receptor AirPlay, mas em TCP. O vídeo usa UDP.

### WHIP: leia o estado ao lado do botão

| Estado | Significado | Ação |
|---|---|---|
| Botão desabilitado | POV ainda sem vídeo | Resolver o vídeo local primeiro |
| Desativada | Retransmissão não iniciada | Clicar em **Ativar WHIP** |
| Aguardando sinalização | Ainda sem resposta do servidor | Aguardar alguns segundos |
| Falha de sinalização WHIP | Servidor inacessível | `nc -vz 192.168.50.3 8889` |
| Resposta WHIP 401 ou 403 | Credencial recusada | Conferir `WHIP_AUTH` e `WHIP_PASSWORD`; recarregar o `.env` |
| Resposta WHIP 404 | Caminho inexistente | Confirmar `/rover/rover03/whip` com a organização |
| SDP aceito pelo servidor, sem conectar | Mídia UDP 8189 bloqueada | Firewall do notebook; outra rede; IP anunciado pelo servidor |
| WebRTC conectado | Publicando | Conferir no painel oficial |

O WHIP **não funcionou na competição**, e nenhuma dessas correções foi comprovada naquela rede.

## 18.6 Painel da ground station

| Sintoma | Possíveis causas | Diagnóstico | Correção |
|---|---|---|---|
| Erro de JSON (`Unexpected end of JSON input`) | A station respondeu 403 ou 404 sem corpo, e o painel tenta ler JSON | Aba aberta antes de reiniciar a station? Endereço diferente de `127.0.0.1`? | ✅ Recarregar a página e usar `http://127.0.0.1:<porta>` |
| Página não abre | Station parada; porta diferente | Conferir a porta: 8080 ou 8081 com o `gs.lab.json` | ✅ Abrir a porta certa |
| Setas não funcionam | Janela sem foco; robô offline; modo autônomo | Indicador no topo | ✅ Clicar na página e conferir o modo |
| Botão **Manual** desabilitado | Estado `NAVEGACAO` | — | ✅ Esperado; não impede a teleoperação |
| A pá não chega ao ângulo pedido | Limite do firmware | — | ✅ Máximo de 90° (inferior) e 45° (superior) |

## 18.7 Python

| Sintoma | Possíveis causas | Correção |
|---|---|---|
| `ModuleNotFoundError: paho` | Python fora do ambiente virtual | ✅ `.venv/bin/python` com caminho completo |
| `externally-managed-environment` | `pip` do sistema | ✅ `pip` do ambiente virtual |
| `pio: command not found` | PlatformIO fora do PATH | ✅ Usar o caminho completo do `pio` |
| Compilação falha com `No space left on device` | Pouco espaço: o framework ocupa vários GB | ✅ Liberar cerca de 5 GB e repetir |
