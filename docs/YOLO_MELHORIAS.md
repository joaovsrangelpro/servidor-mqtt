# YOLO: reconhecimento nas condições reais do laboratório

Relatório de 10/12/2026. Modelo original preservado em `models/rover03_yolo11s_best.pt` (SHA-256 `fd01ef89…`).
Todos os números abaixo foram medidos fora do treino; os comandos estão no fim.

## Resumo

- **Mapeamento oficial aplicado** (`config/yolo_classes.json`): 25 classes publicam; `dado_*` é rocha, reconhecida e
  nunca publicada (o contrato não tem rocha). Testes: 14/14 do `yolo_gs`, 75 na suíte.
- **61 rótulos errados corrigidos** (`config/correcoes_rotulos.json`), inclusive 6 no teste.
- **Peças brancas na câmera real: os modelos treinados só com o dataset falham** — argola pequena branca → argola
  grande em 98 % dos quadros, ampulheta branca → argola grande em 95 %. Nenhum pré-processamento corrige (P1).
- **Melhor modelo: `models/rover03_yolo11s_ft_lab.pt`** (rótulos corrigidos + 85 quadros reais): teste mAP50 0,979 contra
  0,825 do original, forma 95,7 % contra 88,0 %, e a ampulheta branca real (fora do treino) certa em 100 % contra 0 %.
  Ressalva: o teste real é uma só cena; falta medir com mais peças, posições e cores, e os falsos positivos no vídeo vazio.
- O original continua em `models/rover03_yolo11s_best.pt` e é o padrão do `yolo_gs.py`. Para usar o novo:
  `--modelo models/rover03_yolo11s_ft_lab.pt`.

## P0 — Diagnóstico

### Distribuição (anotações de treino / total, rótulos auditados)

| família (artefato proposto) | azul | branco | cinza | preto | vermelho |
|---|---|---|---|---|---|
| `haste` (hiperboloide) | 17 / 18 | **3 / 6** | 7 / 10 | 11 / 13 | 19 / 29 |
| `anel` (argola pequena) | 26 / 32 | **7 / 14** | 9 / 17 | 14 / 18 | 27 / 34 |
| `anel_com_haste` (argola grande) | 41 / 49 | 12 / 15 | 23 / 32 | 72 / 106 | 31 / 35 |
| `cilindro` | 28 / 32 | 8 / 9 | 12 / 17 | 42 / 58 | 24 / 29 |
| `anel_central` (exótico?) | 22 / 32 | 13 / 21 | 15 / 21 | 76 / 108 | 35 / 48 |
| `dado` (exótico?) | 81 / 97 | 57 / 84 | 63 / 76 | 152 / 174 | 69 / 79 |

Antes da auditoria a situação era pior: `haste_branca` tinha **0** anotações de treino, `haste_cinza` 1 e `anel_branco` 6,
porque essas peças estavam rotuladas como cilindro. A ampulheta (hiperboloide) é a forma mais rara do dataset (77 de 1.313
anotações) e a branca é a combinação mais rara de todas.

### Erros de anotação: 61 corrigidos

Auditoria visual de todas as caixas de `anel`, `anel_com_haste`, `cilindro`, `haste` e `anel_central`, nas 5 cores, com o
modelo apontando discordâncias. A lista está em `config/correcoes_rotulos.json` (arquivo, linha, classe antiga, nova, motivo).

| erro | caixas | onde |
|---|---|---|
| barra com furo preta rotulada `anel_com_haste_preto` (série `foto_0196`–`foto_0251`) | 30 | 22 treino, 5 valid, 3 teste |
| ampulheta rotulada cilindro (cinza 8, preta 4, branca 4, azul 2) | 18 | sessão `WIN_20261007_13_31`–`13_32` |
| dado preto rotulado `cilindro_preto` | 7 | treino |
| argola pequena rotulada cilindro (branca 2, cinza 1) | 3 | inclui `WIN_20261007_13_33_58` |
| argola com haste rotulada barra com furo (preta, cinza) | 2 | valid |
| argola com haste **branca** rotulada preta | 1 | treino |

