# 11. Visão computacional

Anterior: [10. Comunicação MQTT](10-comunicacao-mqtt.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [12. Navegação autônoma](12-navegacao-autonoma.md)

O projeto tem **dois sistemas de visão independentes**:

| | AprilTags | YOLO |
|---|---|---|
| Finalidade | Localizar e aproximar-se do alvo (distância e ângulo) | Identificar o tipo do artefato e publicar `detection` |
| Onde roda | Raspberry Pi (`robo_agente.py`) | Notebook da ground station (`yolo_gs.py`) |
| Entrada | Câmera USB, 640×480, calibrada | RTSP local do MediaMTX (`rtsp://127.0.0.1:8555/pov`) |
| Saída | `tx`, `tz`, id da tag → controle autônomo, `mission` | `rover/rover03/detection` (uma por artefato) |
| Uso na competição | **Não usado** (operação manual) | **Não usado** |
| Validação | Bancada: detecção, distância conferida com trena, seguidor com rodas no ar | Dataset (offline), vídeo real sem peças e peças brancas reais em bancada; fluxo MQTT em broker isolado |

Segundo o contrato, as AprilTags só orientam o robô e não valem pontos; quem pontua "Detectou" é o juiz, a partir das mensagens `detection`.

## 11.1 Calibração da câmera

| Item | Valor |
|---|---|
| Procedimento | `calibrar_camera.py` no notebook, com a câmera do robô ligada a ele (o OpenCV do Pi é *headless*) |
| Padrão | Tabuleiro de xadrez com quadrados de 25 mm |
| Resolução | 640×480 (a calibração só vale nessa resolução) |
| Resultado | `calibracao.npz` com `K`, `dist`, `largura`, `altura` |
| Erro médio de reprojeção | **0,363 px** |

Parâmetros intrínsecos:

$$
K = \begin{bmatrix} f_x & 0 & c_x \\ 0 & f_y & c_y \\ 0 & 0 & 1 \end{bmatrix}
  = \begin{bmatrix} 820{,}09 & 0 & 339{,}27 \\ 0 & 824{,}42 & 262{,}83 \\ 0 & 0 & 1 \end{bmatrix}\ \text{px}
$$

Os coeficientes de distorção (`dist`) estão no arquivo `calibracao.npz`, que ficou no Pi e não está disponível. Para reproduzir o sistema, refaça a calibração. O campo de visão horizontal implícito é $2\arctan(320/820{,}09) \approx 42{,}6^\circ$ [estimativa a partir de K].

## 11.2 Detecção de AprilTags, distância e pose

| Parâmetro | Valor | Observação |
|---|---|---|
| Biblioteca | `pupil_apriltags` | — |
| Família | **tag25h9** | O código começou com tag36h11 e não detectava as tags disponíveis |
| Tamanho | **0,042 m** (lado do quadrado preto) | Com 0,025 m, as distâncias saíam com 64% do valor real |
| `quad_decimate` | 2,0 | Desempenho no Pi 3 |
| Pose | `estimate_tag_pose=True` com `fx, fy, cx, cy` | Retorna a translação (`tx`, `ty`, `tz`) e a rotação da tag no referencial da câmera |
| Taxa | ≈ 30 fps no Pi 3, detecção sozinha (limite da câmera) | Não medida junto com o codificador de vídeo |
| Alcance | ≈ 50 a 100 cm com a tag de 4,2 cm | — |
| Conferência com trena | `tz` fica ≈ 2 cm acima da distância até a frente da lente (centro óptico dentro da câmera); diferença constante | Medido |

Convenção: `tx > 0` com a tag à direita do centro da imagem; `tz` é a distância à frente. O ângulo de rumo usado pelo controle é $\theta = \operatorname{atan2}(t_x, t_z)$.

A mensagem "Error, more than one new minima found." é emitida pela biblioteca quando a tag está quase de frente; afeta só a estimativa de rotação, não `tx`/`tz`.

## 11.3 Dataset de artefatos

![Jogo azul de artefatos com as classes do YOLO e os nomes do contrato](equivalencia_yolo/img/cena_azul.jpg)

*Foto real do dataset (jogo azul) anotada com o nome do artefato no contrato (destaque) e a classe do YOLO (embaixo). Ao fundo, uma AprilTag tag25h9.*

![Barras planas com furo central (artefato exótico) em quatro cores](equivalencia_yolo/img/cena_anel_central.jpg)

*Foto real do dataset: barras planas com furo central, classe `anel_central_*`, mapeada para o artefato `exotico` (categoria da peça coletada na prova).*

| Item | Valor |
|---|---|
| Aquisição | Webcam, script `capturar_dataset.py` (fotos `foto_*.jpg`, 13/10/2026) e fotos `WIN_*` (01/10 e 07/10/2026) |
| Anotação | Roboflow, projeto "ENG4061 - Object Detection", exportado em formato YOLOv11 em 19/10/2026 |
| Pré-processamento | Auto-orientação e redimensionamento para 640×640 por esticamento (*Stretch*); sem *augmentation* na exportação |
| Imagens | 606 (treino 439, validação 111, teste 56) |
| Anotações | 1.313 (treino 1.016, validação 205, teste 92) |
| Classes | 30 = 6 formas × 5 cores (azul, branco, cinza, preto, vermelho) |

O arquivo do dataset (`ENG4061 - Object Detection.v1i.yolov11.zip`, 16 MB) fica fora do Git.

### Mapeamento classe → artefato do contrato

Mapeamento definitivo de 10/12/2026 em [`config/yolo_classes.json`](../config/yolo_classes.json) (catálogo visual em [`equivalencia_yolo/index.html`](equivalencia_yolo/index.html)):

| Família do modelo | Forma | Artefato | Publica? |
|---|---|---|---|
| `cilindro_*` | Cilindro com base alargada | `cilindro` | Sim |
| `haste_*` | Ampulheta | `hiperboloide` | Sim |
| `anel_*` | Aro sobre base curta | `argola_pequena` | Sim |
| `anel_com_haste_*` | Aro sobre haste | `argola_grande` | Sim |
| `anel_central_*` | Barra plana com furo central | `exotico` | Sim |
| `dado_*` | Icosaedro | Rocha | **Nunca** (o contrato não tem rocha) |

O arquivo `Equivalência YOLO e contrato.pdf` (não versionado) é uma exportação de uma versão **anterior** desse catálogo, em que as equivalências das argolas e do exótico ainda eram "a confirmar". Vale o `config/yolo_classes.json`.

## 11.4 Treinamento e modelos

Treinamento original (notebook da disciplina, Ultralytics):

```bash
yolo task=detect mode=train model=yolo11s.pt data=<dataset>/data.yaml epochs=100 imgsz=640 patience=20 plots=True
```

Estão no repositório os dois modelos usados na documentação: o original e o `ft_lab` ([`models/`](../models/README.md)). Os demais são experimentos intermediários e ficaram fora.

| Modelo | Arquivo | Origem |
|---|---|---|
| Original | `models/rover03_yolo11s_best.pt` (19 MB) | YOLO11s treinado em 20/10/2026 (padrão do `yolo_gs.py`) |
| `ft_auditado` | `models/rover03_yolo11s_ft_auditado.pt` | Ajuste fino com rótulos corrigidos (AdamW 5e-4) |
| `ft_suave` | `models/rover03_yolo11s_ft_suave.pt` | Ajuste fino com *backbone* congelado (SGD 1e-3) |
| `ft_lab` | `models/rover03_yolo11s_ft_lab.pt` | Rótulos corrigidos + 85 quadros reais da câmera do robô |
| `ft_lab_piloto` | `models/rover03_yolo11s_ft_lab_piloto.pt` | Época 7 de um treino interrompido do `ft_lab` (subtreinado) |

### Refinamento (10/12/2026)

Resumo de [YOLO_MELHORIAS.md](YOLO_MELHORIAS.md):

1. **Auditoria de rótulos:** 61 caixas corrigidas ([`config/correcoes_rotulos.json`](../config/correcoes_rotulos.json)), 6 delas no conjunto de teste. Exemplos: 30 barras com furo pretas rotuladas como `anel_com_haste_preto`; 18 ampulhetas rotuladas como cilindro.
2. **Diagnóstico na câmera real:** na mesa branca do laboratório, 8,5% dos pixels estouram; peças brancas perdem textura. O modelo original classificou a argola pequena branca como argola grande em 98% dos quadros e a ampulheta branca como argola grande em 95%.
3. **Pré-processamento** (CLAHE, gama, *letterbox*, `imgsz` 512/800, limiares): nenhuma variante corrigiu o erro nas peças brancas; nenhuma foi adotada.
4. **Ajuste fino** com quadros reais (`ft_lab`): resolveu a ampulheta branca da cena de teste real.

## 11.5 Métricas disponíveis

Todos os números vêm dos relatórios [YOLO_GS.md](YOLO_GS.md) e [YOLO_MELHORIAS.md](YOLO_MELHORIAS.md); nenhuma métrica nova foi calculada nesta auditoria.

**Conjunto de teste do dataset (56 imagens, 92 objetos, rótulos auditados):**

| | Original | `ft_auditado` | `ft_suave` | `ft_lab` |
|---|---|---|---|---|
| mAP50 / mAP50-95 | 0,825 / 0,653 | 0,957 / 0,715 | 0,936 / 0,710 | **0,979 / 0,782** |
| Detecção (IoU ≥ 0,5) | 95,7% | 95,7% | 93,5% | 100% |
| Forma / cor / classe exata | 88,0 / 89,1 / 81,5% | 94,6 / 93,5 / 92,4% | 91,3 / 87,0 / 84,8% | 95,7 / 98,9 / 94,6% |

Valor histórico do notebook (rótulos não auditados): mAP50 de 0,885 na validação e 0,835 no teste para o modelo original.

**Câmera real do robô, peças brancas sobre a mesa do laboratório (4 posições físicas, 420 quadros):**

| Objeto real | Modelo original | `ft_auditado` | `ft_lab` |
|---|---|---|---|
| Argola pequena branca | `anel_com_haste_branco` em 98% | não detecta em 88% | — |
| Argola grande branca | forma certa, cor errada (cinza) em 97% | idem, 100% | — |
| Ampulheta branca (cena fora do treino) | 0% certa (95% argola grande) | 0% (91% cilindro) | **100%** |

**Vídeo real sem peças (falsos positivos):** com o modelo original, 0 quadros com detecção na cena da tag sobre a mesa branca; num painel com fendas pretas, 54 janelas que o filtro temporal aceitaria como `argola_grande`.

**Desempenho no notebook (Apple M4, MPS):** inferência acompanha 15 fps do vídeo; latência de 32–35 ms do quadro recebido ao resultado; ≈ 9,8 ms por imagem no MPS contra 75 ms na CPU.

**Teste com a câmera do robô e peças físicas (10/12/2026, vídeo "Reconhecimento Yolo 1"):** o `yolo_gs.py`, em modo `teste`, mostrou ≈ 15 fps e 33–36 ms. Resultados lidos na tela:

| Classe indicada | Confiança | Observação |
|---|---|---|
| `anel_com_haste_preto` | 0,90–0,94 | Estável |
| `cilindro_azul` | 0,31–0,86 | Muito variável; apareceu uma vez como `cilindro_vermelho` (0,45) |
| `dado_preto` | 0,29–0,64 | Abaixo do limiar de publicação (0,55) em parte do tempo |

![Detecções do YOLO na câmera do robô](assets/photos/teste-yolo.jpg)

*A tela ainda usava o mapa antigo, que relacionava `dado` a `exotico`. No mapa atual, `dado` é rocha e nunca é publicado.*

É uma única cena e não mede a taxa de acerto. Na mesma data, a página reconheceu uma AprilTag a ≈ 10–11 fps ([foto](assets/photos/teste-apriltag.jpg)).

> **Ressalvas.** (1) As fotos `WIN_*` foram tiradas em sequência e o Roboflow distribuiu fotos quase idênticas entre treino e teste: as métricas do dataset são otimistas. (2) O teste real cobre uma única cena, uma cor e 4 posições físicas. (3) **Resultados em validação ou teste não garantem o mesmo desempenho na arena**, com outra iluminação, distâncias e fundo. (4) O `ft_lab` é um piloto com a mesma mesa e o mesmo fundo do teste real.

## 11.6 Integração experimental com a ground station

O [`yolo_gs.py`](../yolo_gs.py) roda no notebook, em processo próprio, e:

1. lê `rtsp://127.0.0.1:8555/pov` (TCP, sem buffer);
2. assina `status`, `state`, `mission`, `mode` e `arena/state` (só leitura);
3. abre um episódio quando `state` vira `ARTEFATO_ENCONTRADO` com o rover online; a tag do episódio é a que acabou de virar `ENCONTRADA` em `mission`;
4. escolhe o objeto à frente: o que contém a tag do episódio (detectada também na ground station, tag25h9) ou, sem tag, o maior;
5. publica **uma** `detection` se, numa janela de 1,5 s, houver ≥ 8 quadros com o alvo, ≥ 70% da mesma classe e confiança média ≥ 0,55, e se a classe estiver confirmada no mapa (rocha nunca);
6. registra a chave `broker|rodada|tag` em `.build/yolo_gs_publicados.json` para nunca repetir, mesmo após reinício.

Modos: `teste` (padrão, nunca publica) e `oficial`. Pré-visualização MJPEG com caixas em `http://127.0.0.1:8095/` e estado em `/status.json`.

```bash
# bancada, modo teste (broker do Pi via túnel; nunca publica)
env -u MQTT_PASSWORD MQTT_HOST=127.0.0.1 MQTT_PORT=18883 MQTT_TRANSPORT=tcp .venv-vision/bin/python yolo_gs.py
# prova, modo oficial (não usado em 11/12)
set -a; . ./.env; set +a; .venv-vision/bin/python yolo_gs.py --modo oficial --modelo models/rover03_yolo11s_ft_lab.pt
```

**Validado:** carregamento do modelo, inferência sobre o RTSP real do Pi por 40 s sem falso positivo na bancada, lógica de decisão e não repetição (14 testes unitários, executados nesta auditoria), associação à tag e exibição na station em broker isolado. **Não validado:** episódio com artefato físico diante do robô e com o agente entrando de fato em `ARTEFATO_ENCONTRADO`; publicação no broker oficial; latência ponta a ponta.

**Dependência da autonomia.** O gatilho da publicação é o estado `ARTEFATO_ENCONTRADO`, que só ocorre no modo autônomo. Em operação manual, o `yolo_gs.py` não publica nenhuma detecção. Na prova houve uma aproximação autônoma, mas o YOLO não estava em uso.

## 11.7 Limitações

- Câmera com baixa saturação e estouro de brancos no laboratório; exposição da câmera USB não ajustada (`v4l2-ctl`), o que também afetaria a AprilTag.
- Teste real pequeno e sem peças coloridas; falsos positivos em cenas fora da arena (painéis com fendas, bolsas, notebooks).
- Rótulos ausentes (peças ao fundo sem caixa) não foram corrigidos, apenas rótulos errados.
- O [dataset do repositório](../ENG4061%20-%20Object%20Detection.v1i.yolov11.zip) é a versão 1 (32 classes). O modelo original foi treinado com a versão 2 (30 classes), então um novo treinamento não reproduz exatamente os mesmos pesos.
