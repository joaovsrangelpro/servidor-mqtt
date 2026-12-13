# Pendências da entrega

[Índice](../README.md#documentação-detalhada)

Situação em 12/12/2026. O grupo **não tem mais acesso ao robô nem ao Raspberry Pi**. Por isso, a lista separa o que ainda pode ser respondido do que ficou como limitação definitiva desta entrega.

## A. Ainda pode ser resolvido

Depende da memória dos integrantes ou de arquivos que eles possam ter.

| | Pendência | Onde atualizar |
|---|---|---|
| [ ] | **Instância da ground station usada na prova**: foi a iniciada com `gs.lab.json` (porta 8081)? | [16.5](16-resultados-da-competicao.md#165-análise-das-falhas-de-vídeo) |
| [ ] | **Fase autônoma**: qual tag e qual distância inicial? Alguém filmou? | [12.5](12-navegacao-autonoma.md#125-situação-da-validação) |
| [ ] | Como os artefatos foram registrados no sistema oficial | [9.8](09-ground-station.md#98-registro-de-artefatos), [14.8](14-manual-de-operacao.md#148-registro-de-artefatos) |
| [ ] | A descarga foi pontuada? | [16.4](16-resultados-da-competicao.md#164-o-que-funcionou) |
| [ ] | Passos do procedimento na `ARENA-5G`, e se `gs/video` foi publicado com retenção | [14.10](14-manual-de-operacao.md#1410-procedimento-usado-na-competição-arena-5g) |
| [ ] | Motivos da redução de 3 para 2 graus de liberdade, dos cortes nas pás e da não utilização da Travessa Servos | [4.4.5](04-projeto-mecanico.md#445-evolução-das-pás), [4.6](04-projeto-mecanico.md#46-conceito-inicial--mecanismo-construído), [adaptações](../ENG4061%20-%20especificacoes%20de%20montagem.md#8-do-modelo-ao-robô-real) |
| [ ] | Material de impressão (PLA, PETG…) e link do Onshape ou STEP | [4.5](04-projeto-mecanico.md#45-peças-impressas-em-3d-e-fixação), [`cad/`](../cad/README.md) |
| [ ] | **Autorização de imagem** de quem aparece nos vídeos, antes de publicá-los. As fotos do repositório não mostram rostos | [19](19-galeria.md) |
| [ ] | Licença do repositório. O Ultralytics usa AGPL-3.0 | [3.9](03-lista-de-componentes.md#39-licenças-de-terceiros) |
| [ ] | Decidir se o **dataset do YOLO** será publicado. Ele aparece como "Private" no Roboflow, e há pessoas ao fundo em parte das 606 fotos | [11.4](11-visao-computacional.md#114-treinamento-e-modelos) |
| [ ] | Guarda do backup da flash do ESP32. **Verificar se contém credenciais antes de publicar** | [7.11](07-firmware-esp32.md#711-compilação-e-gravação) |
| [ ] | Incluir ou não "Equivalência YOLO e contrato.pdf". Ficou de fora: é uma exportação anterior, com equivalências "a confirmar" | — |

## B. Não pode mais ser verificado

Exigiria o robô montado ou o Raspberry Pi. Os documentos tratam estes itens como desconhecidos.

| Informação | O que se sabe | Onde |
|---|---|---|
| Código do agente (`robo_agente.py`), unidade systemd, `calibracao.npz` e logs da prova | Descrição de 09/12/2026. O grupo não tem cópia | [8](08-raspberry-pi.md), [12](12-navegacao-autonoma.md) |
| Alterações feitas no agente por SSH, depois de 09/12 | Existiram, mas o conteúdo não é lembrado. Indícios: giro em modo autônomo e troca automática para manual | [12.2](12-navegacao-autonoma.md#122-sequência-de-estados), [12.6](12-navegacao-autonoma.md#126-o-que-falta-para-uma-autonomia-confiável) |
| Estado exibido ao acionar **Ativar WHIP** | Um clique, sem efeito aparente | [16.5](16-resultados-da-competicao.md#165-análise-das-falhas-de-vídeo) |
| Valores dos presets e tópico das pás tratado pelo agente | Em 09/12, todos os presets em 90°/90° | [8.6](08-raspberry-pi.md#86-mqtt-tópicos-assinados), [4.4.6](04-projeto-mecanico.md#446-presets) |
| Versão do Raspberry Pi OS e modelo do cartão | Sistema atual, em cartão novo | [8.1](08-raspberry-pi.md#81-hardware-e-sistema-operacional) |
| Tensão e destino de cada LM2596 | Não medidos. Só uma suposição de memória | [5.7.2](05-projeto-eletrico.md#572-configuração-embarcada-usada-na-competição) |
| Circuito do interruptor verde; componente preto na distribuição; fusível | Visíveis ou ausentes nas fotos, sem teste | [5.7.2](05-projeto-eletrico.md#572-configuração-embarcada-usada-na-competição), [5.10](05-projeto-eletrico.md#510-proteções-elétricas-existentes) |
| Capacitor nos servos; botão no GPIO do Pi | Recomendado; visível na montagem | [5.6](05-projeto-eletrico.md#56-servomotores-mg996r), [8.15](08-raspberry-pi.md#815-desligamento-seguro) |
| Variante do firmware gravada no ESP32 | A final foi compilada em 10/12; não há registro da gravação | [7.10](07-firmware-esp32.md#710-versões-do-firmware) |
| Distância entre rodas, massa e dimensões externas | 0,12 m estimado no firmware | [4.2](04-projeto-mecanico.md#42-chassi-e-sistema-de-locomoção) |
| Ângulos físicos e medidas finais das pás; altura e inclinação da câmera | Estimativas por vídeo | [4.4.2](04-projeto-mecanico.md#442-ângulo-lógico--posição-física), [4.3](04-projeto-mecanico.md#43-distribuição-dos-componentes-e-torre-de-eletrônica) |
| Fotografias da parte inferior e das ligações de perto | Só se alguém já as tiver | [Lista](assets/photos/README.md#fotografias-que-faltam) |

## C. Resolvido

- [x] Nomes dos integrantes ([README](../README.md#integrantes)).
- [x] Modelos 3D em STL, parafusos e recomendações de impressão ([`cad/`](../cad/README.md), [especificações](../ENG4061%20-%20especificacoes%20de%20montagem.md)).
- [x] Modelos treinados do YOLO ([`models/`](../models/README.md)).
- [x] Uso da autonomia na prova: até o primeiro alvo ([16.3](16-resultados-da-competicao.md#163-estratégia)).
- [x] A região com fita vermelha era a área de descarga ([16.4](16-resultados-da-competicao.md#164-o-que-funcionou)).

## D. Segurança

Nenhuma senha foi encontrada nos arquivos versionados nem no histórico do Git. Mesmo assim:

- [ ] Considerar a **troca da senha MQTT da equipe**, se ela continuar válida. Ela está no `.env` do notebook e no `rover.env` do Pi, que não está mais com o grupo.
- [ ] Avisar o laboratório de que o cartão do Pi contém essa senha, para que seja apagado antes de ser reutilizado.