Os três erros apontados na rodada anterior estão incluídos. **O split de teste também tinha 6 erros**, então as métricas
antigas (mAP50 0,835 no teste) foram medidas contra rótulos errados; abaixo, tudo é medido nos rótulos auditados.

### Contraste e exposição

| fonte | L* médio | contraste (p95−p5) | saturação | pixels estourados (L* ≥ 235) |
|---|---|---|---|---|
| fotos `WIN_20261001` | 143 | 172 | 61 | 0,3 % |
| fotos `WIN_20261007` | 162 | 114 | 54 | 0,0 % |
| fotos `foto_*` | 144 | 199 | 59 | 2,5 % |
| **câmera do robô no laboratório** | 158 | 154 | **45** | **8,5 %** |

No dataset, as peças brancas ficam **mais claras** que o entorno (L* 183 contra 160). Na câmera do robô, a mesa e as
paredes brancas estouram: uma peça branca sobre a mesa vira branco sem textura, e nenhum pré-processamento recupera o que
foi cortado no sensor. A saturação menor também enfraquece a cor.

### Argola pequena × argola grande

- **No dataset não há confusão**: 0 trocas entre `anel` e `anel_com_haste` em valid+teste, em nenhuma das 5 cores.
  A confusão observada no laboratório vem da diferença de condições, não de um erro sistemático do dataset.
- A proporção da caixa separa bem as duas peças em média (altura/largura: `anel` 1,21, `anel_com_haste` 1,83), mas
  sozinha erra 10–12 % (limiar 1,4: 87,5 % das pequenas abaixo, 90,3 % das grandes acima).
- **O modelo decide pelo aro, quase sem olhar a haste ou a base** (`tools/teste_base_apagada.py`): pintando a parte de
  baixo da caixa com a cor do fundo,
  - argola pequena com 35 % de baixo apagado: continua `anel` em 97 % dos casos;
  - argola grande com **50 %** de baixo apagado (sem haste nenhuma): continua `anel_com_haste` em 77 % dos casos.

  O aro da argola pequena é mais grosso e tem o furo menor; é isso que o modelo usa. Com a peça branca estourada e
  desfocada, essa diferença de espessura e sombreado some, e sobra pouco para separar as duas. A hipótese de que "a base
  some na mesa e a pequena vira grande" **não se confirmou** no dataset.
- Resolução e distância: as caixas de `anel_branco` no dataset têm área mediana de 3,4 % do quadro (peça longe) contra
  15 % de `anel_com_haste_branco`; o modelo viu poucas argolas pequenas brancas de perto.

### Métricas do modelo original (rótulos auditados, quadro 640×480)

valid+teste, por objeto anotado: detecção 94,9 %, forma (família) 88,9 %, cor 91,6 %, classe exata 85,5 %.

| família | objetos | detectado | forma certa |
|---|---|---|---|
| `anel_com_haste` | 58 | 100 % | 98,3 % |
| `dado` | 88 | 97,7 % | 97,7 % |
| `anel_central` | 69 | 97,1 % | 87,0 % (7 viram `anel_com_haste`) |
| `cilindro` | 31 | 93,5 % | 87,1 % |
| `anel` | 32 | 90,6 % | 84,4 % |
| **`haste`** | 19 | **68,4 %** | **36,8 %** (5 viram `anel_com_haste`) |

O ponto mais fraco é a ampulheta (hiperboloide), que já está liberada para publicação.

### Falsos positivos no vídeo real do laboratório

Gravação do stream do robô **sem nenhuma peça** (20 min, 4 segmentos em `.build/capturas-lab/video-vazio/`: a cena da
tag na mesa branca e, depois que a câmera foi movida, um painel com fendas pretas e um cabo vermelho; há quadros com
macroblocos corrompidos do H.264).

