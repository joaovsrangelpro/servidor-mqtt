# YOLO na ground station (`yolo_gs.py`)

Estado em 10/12/2026. O `yolo_gs.py` roda no MacBook, separado da station e do Raspberry Pi. Ele lê o RTSP local do MediaMTX (`rtsp://127.0.0.1:8555/pov`), detecta os artefatos e publica **uma** `rover/rover03/detection` por artefato. Não abre a câmera do robô, não envia comandos e não publica `state`, `mode`, `status` nem `gs/video`.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `yolo_gs.py` | Inferência, associação à AprilTag, decisão e publicação MQTT |
| `config/yolo_classes.json` | Mapeamento classe do modelo → artefato do contrato e limiares da decisão. Pode ser editado sem mexer no código |
| `models/rover03_yolo11s_best.pt` | Pesos do YOLO11s treinado em 20/10. Cópia idêntica (SHA-256 `fd01ef89…5889`) de `Deveres de casa/ENG4061_modelo_best.pt`. Incluído no repositório em 12/12 |
| `requirements-yolo-gs.txt` | Versões validadas do ambiente `.venv-vision` (Python 3.11) |
| `tools/preparar_dataset.py` | Gera uma cópia corrigida do dataset v1, com 30 classes na ordem do modelo. O zip original fica intacto |
| `tools/validar_yolo.py` | Valida o mesmo pipeline do `yolo_gs.py` em quadros 640×480 do dataset |
| `tests/test_yolo_gs.py` | 11 testes da lógica de decisão. Não usam rede nem o modelo |
| `.build/yolo_gs_publicados.json` | Registro do modo oficial com os artefatos já publicados. É ele que impede repetir a publicação depois de reiniciar o script |

## Ambiente

O `.venv-local` usa Python 3.14 e continua sendo o ambiente da station. A visão usa um ambiente separado, o `.venv-vision`, com Python 3.11 do Homebrew, torch 2.15, ultralytics 8.4.233 e MPS ativo no M4. Para recriá-lo:

```bash
/opt/homebrew/bin/python3.11 -m venv .venv-vision
.venv-vision/bin/python -m pip install -r requirements-yolo-gs.txt
```

Chame sempre `.venv-vision/bin/python` pelo caminho completo, porque o alias global `python` ignora o venv.

## Comandos de inicialização

Rode na pasta `Servidor MQTT`, num terminal próprio, com a station, o MediaMTX e o túnel já no ar. Os terminais deles não precisam ser tocados.

**Bancada, modo teste.** Lê o vídeo e o broker do Pi pelo túnel e **nunca publica**:

```bash
env -u MQTT_PASSWORD MQTT_HOST=127.0.0.1 MQTT_PORT=18883 MQTT_TRANSPORT=tcp \
  .venv-vision/bin/python yolo_gs.py
open http://127.0.0.1:8095/        # vídeo anotado (caixas, classe, confiança, tag)
```

**Prova, modo oficial.** Usa as credenciais do `.env` da arena, carregadas sem eco:

```bash
set -a; . ./.env; set +a
.venv-vision/bin/python yolo_gs.py --modo oficial
```

Opções úteis:

| Opção | Efeito |
|---|---|
| `--rtsp URL` | Outro endereço RTSP. Também aceita a variável `YOLO_RTSP` |
| `--modelo ARQ.pt` | Outro peso. Também aceita a variável `YOLO_MODEL` |
| `--conf 0.4` | Muda a confiança mínima por quadro, que por padrão é `conf_quadro_min` do mapa |
| `--janela` | Abre também uma janela OpenCV. A tecla `q` encerra |
| `--preview-port 0` | Desliga o MJPEG em `127.0.0.1:8095` |
| `--sem-mqtt` | Só vídeo e inferência |
| `--device cpu` | Força a CPU, caso o MPS falhe |
| `--esquecer` | Apaga o registro de publicados. Use **só** para repetir um ensaio de bancada |

`/status.json` na porta do preview devolve fps, latência, conexão RTSP e MQTT, estado e detecções atuais.

## Como a publicação é decidida

