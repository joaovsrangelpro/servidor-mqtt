# Pendências da entrega

[Índice](../README.md#documentação-detalhada)

Informações que só os integrantes podem fornecer ou confirmar. Marque cada item ao resolvê-lo e atualize o documento indicado.

## A. Antes de entregar ao professor

| | Pendência | Como resolver | Onde atualizar |
|---|---|---|---|
| [ ] | **Nomes dos integrantes** | Preencher | `README.md` |
| [ ] | **Código do robô**: `robo_agente.py`, `instalar_pi.sh`, `rover-agente.service`, `calibracao.npz`, `segue_tag.py`, `teste_apriltag.py` | Copiar do Pi com os comandos de [`raspberry_pi/README.md`](../raspberry_pi/README.md). **Não copiar o `rover.env`.** Procurar senhas antes do commit | `raspberry_pi/`, [8](08-raspberry-pi.md), [12](12-navegacao-autonoma.md) |
| [ ] | **Modelos 3D** (STL, STEP ou link do Onshape) | Exportar para `cad/`, indicando que as pás foram modificadas depois | [4.5](04-projeto-mecanico.md#45-peças-impressas-em-3d-e-fixação), [6](06-instrucoes-de-montagem.md) |
| [ ] | **Tensão e destino de cada LM2596** | Multímetro, com a carga desligada | [5.7.2](05-projeto-eletrico.md#572-configuração-embarcada-usada-na-competição), [3.5](03-lista-de-componentes.md#35-alimentação) |
| [ ] | **Instância da ground station usada na prova** | Confirmar se foi a iniciada com `gs.lab.json` (porta 8081) | [16.5](16-resultados-da-competicao.md#165-análise-das-falhas-de-vídeo) |
| [ ] | **Uso do botão "Ativar WHIP" na prova** e o estado exibido | Relato | [16.5](16-resultados-da-competicao.md#165-análise-das-falhas-de-vídeo) |
| [ ] | **Autorização de imagem** | Confirmar com quem aparece nos vídeos antes de publicá-los. As fotos do repositório não mostram rostos | [19](19-galeria.md) |

## B. Competição

| | Pendência | Onde atualizar |
|---|---|---|
| [ ] | Como os artefatos foram registrados no sistema oficial | [9.8](09-ground-station.md#98-registro-de-artefatos), [14.8](14-manual-de-operacao.md#148-registro-de-artefatos) |
| [ ] | Se a região com fita vermelha era a área oficial de descarga e se a descarga foi pontuada | [16.4](16-resultados-da-competicao.md#164-o-que-funcionou) |
| [ ] | Confirmar ou corrigir os passos do procedimento na `ARENA-5G`, e se `gs/video` foi publicado com retenção | [14.10](14-manual-de-operacao.md#1410-procedimento-usado-na-competição-arena-5g) |
| [ ] | Se a mensagem de erro de JSON apareceu na prova | [9.12](09-ground-station.md#912-limitações-observadas-na-interface) |
| [ ] | Logs do dia, se ainda existirem no Pi: `journalctl -u rover-agente --since 2026-12-11` e `dmesg` | [16.5](16-resultados-da-competicao.md#165-análise-das-falhas-de-vídeo), [5.11](05-projeto-eletrico.md#511-problemas-de-interferência-e-alimentação-observados) |

Os logs do Pi podem ser perdidos com o uso. **Copie-os primeiro.**

## C. Eletrônica e firmware

| | Pendência | Como resolver | Onde atualizar |
|---|---|---|---|
| [ ] | Firmware gravado no ESP32 | No `testador.py`, com as pás livres, enviar `q1 180` e `q2 180`. A telemetria deve mostrar 90 e 45 | [7.10](07-firmware-esp32.md#710-versões-do-firmware) |
| [ ] | Circuito do interruptor verde | Seguir o fio | [5.7.2](05-projeto-eletrico.md#572-configuração-embarcada-usada-na-competição) |
| [ ] | Componente preto na placa de distribuição; existência de fusível | Inspeção | [5.10](05-projeto-eletrico.md#510-proteções-elétricas-existentes) |
| [ ] | Módulo com botão no GPIO do Pi: pino, função e software | Inspeção e código | [8.15](08-raspberry-pi.md#815-desligamento-seguro) |
| [ ] | Capacitor de 1000 µF nos servos: instalado? | Inspeção | [5.6](05-projeto-eletrico.md#56-servomotores-mg996r) |
| [ ] | Taxa de descarga da bateria (30C?) | Ler a etiqueta | [3.5](03-lista-de-componentes.md#35-alimentação) |
| [ ] | Adaptação dos cabos NXT | Foto | [6, etapa 1](06-instrucoes-de-montagem.md#etapa-1--preparação-dos-componentes) |
| [ ] | Guarda do backup da flash do ESP32 (fora do repositório) | Definir local. **Verificar se contém credenciais antes de publicar** | [7.11](07-firmware-esp32.md#711-compilação-e-gravação) |

## D. Mecânica

| | Pendência | Onde atualizar |
|---|---|---|
| [ ] | Distância entre rodas medida (hoje 0,12 m estimado) | [4.2](04-projeto-mecanico.md#42-chassi-e-sistema-de-locomoção) |
| [ ] | Massa e dimensões externas | [4.2](04-projeto-mecanico.md#42-chassi-e-sistema-de-locomoção) |
| [ ] | Ângulos físicos das pás finais em Q1 = 0, 45, 90 e Q2 = 0, 22, 45 | [4.4.2](04-projeto-mecanico.md#442-ângulo-lógico--posição-física) |
| [ ] | Altura e inclinação da câmera | [4.3](04-projeto-mecanico.md#43-distribuição-dos-componentes-e-torre-de-eletrônica) |
| [ ] | Material e parâmetros de impressão; bitolas dos parafusos; diâmetro do eixo de madeira; origem do chassi | [3.6](03-lista-de-componentes.md#36-estrutura-mecânica-e-peças-impressas), [4.5](04-projeto-mecanico.md#45-peças-impressas-em-3d-e-fixação) |
| [ ] | Motivos da redução de 3 para 2 graus de liberdade e dos cortes nas pás | [4.4.5](04-projeto-mecanico.md#445-evolução-das-pás), [4.6](04-projeto-mecanico.md#46-conceito-inicial--mecanismo-construído) |
| [ ] | Fotografias que faltam | [Lista](assets/photos/README.md#fotografias-que-ainda-faltam) |

## E. Software e repositório

| | Pendência | Onde atualizar |
|---|---|---|
| [ ] | Valores dos presets e tópico tratado pelo agente (`cmd/arm` ou `cmd/arm_joint` e `cmd/arm_preset`) | [8.6](08-raspberry-pi.md#86-mqtt-tópicos-assinados), [4.4.6](04-projeto-mecanico.md#446-presets) |
| [ ] | Versão do Raspberry Pi OS (`cat /etc/os-release`) e do cartão microSD | [8.1](08-raspberry-pi.md#81-hardware-e-sistema-operacional) |
| [ ] | Licença do repositório. Considerar que o Ultralytics usa AGPL-3.0 | [3.9](03-lista-de-componentes.md#39-licenças-de-terceiros) |
| [ ] | Publicar os pesos do YOLO (por exemplo, em Releases) e verificar se o dataset pode ser distribuído | [11.4](11-visao-computacional.md#114-treinamento-e-modelos) |
| [ ] | Decidir se "Equivalência YOLO e contrato.pdf" entra no repositório. Ficou de fora: é uma exportação anterior, com equivalências "a confirmar" | — |

## F. Segurança

Nenhuma senha foi encontrada nos arquivos versionados nem no histórico do Git. Mesmo assim:

- [ ] Considerar a **troca da senha MQTT da equipe** após a disciplina, se ela continuar válida. Ela está no `.env` do notebook e no `rover.env` do Pi, ambos fora do Git.
- [ ] Trocar a senha padrão do usuário do Raspberry Pi, se ainda for a do laboratório, e usar chave SSH.