Quadros analisados a 7,5/s. "Aceitaria" = janelas em que o filtro temporal do `yolo_gs.py` (8 quadros em 1,5 s, 70 %
de consistência, confiança média 0,55) aprovaria um objeto que não existe.

| modelo | cena da tag (mesa branca, 4.473 quadros) | painel com fendas (4.483 quadros) | filtro aceitaria (publicáveis) | filtro aceitaria (rocha) |
|---|---|---|---|---|
| original | **0** quadros com detecção | 2.853 (fendas pretas = `anel_com_haste_preto`) | **54** `argola_grande` | 0 |
| `ft_auditado` | 66 (1,5 %): `cilindro_branco` na borda do cartão em quadros corrompidos, `anel_central_branco` num papel; nunca mais de 2 seguidos | 2.852 | 2 | 177 (`dado`, nunca publicado) |
| `ft_suave` | 600 (13 %) | 3.226 | 0 | 0 |

Na cena parecida com a arena, os erros dos modelos ajustados são de quadro isolado, e o filtro temporal os segura.

### Peças brancas reais sobre a mesa branca (o problema relatado)

A gravação contínua pegou, às 15:59–16:04, três peças brancas na mesa do laboratório: ampulheta, argola com haste e
argola pequena (cena A, 343 quadros) e a ampulheta sozinha em outra posição (cena C, 77 quadros). As peças ficam paradas,
então cada cena recebeu caixas fixas, conferidas a olho; os quadros corrompidos ou com mão foram descartados
(`.build/capturas-lab/real_brancas`). São **4 posições físicas**: os 420 quadros medem consistência, não variedade.

`tools/matriz_real.py`, o que o modelo diz para cada objeto (IoU ≥ 0,5):

| objeto real | modelo original | `ft_auditado` |
|---|---|---|
| argola pequena branca (343) | `anel_com_haste_branco` **98 %** | não detecta 88 %, `anel_com_haste_branco` 11 % |
| argola grande branca (343) | `anel_com_haste_cinza` 97 % (forma certa, cor errada) | `anel_com_haste_cinza` 100 % |
| ampulheta branca (420) | `anel_com_haste_branco` **95 %** | `anel_com_haste_branco` 83 %, `cilindro_branco` 17 % |

- **A troca argola pequena → grande relatada se confirma e é sistemática** (98 %); o filtro temporal não ajuda, porque o
  erro é estável.
- A ampulheta branca também vira argola grande. Com o mapeamento oficial, **as duas seriam publicadas como
  `argola_grande`**.
- A argola grande branca é vista como **cinza**: a cor da peça branca sai errada nesta câmera (saturação baixa, sombra
  cinza no aro).
- Nas outras cores não houve gravação com peças; não dá para dizer se a troca acontece nelas na câmera real. No dataset
  não acontece em nenhuma cor.

## P1 — Ajustes sem retreinamento

`tools/avaliar_variantes.py`, modelo original, valid+teste auditados (297 objetos), quadro 640×480. Nenhuma
transformação foi habilitada: nenhuma melhorou de forma clara, e as de contraste **pioram** as peças brancas.

