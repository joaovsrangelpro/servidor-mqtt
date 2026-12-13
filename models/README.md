# Modelos YOLO

Modelos YOLO11s treinados pelo grupo para reconhecer os artefatos da competição. Foram testados offline e na bancada, e **não foram usados na prova**.

| Arquivo | O que é | SHA-256 |
|---|---|---|
| `rover03_yolo11s_best.pt` | Modelo original, de 20/10/2026. É o padrão do `yolo_gs.py` | `fd01ef89…5889` |
| `rover03_yolo11s_ft_lab.pt` | Ajuste fino de 10/12/2026, com rótulos corrigidos e 85 quadros da câmera do robô. Melhores métricas | `393116f5…4342` |

Para usar o modelo ajustado: `python yolo_gs.py --modelo models/rover03_yolo11s_ft_lab.pt`. Instalação em [13](../docs/13-instalacao-e-configuracao.md); métricas e ressalvas em [11.5](../docs/11-visao-computacional.md#115-métricas-disponíveis).

**Dataset.** Está na raiz do repositório: [`ENG4061 - Object Detection.v1i.yolov11.zip`](../ENG4061%20-%20Object%20Detection.v1i.yolov11.zip) (17 MB, formato YOLOv11). É a versão 1 exportada do Roboflow: 606 imagens e 32 classes, com dois nomes duplicados (`dado-preto` e `haste preta`). O modelo original foi treinado com a versão 2 (30 classes), que unificou esses nomes.

**Licença.** Os modelos derivam do YOLO11, da Ultralytics, distribuído sob AGPL-3.0.