1. O script assina `rover/rover03/status`, `state`, `mission` e `mode`, além de `arena/state`. Ele só lê esses tópicos.
2. Quando `state` vira `ARTEFATO_ENCONTRADO` com o rover `online`, abre-se um episódio. A tag do episódio é a que acabou de virar `ENCONTRADA` no `mission`, que o agente publica antes do `state`. O episódio continua durante `COLETA`. Se o estado sair de `ARTEFATO_ENCONTRADO` e `COLETA` sem decisão, nada é publicado.
3. Em cada quadro, o script escolhe o objeto diante do robô entre **todas** as classes, mapeadas ou não:
   - se a tag do episódio aparece na imagem (tag25h9, detectada na própria GS), vale o objeto que contém a tag ou o mais próximo dela;
   - senão, vale o maior objeto.

   Assim, um cilindro ao fundo nunca toma o lugar do objeto que está na frente. Se o objeto da frente for uma **rocha** (`dado_*`), nada é publicado e o episódio continua esperando um artefato.
4. A publicação só sai se, numa janela de 1,5 s, houver pelo menos 8 quadros com o alvo, se a mesma classe responder por pelo menos 70 % desses quadros e se a confiança média for de pelo menos 0,55. A classe vencedora também precisa ter artefato e `confirmado: true` no mapa (rocha nunca publica).
5. A publicação vai em `{"ts","artifact","conf","tag"}`, com QoS 1 e sem retain. O payload é validado pelo mesmo `rover/contract.py` da station. Depois da publicação, a chave `broker|rodada|tag` vai para o registro e **nunca** é publicada de novo, nem se o script reiniciar. Sem a tag, a chave usa o `ts` do estado.
6. Se o manifesto da arena marcar a tag como removida, nada é publicado.

A station existente já assina `detection` e mostra cada publicação na lista **Detecções** do painel, com artefato, confiança e tag. As caixas ficam no preview MJPEG.

## Mapeamento para o contrato

Mapeamento **definitivo, confirmado oficialmente em 10/12/2026**, nas 5 cores de cada família (azul, branco, cinza, preto, vermelho):

| Família do modelo | Forma | Artefato | Publica? |
|---|---|---|---|
| `cilindro_*` | Cilindro com base alargada | `cilindro` | sim |
| `haste_*` | Ampulheta | `hiperboloide` | sim |
| `anel_*` | Aro sobre base curta | `argola_pequena` | sim |
| `anel_com_haste_*` | Aro sobre haste | `argola_grande` | sim |
| `anel_central_*` | Barra plana com furo central | `exotico` | sim |
| `dado_*` | Icosaedro | **rocha** | **nunca** |

São 25 classes publicáveis e 5 de rocha. O contrato não tem rocha: `detection.artifact` só aceita os cinco artefatos e nenhuma regra fala de rochas, então a rocha é só reconhecida (preview em marrom com o rótulo `rocha`, campo `deteccoes` do `/status.json`, log). No JSON, a rocha é `{"artefato": null, "rocha": true, "confirmado": true}`; o carregamento recusa rocha com artefato preenchido.

A cor não vai no payload, porque o contrato só tem `artifact`; ela aparece no nome da classe no log, no preview e no registro local. Catálogo visual: `docs/equivalencia_yolo/index.html`.

## Relatório de testes

### Testes reais (hardware e serviços em execução)

| # | Teste | Resultado |
|---|---|---|
| 1 | Carregamento do modelo | OK. YOLO11s, 30 classes, 9,4 M de parâmetros, em MPS (Apple M4) |
| 3 | Inferência no RTSP real `rtsp://127.0.0.1:8555/pov` (H.264 Baseline 640×480, vindo do Pi) | OK por 40 s. Não havia artefato à vista e não houve falso positivo na bancada (pessoas, cabos, monitor) |
| 4 | FPS e latência no MacBook | O vídeo chega a 15 fps e a inferência acompanha (15 fps). A latência do quadro recebido até o resultado é de 32 a 35 ms. O processo usa cerca de 28 % de CPU e 680 MB de RAM. A capacidade é de cerca de 19 ms por quadro (cerca de 50 fps) |
| 5 | Tópicos MQTT reais | Leitura dos retidos do broker do Pi: `status`, `mode`, `state` e `mission` no formato do contrato. O `yolo_gs` leu `state=IDLE`. Nada foi publicado no broker do Pi |
| — | Integridade | Station (8081), MediaMTX (8555) e túnel SSH (18883) ficaram intactos durante todos os testes |