| variante | detecção | forma | cor | branco detectado | branco forma | argola trocada | ms |
|---|---|---|---|---|---|---|---|
| **base** (esticar 640×640, conf 0,25) | 94,9 % | 88,9 % | 91,6 % | 93,9 % | 87,8 % | 0/87 | 19 |
| letterbox (sem esticar) | 94,9 % | 88,2 % | 90,9 % | 89,8 % | 85,7 % | 0/85 | 15 |
| imgsz 512 | 96,6 % | 90,2 % | 92,6 % | 93,9 % | 89,8 % | 0/87 | 14 |
| imgsz 800 | 95,3 % | 88,2 % | 90,6 % | 95,9 % | 87,8 % | 0/86 | 34 |
| conf 0,15 | 96,0 % | 88,6 % | 91,9 % | 95,9 % | 87,8 % | 0/87 | 20 |
| conf 0,40 | 94,9 % | 88,9 % | 91,6 % | 93,9 % | 87,8 % | 0/87 | 19 |
| CLAHE 2 | 96,0 % | 88,9 % | 91,6 % | 89,8 % | 83,7 % | 0/86 | 22 |
| CLAHE 4 | 91,2 % | 84,8 % | 87,2 % | 77,6 % | 69,4 % | 0/83 | 22 |
| gama 1,5 (escurece) | 93,9 % | 88,9 % | 89,6 % | 93,9 % | 87,8 % | 0/87 | 20 |
| gama 0,7 (clareia) | 94,6 % | 88,6 % | 90,9 % | 91,8 % | 85,7 % | 0/87 | 21 |
| autolevel | 90,2 % | 83,8 % | 80,1 % | 63,3 % | 59,2 % | 1/82 | 25 |

- `imgsz 512` ganha 1,3 ponto em forma, dentro do ruído de 297 objetos; não foi adotado sem confirmação nas capturas reais.
- O limiar por quadro (0,35) e o filtro temporal ficaram como estavam. O filtro **não** protege contra erro sistemático:
  no vídeo vazio, o modelo original produziu sequências de até 88 quadros seguidos da mesma classe falsa, que passam
  nos critérios de 8 quadros, 70 % de consistência e confiança média 0,55. A correção tem de vir do modelo.

**Nos quadros reais das peças brancas** (`--dataset .build/capturas-lab/real_brancas --splits test`, 1.106 objetos),
nenhuma variante corrige a forma, em nenhum dos três modelos:

| variante (modelo original) | detecção | forma certa | cor certa | argola pequena trocada | ampulheta certa |
|---|---|---|---|---|---|
| base | 96,7 % | 30,0 % | 66,6 % | 336 de 343 | 0 % |
| letterbox | 62,6 % | 30,0 % | 32,5 % | 22 (quase não detecta) | 0 % |
| imgsz 512 / 800 | 66,1 / 92,0 % | 30,6 / 29,9 % | 33,5 / 62,0 % | 326 / 277 | 0 % |
| conf 0,15 / 0,40 | 98,1 / 87,8 % | 30,0 / 30,0 % | 68,1 / 57,8 % | 338 / 324 | 0 % |
| CLAHE 2 / 4 | 84,2 / 58,0 % | 30,0 / 30,2 % | 54,1 / 26,7 % | 235 / 28 | 0 % |
| gama 1,5 / 0,7 | 93,5 / 96,0 % | 29,9 / 30,1 % | 63,6 / 66,0 % | 332 / 326 | 0 % |
| autolevel | 86,6 % | 30,0 % | 56,4 % | 321 | 0 % |

Os 30 % de "forma certa" são só a argola grande. Quando uma variante "reduz" a troca de argolas, é porque deixa de
detectar a argola pequena, não porque passa a classificá-la certo. **Conclusão do P1: nenhuma transformação habilitada;
o problema é de dados, não de pré-processamento.** Tabelas completas dos três modelos em
`.build/diagnostico/real_brancas_*.json`.

## P2 — Fine-tuning

`tools/finetune_yolo.py`, sempre a partir de `models/rover03_yolo11s_best.pt` (intocado), treino em
`.build/dataset-auditado/train` com as imagens de ampulheta e de peça branca repetidas 3×, `hsv_v` 0,6 e rotação de 5°.
O `best.pt` é escolhido na valid; **a comparação é no teste** (56 imagens, 92 objetos, rótulos auditados), que nenhum
modelo viu. O original escolheu seu `best.pt` na mesma valid, por isso a valid favorece o original (0,758 contra 0,67–0,71)
e não serve para comparar.

