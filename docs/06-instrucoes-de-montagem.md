# 6. Instruções de montagem

Anterior: [5. Projeto elétrico](05-projeto-eletrico.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [7. Firmware ESP32](07-firmware-esp32.md)

Este manual descreve, em ordem, como montar uma reprodução do rover03 com os mesmos componentes. Ele foi escrito a partir do firmware final, do documento de estado do projeto, do relato dos integrantes e das fotografias e vídeos feitos durante a montagem.

> **Situação das evidências.** As etapas elétricas, de firmware e de calibração foram conferidas com o código. As etapas mecânicas seguem as fotografias e os vídeos de 10 e 11/12/2026, com apoio do modelo 3D ([`cad/`](../cad/README.md)). As tensões dos reguladores não foram medidas. Pontos sem evidência estão marcados **[A CONFIRMAR]**; o grupo não tem mais acesso ao robô para verificá-los. Todas as fotografias são do robô real.

> **O robô real só funcionou com gambiarras e adaptações.** Há cola quente nos servos, fita na câmera e na bateria, pás serradas e coladas, e suportes improvisados para a eletrônica. Esta página descreve o robô **como foi montado**. As [especificações de montagem](../ENG4061%20-%20especificacoes%20de%20montagem.md) descrevem o **modelo**, com parafusos, furos e encaixes, e terminam com a [lista de adaptações](../ENG4061%20-%20especificacoes%20de%20montagem.md#8-do-modelo-ao-robô-real).

![Robô montado, com as partes numeradas](assets/photos/rover03-vista-anotada.jpg)

A legenda dos números está em [4.1](04-projeto-mecanico.md#41-concepção-geral).

## Visão geral das etapas

```mermaid
flowchart LR
    E1["1. Preparação<br/>dos componentes"] --> E2["2. Chassi e<br/>locomoção"] --> E3["3. Mecanismo<br/>de coleta"] --> E4["4. Torre de<br/>eletrônica"] --> E5["5. Montagem<br/>elétrica"] --> E6["6. Inicialização<br/>e calibração"]
```

## Regras de segurança gerais

- Monte e altere ligações **sempre com todas as fontes desligadas** e a bateria desconectada.
- Nos primeiros acionamentos, mantenha o robô **com as rodas no ar** (apoiado sobre um suporte) e a mão próxima da chave/fonte dos motores.
- **Nunca** alimente a DRV8833 com mais de 10,8 V (12 V danifica o CI).
- A bateria é uma LiPo 3S (até 12,6 V): **sempre** passe por um regulador antes da DRV8833.
- **Não confie na cor dos fios da bateria.** No robô original, o vermelho da bateria encontra o preto do robô ([5.7.3](05-projeto-eletrico.md#573-polaridade-do-conector-da-bateria)). Confira com multímetro.
- **Nunca** alimente os servos MG996R pelo ESP32: use fonte separada de 5–6 V.
- Mantenha os dedos fora do curso das pás ao energizar os servos: ao ligar, o firmware leva as duas pás à posição 0°.
- Em baterias de lítio, use carregador adequado e não deixe a bateria sem supervisão durante a carga.

---

## Etapa 1 — Preparação dos componentes

**Objetivo.** Reunir e conferir todos os componentes, ferramentas e peças impressas antes de começar.

**Componentes.** Todos os itens da [lista de componentes](03-lista-de-componentes.md).

**Ferramentas.**

| Ferramenta | Uso |
|---|---|
| Chaves de fenda/Phillips pequenas e jogo de chaves Allen para M4, M3 e M2,5 | Fixação de peças e braços dos servos |
| Multímetro | Continuidade, polaridade e tensões |
| Alicate de corte e desencapador, ferro de solda (se houver emendas) | Cabos NXT e alimentação |
| Fita isolante ou termorretrátil, abraçadeiras de nylon | Isolação e organização |
| Pistola de cola quente | Fixação dos reguladores e reforço dos servos |
| Alicate, lixa A180 e arco de serra | Acabamento e ajuste das peças impressas |
| Computador com PlatformIO e Python 3.10+ | Firmware e ground station |
| Suporte para manter o robô com as rodas no ar | Testes de motores |

**Instruções.**

1. Confira as quantidades com a BOM: 1 Raspberry Pi 3B + cartão SD, 1 ESP32 DevKit, 1 placa HW-627 (DRV8833), 2 motores NXT com cabos de 6 vias, 2 servos MG996R com braços (horns) e parafusos, 1 câmera USB, cabos USB, 1 bateria LiPo 3S com conector tipo T, 4 módulos LM2596, chave geral, placa de distribuição e miniprotoboard.
2. **Identifique a ponte H pelo CI**, não pela aparência da placa: no projeto, a placa inicialmente tida como L298N era uma DRV8833, o que mudou a lógica de PWM e o limite de tensão.
3. **Prepare os cabos NXT.** O cabo NXT termina em conector RJ12 com trava deslocada. Para ligá-lo à DRV8833 e ao ESP32, use um adaptador ou corte uma extremidade e identifique as seis vias pela cor (branco, preto, vermelho, verde, amarelo, azul). [A CONFIRMAR: qual solução foi usada no robô.] Isole cada via e identifique com etiqueta "E"/"D".
4. **Prepare as peças impressas** (placas e colunas da torre, mastro da câmera, caixa da bateria, colunas das pás, pá inferior e pá superior) a partir dos [STL](../cad/README.md), seguindo as [recomendações de impressão](../ENG4061%20-%20especificacoes%20de%20montagem.md#6-recomendações-de-impressão). Os STL das pás são os originais, sem os cortes feitos depois. Remova os suportes de impressão, ajuste os furos e lixe as faces de encaixe (o grupo usou alicate, chave de fenda e lixa A180). Teste os encaixes antes de montar.
5. **Grave o cartão SD** com Raspberry Pi OS atual (o Raspbian 8 Jessie do cartão original do laboratório, com Python 3.4, era antigo demais) e faça a instalação descrita em [8. Raspberry Pi](08-raspberry-pi.md). Isso pode ser feito em paralelo com a montagem.
6. **Grave o firmware** no ESP32 antes de instalá-lo no robô (ver [7.11](07-firmware-esp32.md#711-compilação-e-gravação)).

**Cuidados.** Manuseie o Raspberry Pi e o ESP32 pelas bordas (descarga eletrostática). Não descasque fios dos cabos NXT além do necessário.

**Critério de conclusão.** Todos os itens conferidos; cabos NXT identificados; peças impressas limpas e com encaixe testado; firmware gravado e SD preparado.

---

## Etapa 2 — Montagem do chassi

**Objetivo.** Montar a base de locomoção diferencial.

**Componentes.** Placa do chassi, 2 motores NXT, 2 rodas LEGO (diâmetro 56,16 mm), rodízio esférico metálico, caixa da bateria e parafusos M4 e M3 ([tabela](../ENG4061%20-%20especificacoes%20de%20montagem.md#3-parafusos-por-ligação)).

**Ferramentas.** Chaves, régua ou paquímetro.

**Instruções.**

1. Fixe os dois motores NXT espelhados na **frente** do chassi, com os eixos de saída alinhados. Cada motor fica entre o chassi central e a lateral correspondente, com parafusos M4×10, M4×25 e M4×30 no modelo ([seção 5 das especificações](../ENG4061%20-%20especificacoes%20de%20montagem.md#5-ordem-de-montagem-sugerida)).
2. Encaixe as rodas LEGO nos cubos de saída laranja dos motores. Não há engrenagem externa.
3. Fixe o rodízio esférico sob a parte **traseira** da placa, centralizado, com o parafuso passando pela placa. O chassi deve ficar nivelado.
4. Passe os cabos NXT pelo chassi em direção à futura torre de eletrônica, deixando folga para as rodas girarem livremente.
5. Apoie a caixa da bateria sobre os motores, na frente do chassi.
6. **Meça a distância entre os centros das bandas de rodagem das duas rodas** (bitola). O firmware usa `L_RODAS = 0.12 m`, valor **estimado**, nunca medido no robô original. Se a sua medida diferir, atualize o firmware.
7. Meça o diâmetro externo das rodas com paquímetro e confira com 56,16 mm (`RAIO_RODA = 0.02808`).

**Verificação mecânica inicial.**

- Gire cada roda à mão: deve girar sem roçar no chassi e sem folga axial perceptível.
- Apoie o robô no chão: as duas rodas e o apoio passivo devem tocar o piso; o robô não deve balançar.

![Chassi com motores, rodas, caixa da bateria e pá inferior](assets/photos/montagem-01-chassi-pa-inferior.jpg)

*Montagem em 10/12/2026: rodas na frente, caixa preta sobre os motores e pá inferior já encaixada.* O rodízio aparece na [vista geral](assets/photos/rover03-vista-anotada.jpg), item 13.

**Cuidados.** Não force o eixo do NXT lateralmente ao encaixar a roda.

**Critério de conclusão.** Motores firmes, rodas girando livremente, chassi nivelado e bitola medida.

---

## Etapa 3 — Montagem do mecanismo de coleta

**Objetivo.** Montar as duas pás articuladas com seus servos e definir o zero mecânico compatível com os limites lógicos do firmware.

**Componentes.** 2 servos MG996R com braços e parafusos, pá inferior, pá superior, 2 colunas impressas, eixo de madeira, 2 bielas, parafusos, cola quente.

**Ferramentas.** Chaves, ESP32 já gravado com o firmware final, fonte de 5–6 V para os servos, computador com o `testador.py`.

**Instruções.**

1. **Instale as duas colunas** impressas na frente do chassi, uma de cada lado da pá.
2. **Articule a pá inferior** na base das colunas. Mova-a à mão: ela deve descer até ficar rente ao piso e subir sem raspar.
3. **Fixe os dois MG996R** lado a lado, com os eixos para fora: abas de baixo no Suporte Servo Pá e abas de cima na Travessa Servos. No robô original a travessa **não foi montada**, e os servos foram presos à caixa da bateria com cola quente; a travessa é mais firme. O servo da **direita** (Q1) move a pá inferior; o da **esquerda** (Q2) move a superior.
4. **Passe o eixo de madeira** pelas colunas e monte nele a pá superior.
5. **Leve os servos à posição lógica 0° antes de ligar as bielas.** Ligue só o ESP32 (USB do computador) e a fonte dos servos (5–6 V, GND comum), com os sinais em GPIO 18 (Q1) e GPIO 19 (Q2). O firmware comanda 0° nos dois ao iniciar.
6. **Ligue as bielas** com os servos em 0°:
   - Q1 = 0: pá inferior **na horizontal, rente ao piso**;
   - Q2 = 0: pá superior **aberta**, cerca de 20° acima da horizontal.

   Escolha a estria do braço do servo para chegar a essas posições e confira que o curso fica livre.
7. Aperte os parafusos dos braços e das bielas.
8. **Calibração dos limites de movimento.** Atenção: o `testador.py` (ver [7.12](07-firmware-esp32.md#712-ferramentas-de-bancada)) começa enviando `q1 = 90` e `q2 = 90` (saturado em 45°) assim que é iniciado, então **as pás se movem para os extremos logo na partida**: a inferior sobe e a superior desce ao mesmo tempo. Pelas posições observadas em vídeo, elas podem se tocar. No primeiro teste, deixe uma das bielas solta ou mude os valores iniciais no arquivo. Depois, envie `q1 0`, `q1 45`, `q1 90`, `q2 0`, `q2 20`, `q2 45` e observe:
   - nenhuma pá deve bater em batente, no chassi ou na outra pá em toda a faixa;
   - o servo não deve ficar "zumbindo" parado num extremo (sinal de esforço contra obstáculo);
   - comandos acima do limite (`q1 120`, `q2 90`) devem ficar saturados em 90° e 45° (a telemetria mostra `q1: 90`, `q2: 45`). Isso também confirma que a variante final do firmware está gravada.
9. Confira as posições com a figura abaixo. Aumentar Q1 **levanta** a pá inferior; aumentar Q2 **fecha** a superior. Meça os ângulos físicos com transferidor: o projeto só tem estimativas ([4.4.2](04-projeto-mecanico.md#442-ângulo-lógico--posição-física)).
10. **Ajuste o comprimento das pás com peças reais.** No robô original, a pá inferior foi encurtada com serra, e a superior foi cortada e colada em segmentos, formando uma curva que envolve a peça. Faça isso com os servos e a bateria desligados.

| Pá inferior levantada à mão | Servos, coluna e pá superior |
|---|---|
| ![Pá inferior levantada manualmente](assets/photos/montagem-02-pa-inferior-elevada.jpg) | ![Servos instalados e pá superior](assets/photos/montagem-04-servos-e-pa-superior.jpg) |

| Montagem das bielas | Biela da pá inferior pronta |
|---|---|
| ![Montagem das bielas](assets/photos/montagem-05-bielas.jpg) | ![Biela da pá inferior](assets/photos/mecanismo-biela-pa-inferior.jpg) |

![Posições das pás para cada comando](assets/photos/mecanismo-posicoes-das-pas.jpg)

**Cuidados.** Os MG996R têm torque alto (≈ 11 kgf·cm a 6 V, nominal): mantenha os dedos fora do curso das pás. Não deixe um servo forçando contra obstáculo: a corrente de travamento é da ordem de 2,5 A.

**Critério de conclusão.** As duas pás percorrem toda a faixa lógica sem interferência; os limites de 90° e 45° são respeitados; com as posições da figura reproduzidas.

---

## Etapa 4 — Montagem da estrutura de eletrônica

**Objetivo.** Instalar a torre que sustenta o Raspberry Pi, o ESP32, a DRV8833 e a câmera.

**Componentes.** Placas e colunas impressas da torre, mastro da câmera, parafusos M4 e M2,5, 4 módulos LM2596 e placa de apoio, chave geral, placa de distribuição, miniprotoboard, placa de bornes do ESP32, Raspberry Pi 3B, ESP32 DevKit, placa HW-627, câmera USB e suporte, abraçadeiras.

**Ferramentas.** Chaves, abraçadeiras, alicate de corte.

**Instruções.**

1. Parafuse o 1º Andar no chassi central e encaixe o 2º Andar nas seis colunas dele. O "primeiro piso da torre" desta página é o 2º Andar do modelo, e o "piso superior" é o 3º Andar.
2. Coloque o **Raspberry Pi**, em sua caixa (o modelo prevê parafusá-lo sem caixa, com M2,5), no primeiro piso, com as portas USB voltadas para a **esquerda**. Deixe acesso ao micro-USB de alimentação e ao cartão SD.
3. Monte o **ESP32** na placa de bornes e fixe-a na extensão **traseira**. Deixe acesso ao conector USB e ao botão **BOOT**. Isole com fita as partes metálicas expostas.
4. Fixe os **quatro LM2596** em uma placa vertical na lateral **direita**, com os trimpots acessíveis. O grupo usou cola quente. Deixe espaço entre os módulos para dissipar calor.
5. Instale o piso superior com a **chave geral**, a **distribuição de energia** e a **miniprotoboard** com a HW-627. A chave deve ficar acessível com o robô em uso.
6. Fixe o **mastro** e prenda a **câmera** nele, centralizada e voltada para frente, com o piso diante das pás no campo de visão. A fita usada no robô permite que a câmera mude de posição; um suporte parafusado é mais estável. [A CONFIRMAR: altura e ângulo.]
7. **Organize os cabos:** separe fisicamente os cabos de potência (motores, servos, bateria) dos cabos de sinal e USB; prenda-os com abraçadeiras longe das rodas e do curso das pás.

| Torre com Raspberry Pi e mastro | Regulador colado no painel |
|---|---|
| ![Torre em montagem](assets/photos/montagem-06-torre.jpg) | ![Módulo LM2596 no painel](assets/photos/montagem-07-regulador-painel.jpg) |

| Raspberry Pi, chave geral e miniprotoboard | ESP32 na placa de bornes |
|---|---|
| ![Raspberry Pi instalado](assets/photos/raspberry-pi-instalado.jpg) | ![ESP32 na placa de bornes](assets/photos/esp32-placa-de-bornes.jpg) |

*Um nome escrito na caixa do Raspberry Pi foi desfocado.*

**Cuidados.** Evite apertar demais parafusos em peças impressas (trinca). Não deixe partes metálicas encostando nos pinos inferiores das placas.

**Critério de conclusão.** Placas firmes, conectores acessíveis, câmera estável (não oscila ao sacudir levemente o robô) e cabos presos.

---

## Etapa 5 — Montagem elétrica

**Objetivo.** Interligar alimentação, driver, motores, encoders, servos, ESP32 e Raspberry Pi conforme o firmware final.

**Componentes.** Fios e jumpers, cabos NXT preparados, cabo USB Pi–ESP32, bateria, reguladores, capacitor de ~1000 µF para os servos (recomendado).

**Ferramentas.** Multímetro, ferro de solda (se necessário), termorretrátil, etiquetas.

**Instruções (com tudo desligado).**

> **Antes de qualquer ligação, ajuste os reguladores.** Alimente cada LM2596 com a bateria ou com uma fonte de 12 V, sem carga, e gire o trimpot com o multímetro na saída. Use 5,1 V para o Raspberry Pi, 5 a 6 V para os servos e até 9 V para a DRV8833. Etiquete cada módulo. As tensões usadas no robô original não foram registradas.

1. **Terra comum primeiro.** Crie um ponto de GND comum e ligue: GND do ESP32, GND da DRV8833, negativo da alimentação dos motores, negativo da alimentação dos servos, marrom dos dois servos e vermelho dos dois cabos NXT.
2. **DRV8833 — entradas:**
   - GPIO 14 → IN4; GPIO 32 → IN3 (motor "E" do firmware);
   - GPIO 27 → IN2; GPIO 26 → IN1 (motor "D" do firmware).
3. **DRV8833 — habilitação:** ligue **EEP ao VCC** da placa. Deixe ULT desligado.
4. **Motores:** branco e preto do motor "E" em OUT3/OUT4; branco e preto do motor "D" em OUT1/OUT2.
5. **Encoders:** verde dos dois cabos NXT no **3V3** do ESP32; motor "E": amarelo → GPIO 21, azul → GPIO 22; motor "D": amarelo → GPIO 4, azul → GPIO 13. **O encoder de cada motor deve ficar no mesmo conjunto ("E" ou "D") do seu motor.**
6. **Servos:** laranja do Q1 → GPIO 18; laranja do Q2 → GPIO 19; vermelho dos dois no + da fonte de 5–6 V; marrom no GND comum. Instale o capacitor de ~1000 µF entre + e − perto dos servos (respeite a polaridade).
7. **Alimentação dos motores:** ligue a saída do regulador dos motores (≤ 10,8 V; 9 V na bancada) ao VCC da DRV8833. **Nunca ligue a bateria 3S direto à DRV8833.**
8. **ESP32 ↔ Raspberry Pi:** cabo USB do Pi para o ESP32 (dados e alimentação do ESP32).
9. **Câmera:** cabo USB na outra porta do Pi.
10. **Raspberry Pi:** saída do regulador de 5,1 V no micro-USB.
11. **Bateria:** conector tipo T → chave geral → distribuição → entradas dos reguladores. Meça a polaridade em cada ponto antes de conectar a bateria. Recomenda-se um fusível no positivo: não foi identificado um no robô original.

**Verificação de polaridade e GND (antes de energizar).**

| Teste (multímetro) | Esperado |
|---|---|
| Continuidade entre GND do ESP32, GND da DRV8833, negativo das fontes e vermelho dos encoders | Contínuo (≈ 0 Ω) |
| Resistência entre VCC da DRV8833 e GND | Não pode ser curto |
| Resistência entre + dos servos e GND | Não pode ser curto |
| Continuidade EEP ↔ VCC na HW-627 | Contínuo |
| Polaridade na entrada de cada regulador | Positivo em `IN+`, seja qual for a cor do fio |
| Saída do regulador do Raspberry Pi, em vazio | ≈ 5,1 V |
| Tensão da alimentação dos motores, em vazio | ≤ 10,8 V |
| Tensão da alimentação dos servos, em vazio | 5–6 V |
| 3V3 do ESP32 não ligado a nenhuma fonte externa | Confirmado |

| Conector da bateria, com cores invertidas | Chave geral e conectores |
|---|---|
| ![Conector da bateria](assets/photos/conector-bateria-polaridade.jpg) | ![Chave geral e conectores](assets/photos/montagem-10-chave-geral.jpg) |

As fotografias não permitem seguir cada fio da DRV8833 e dos encoders. Para essas ligações, use as tabelas de [5.3 a 5.6](05-projeto-eletrico.md#53-pinagem-do-esp32-firmware-final).

**Cuidados.** Inverter VCC/GND da DRV8833 ou dos servos danifica os componentes. Não ligue o verde do encoder ao 5 V: os sinais sairiam em 5 V, acima do máximo das entradas do ESP32.

**Critério de conclusão.** Todas as ligações conferidas com a tabela de [5.3](05-projeto-eletrico.md#53-pinagem-do-esp32-firmware-final) e todos os testes de multímetro aprovados.

---

## Etapa 6 — Inicialização e calibração

**Objetivo.** Energizar o robô de forma progressiva e validar cada subsistema.

**Ferramentas.** Computador com PlatformIO (`~/.platformio/penv/bin/python` contém o pyserial), multímetro, suporte para rodas no ar, tabuleiro de calibração e AprilTag tag25h9 de 42 mm.

### 6.1 Verificação elétrica antes da energização

Repita a tabela de verificação da Etapa 5. Robô sobre o suporte, rodas no ar, pás livres.

![Robô sobre suporte, com as rodas no ar](assets/photos/teste-rodas-suspensas.jpg)

*Teste dos motores em 11/12/2026, com fonte de bancada.*

### 6.2 Inicialização dos microcontroladores

1. Ligue **somente o ESP32** ao notebook pelo USB (sem fonte de motores e servos).
2. Leia a telemetria sem enviar comandos (não move nada; o watchdog mantém `v = w = 0`):
   ```bash
   cd firmware/rover03_v3/ferramentas
   ~/.platformio/penv/bin/python monitor_passivo.py /dev/cu.usbserial-0001 60
   ```
   Deve aparecer `primeira telemetria: {...}` com `"falhas":["watchdog"]`.
3. **Teste dos encoders e identificação de lados:** gire à mão, para frente, a roda **fisicamente esquerda** (vista de trás do robô) uma volta. Observe qual contador muda e quanto. Repita com a roda direita.
   - Esperado em cada roda: variação ≈ +219 (positiva para frente).
   - Anote qual contador (`enc_e` ou `enc_d`) responde a cada roda física. Pelo diagnóstico registrado da montagem original, a roda física esquerda move `enc_d`.
   - Contador diminuindo ao girar para frente: sinal do encoder trocado (`ENC_*_SINAL`). Contador não muda: mau contato no amarelo/azul/verde/vermelho.

### 6.3 Teste das rodas suspensas e dos motores

1. Ligue a fonte dos motores (≤ 10,8 V), robô com rodas no ar.
2. Rode o testador (ajuste `PORTA` no início do arquivo para a porta do ESP32). Ele envia `q1 = 90` e `q2 = 90` desde a partida: deixe as pás livres ou desligue a fonte dos servos neste teste.
   ```bash
   ~/.platformio/penv/bin/python testador.py
   ```
3. Digite `0.1`: as duas rodas devem girar **para frente**, com `vel_e` e `vel_d` positivos próximos de 0,1 e `pwm_*` sem saturar em 255. Digite `0` para parar.
4. Digite `parar`: o envio é interrompido e, em até 200 ms, o ESP32 deve parar os motores e reportar `"falhas":["watchdog"]`.
5. Teste de giro (envia `w > 0`, que deveria girar o robô para a **esquerda**):
   ```bash
   ~/.platformio/penv/bin/python teste_giro.py --rodas-no-ar --w 1.0 --s 2
   ```
   Interpretação: se a roda física **direita** vai para frente e `w_med > 0`, os lados estão corretos. Se a roda física **esquerda** vai para frente, os lados estão trocados como no robô original: corrija com o firmware `historico/main_v3_correcao_lados.cpp` **ou** mantenha a compensação do painel (ver [9.5](09-ground-station.md#95-teleoperação)). Se o PWM travar em ±255 com velocidade de sinal contrário, motor e encoder estão em conjuntos diferentes: refaça a Etapa 5, item 5.

### 6.4 Teste das pás

Com a fonte dos servos ligada, no `testador.py`: `q1 0`, `q1 90`, `q2 0`, `q2 45` e, para confirmar a saturação, `q1 180` e `q2 180` (telemetria deve mostrar 90 e 45). Os servos mantêm o último ângulo mesmo quando o watchdog atua.

### 6.5 Teste da câmera

1. No Raspberry Pi: `v4l2-ctl --list-devices` deve listar a câmera em `/dev/video0`.
2. Com o agente parado (`sudo systemctl stop rover-agente`), rode o script de teste de AprilTag (`~/SegueTag/teste_apriltag.py --sem-janela`, no Pi) com uma tag tag25h9 de 42 mm a 50 cm da lente. Esperado: id da tag, `tz` ≈ 0,52 m (a distância medida fica cerca de 2 cm acima da distância até a frente da lente) e cerca de 30 fps.
3. Calibração intrínseca (se trocar a câmera): `calibrar_camera.py` no notebook com o tabuleiro de 25 mm, a 640×480; o resultado (`calibracao.npz`, chaves `K`, `dist`, `largura`, `altura`) é copiado para o Pi. Referência do robô original: erro médio de reprojeção 0,363 px.

### 6.6 Teste da comunicação

1. Religue o agente: `sudo systemctl start rover-agente`; `journalctl -u rover-agente -n 30 --no-pager` deve mostrar "ESP32 conectado em /dev/ttyUSB0", "camera aberta" e, com rede, "conectado ao broker".
2. A linha de estado a cada 5 s deve mostrar `mqtt=True esp32=True`.
3. Com a ground station aberta ([9](09-ground-station.md)), o painel deve indicar **Rover online**, modo `MANUAL` e estado `IDLE`.
4. Ainda com rodas no ar, pressione ↑ no painel por 1 s e solte: as rodas giram para frente e param ao soltar.
5. **Homem-morto:** com uma seta pressionada, feche a aba do painel ou encerre a station: as rodas devem parar em menos de 0,5 s.

### 6.7 Verificação dos limites mecânicos

Com o robô no chão e em área livre: avance e recue devagar, gire nos dois sentidos, execute toda a faixa das pás com o robô parado e confira que nenhum cabo encosta nas rodas ou no mecanismo.

| Painel durante o teste no chão | Robô no chão, com bateria |
|---|---|
| ![Painel com vídeo do robô](assets/photos/ground-station-pov.jpg) | ![Robô no chão com bateria](assets/photos/teste-chao-bateria.jpg) |

**Critério de conclusão.** Encoders com ≈ 219 contagens/volta e sinal positivo; motores e watchdog funcionando; giro com sentido conhecido e compensado; pás saturando em 90°/45°; câmera e AprilTag funcionando; painel online; homem-morto atuando.

---

## Fotografias que faltam neste manual

Faltam: componentes separados e identificados; parte inferior do chassi e fixação dos motores; ligações da DRV8833 de perto; fiação dos encoders; destino de cada regulador. O grupo não tem mais acesso ao robô para fazê-las. A lista completa está em [assets/photos/README.md](assets/photos/README.md).