### Testes com dados do dataset (offline, MPS)

| Medida | Teste (56 imagens, 92 objetos) | Validação (111 imagens, 205 objetos) |
|---|---|---|
| mAP50 / mAP50-95 (Ultralytics, 640×640) | **0,835** / 0,650. MPS e CPU dão resultados idênticos | 0,885 (valor do notebook) |
| Objetos detectados (IoU ≥ 0,5, quadro 640×480) | 95,7 % | 94,6 % |
| Classe exata | 82,6 % | 88,3 % |
| Família correta | 89,1 % | 90,2 % |
| Cilindros recuperados como `cilindro` | 12 de 15 | 16 de 21 |
| Caixas publicáveis erradas | 1 de 13 (`anel_branco` vista como `cilindro_branco`) | 1 de 17 (o mesmo caso) |

O split de teste da v1 é idêntico ao da v2 usada no treino (56 de 56 arquivos), então não há vazamento. O MPS faz a inferência em 9,8 ms por imagem, contra 75 ms na CPU. O dataset foi exportado com "Resize 640x640 (Stretch)", e o script reproduz esse esticamento a partir do quadro 640×480. Com e sem esticamento, as métricas ficaram praticamente iguais.

### Testes simulados

Foram feitos num broker Mosquitto isolado em `127.0.0.1:18884` e num MediaMTX temporário em `18554`, com um vídeo de cilindros reais do dataset em loop. Também rodou uma segunda instância da station em `8083`.

| # | Teste | Resultado |
|---|---|---|
| 2 | Inferência em fluxo RTSP com imagens do dataset | Cilindros detectados a 15 fps, com confiança de 0,8 a 0,9 |
| 6 | Associação à AprilTag | A tag vem do `mission` (tag 4, depois tag 6) e vai no payload. A tag25h9 sintética colada sobre o cilindro foi detectada e associada à caixa certa |
| 7 | Prevenção de duplicatas | Tag 4: uma publicação. `COLETA`, `BUSCA` e de novo `ARTEFATO_ENCONTRADO` com a tag 4: bloqueado. Tag 6: uma publicação. Reiniciar o script com o estado retido: bloqueado. O assinante recebeu exatamente 2 mensagens |
| 8 | Exibição na ground station | A station em 8083 listou as duas detecções (`cilindro`, 0,848, tag 4, e `cilindro`, 0,82, tag 6) |
| 9 | Reconexão do vídeo | Queda do publicador e queda do servidor RTSP: o script reconectou nos dois casos, sem reiniciar. Depois do ensaio, o teto de espera entre tentativas caiu de 5 s para 2 s |
| — | Modo teste | Decidiu e registrou `[TESTE] publicaria ...`, sem nenhuma mensagem no broker |
| — | Testes unitários | `tests/test_yolo_gs.py`: 14 de 14 (inclui o mapeamento definitivo das 30 classes, uma publicação por família e rocha nunca publicada). A suíte inteira (`scripts/test.sh`) passou: 75 testes, com 6 pulados, que já eram opcionais |

### Pendente

- **Ensaio com um artefato físico na frente do robô**, pelo RTSP real, e com o agente entrando de fato em `ARTEFATO_ENCONTRADO`. O fluxo foi validado só com estados simulados.
- **Publicação no broker oficial da arena** (`--modo oficial` com o `.env`). Ainda não foi feita.
- **Reconhecimento no laboratório** (objetos brancos, argola pequena × grande, falsos positivos de `anel_com_haste_preto`): ver `docs/YOLO_MELHORIAS.md`.
- **Envio do vídeo na arena.** O `yolo_gs.py` antigo publicava `gs/video`; este não publica, para não redirecionar o vídeo sem querer. Na arena, defina `GS_HOST` no `rover.env` do Pi ou publique uma única vez (retido) `rover/rover03/gs/video` `{"host":"IP_DO_MAC","port":5000}`.
- **Latência ponta a ponta.** Câmera → Pi → UDP → MediaMTX → RTSP não foi medida. Os 35 ms acima cobrem só a etapa do MacBook.