| | original | `ft_auditado` | `ft_suave` | `ft_lab` |
|---|---|---|---|---|
| receita | — | AdamW 5e-4, interrompido na época 16 (best = 14) | SGD 1e-3, backbone congelado | AdamW + 85 quadros reais da cena A, interrompido na época 23 (best = 21) |
| teste mAP50 / mAP50-95 | 0,825 / 0,653 | **0,957 / 0,715** | 0,936 / 0,710 | **0,979 / 0,782** |
| teste: detecção | 95,7 % | 95,7 % | 93,5 % | **100 %** |
| teste: forma / cor / classe | 88,0 / 89,1 / 81,5 % | **94,6 / 93,5 / 92,4 %** | 91,3 / 87,0 / 84,8 % | **95,7 / 98,9 / 94,6 %** |
| teste: ampulheta com forma certa | 4/9 | **8/9** | 6/9 | 7/9 |
| teste: peças brancas, forma certa | 8/10 | **10/10** | 9/10 | 9/10 |
| teste: caixas sem objeto anotado | 3 | 14 (quase todas dados não anotados) | 6 | 8 |
| vídeo vazio, cena da tag: quadros com detecção | **0** | 66 (isolados) | 600 | não medido |
| **real: ampulheta branca, cena C** (fora do treino) | 0 % (95 % argola grande) | 0 % (91 % cilindro) | — | **100 %** |

O `ft_lab` é um **piloto**: usa a mesma peça, a mesma mesa e o mesmo fundo da cena C, só em outra posição. O que ele
mostra é que **poucos quadros reais desta câmera bastam para o modelo aprender as peças brancas**, o que nem o
pré-processamento nem o fine-tuning só com o dataset conseguiram. Um primeiro treino do `ft_lab` caiu por falta de disco
na época 9; o peso da época 7, salvo como `models/rover03_yolo11s_ft_lab_piloto.pt`, já acertava 100 % da ampulheta da
cena C, mas estava subtreinado (forma no teste 82,6 %).

Augmentations: além de `hsv_v` 0,6 (exposição ±60 %), o treino usa as do original (mosaic, escala ±50 %, translação,
espelhamento, saturação ±70 %). Não houve comparação isolada de augmentations: com 56 imagens de teste, a diferença entre
receitas some no ruído, e o ganho grande veio dos rótulos corrigidos e dos quadros reais.

## Fotografias que faltam

Sempre com a **câmera do robô**, na posição de uso, sobre a **mesa branca do laboratório**. Use `tools/capturar_lab.py`,
que grava 3 quadros/s com o rótulo no nome da pasta, sem abrir a câmera do Pi. Uma peça por vez, robô parado, 20 s por
rodada, movendo a peça devagar.

1. `vazio` (5 s) no começo de cada mudança de cena ou luz: serve de referência para a caixa automática.
2. **Prioridade máxima**: `anel_branco` e `anel_com_haste_branco`, 2 rodadas cada, de 15 a 80 cm, girando a peça (aro de
   frente, de lado e a 45°) e deslocando para a esquerda e a direita do quadro.
3. `haste_branca` e `cilindro_branco`, 2 rodadas cada.
4. As duas argolas **lado a lado** (não serve para o rotulador automático de uma caixa; rotular depois no Roboflow).
5. As mesmas quatro formas em vermelho e preto (1–2 rodadas): mostra se a troca de argolas também acontece nas outras cores
   na câmera real.
6. Luz: uma rodada com a luz do teto e outra mais escura ou com sombra do robô; se houver, perto da janela.
7. A tag da arena ao lado da peça (é a situação da competição) e a tag **sozinha** (o modelo original já confundiu o
   cartão da tag com `anel_com_haste_preto`).

Depois: `tools/rotular_capturas.py` gera o dataset e a folha `revisao.jpg` (conferir!), e
`tools/finetune_yolo.py NOME --com-lab` treina com elas. A última rodada de cada classe fica separada como teste.

## Comandos

Todos com `export YOLO_CONFIG_DIR=$PWD/.build/vision-settings` e o Python do `.venv-vision`, a partir da pasta
`Servidor MQTT`. Nenhum publica no MQTT.

```sh
# rodar a GS com um modelo alternativo (o padrão continua sendo o original)
.venv-vision/bin/python yolo_gs.py --modo teste --sem-mqtt --modelo models/rover03_yolo11s_ft_auditado.pt

# diagnóstico e dataset auditado
.venv-vision/bin/python tools/diagnostico_yolo.py .build/dataset-auditado models/rover03_yolo11s_best.pt saida.json
.venv-vision/bin/python tools/corrigir_dataset.py            # aplica config/correcoes_rotulos.json numa cópia
.venv-vision/bin/python tools/teste_base_apagada.py models/rover03_yolo11s_best.pt --familia anel_com_haste

# P1: variantes (dataset, capturas rotuladas, vídeo vazio, quadros reais com caixa)
.venv-vision/bin/python tools/avaliar_variantes.py --splits test
.venv-vision/bin/python tools/avaliar_variantes.py --so-lab
.venv-vision/bin/python tools/avaliar_variantes.py --variantes base --so-dataset --splits test --video --video-passo 2
.venv-vision/bin/python tools/avaliar_variantes.py --dataset .build/capturas-lab/real_brancas --splits test --so-dataset
.venv-vision/bin/python tools/matriz_real.py .build/capturas-lab/real_brancas/test models/rover03_yolo11s_best.pt

# capturas reais e fine-tuning
.venv-vision/bin/python tools/capturar_lab.py vazio --segundos 5
.venv-vision/bin/python tools/capturar_lab.py anel_branco --segundos 20
.venv-vision/bin/python tools/rotular_capturas.py             # gera .build/capturas-lab/dataset + revisao.jpg
.venv-vision/bin/python tools/finetune_yolo.py NOME --com-lab --epocas 25
```

Tempo: no M4, cerca de 1,5–2,5 min por época (mais lento com o `yolo_gs.py` rodando junto); a inferência dos modelos
ajustados é a mesma do original (mesma arquitetura YOLO11s, 640×640).

## Limitações

- **Teste real pequeno.** As peças brancas reais vêm de 4 posições físicas numa única cena (mesa, bolsa preta ao fundo,
  luz da tarde). Mostram um erro sistemático com clareza, mas não medem variedade de distância, ângulo e luz.
- **Sem peças coloridas na câmera real.** Não se sabe se a troca de argolas ou a ampulheta → argola com haste acontecem
  nas outras cores com esta câmera.
- **Teste do dataset correlacionado com o treino.** As fotos `WIN_*` foram tiradas em sequência, segundos umas das
  outras, e o Roboflow espalhou fotos quase iguais entre treino e teste. As métricas do dataset são otimistas.
- **Exposição da câmera.** 8,5 % dos pixels estouram no laboratório. Ajustar exposição/brilho da câmera USB
  (`v4l2-ctl -d /dev/video0 --list-ctrls` no Pi, sem mexer no agente) provavelmente ajuda as peças brancas, mas não foi
  testado aqui (sem acesso ao Pi) e muda também a imagem da AprilTag.
- **Falsos positivos em cenas fora da arena** (painel com fendas, bolsa preta, notebook) continuam: `anel_com_haste_preto`
  no original, `dado` no `ft_auditado`, `anel_central_preto` num notebook no teste. Só são publicados se ficarem estáveis
  durante `ARTEFATO_ENCONTRADO`.
- **Rótulos ainda faltando.** Objetos não anotados nas fotos (dados nas bordas, peças ao fundo) continuam ensinando
  "fundo" ao modelo; a auditoria corrigiu rótulos errados, não caixas ausentes.
