# 4. Projeto mecânico

Anterior: [3. Lista de componentes](03-lista-de-componentes.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [5. Projeto elétrico](05-projeto-eletrico.md)

> **Fontes e limites.** Esta página se baseia nas fotografias de 11/12/2026, nos vídeos de montagem e teste de 10 e 11/12, no firmware e no documento de estado do projeto (09/12). Os modelos 3D estão em [`cad/`](../cad/README.md), e suas dimensões e parafusos nas [especificações de montagem](../ENG4061%20-%20especificacoes%20de%20montagem.md). **O robô real difere do modelo**: veja a [lista de adaptações](../ENG4061%20-%20especificacoes%20de%20montagem.md#8-do-modelo-ao-robô-real). Dimensões sem medição aparecem como **[A CONFIRMAR]** e estão em [PENDENCIAS_ENTREGA.md](PENDENCIAS_ENTREGA.md).

## 4.1 Concepção geral

O rover03 é um robô móvel de **acionamento diferencial com tração dianteira**. Cada roda da frente tem seu próprio motor LEGO NXT. Um rodízio esférico metálico apoia a traseira. A bateria e o mecanismo de coleta ficam na frente; a torre de eletrônica fica no centro e atrás.

![Vista geral do rover03 com as partes numeradas](assets/photos/rover03-vista-anotada.jpg)

*Robô na configuração final, fotografado em 11/12/2026 após a prova. Os números foram acrescentados na documentação.*

| Nº | Parte | Nº | Parte |
|---|---|---|---|
| 1 | Câmera USB com LEDs | 9 | Biela da pá inferior |
| 2 | Mastro da câmera | 10 | Suporte vertical e eixo de madeira |
| 3 | Reguladores LM2596 (quatro) | 11 | Motor LEGO NXT |
| 4 | Conectores da distribuição de energia | 12 | Roda dianteira de tração |
| 5 | ESP32 na placa de bornes | 13 | Rodízio esférico traseiro |
| 6 | Bateria LiPo 3S | 14 | Pá inferior |
| 7 | Caixa da bateria | 15 | Pá superior |
| 8 | Servo MG996R da pá inferior | | |

| Frontal | Superior |
|---|---|
| ![Vista frontal](assets/photos/rover03-frontal.jpg) | ![Vista superior](assets/photos/rover03-superior.jpg) |

| Lateral direita | Lateral esquerda |
|---|---|
| ![Lateral direita](assets/photos/rover03-lateral-direita.jpg) | ![Lateral esquerda](assets/photos/rover03-lateral-esquerda.jpg) |

Não há fotografia da parte inferior.

## 4.2 Chassi e sistema de locomoção

| Grandeza | Valor | Natureza | Fonte |
|---|---|---|---|
| Diâmetro da roda | 56,16 mm (raio 28,08 mm) | **Medido** | `RAIO_RODA = 0.02808f` no firmware; documento de estado |
| Distância entre rodas (bitola) | 0,12 m | **Estimada, não medida** | `L_RODAS = 0.12f // (confirmar)` |
| Contagens por volta da roda | 219 (quadratura completa) | **Medido** (5 voltas à mão: 218,2 esquerda e 219,4 direita) | `CONTAGENS_VOLTA = 219.0f` |
| Deslocamento por contagem | 2π·0,02808 / 219 ≈ 0,806 mm | Calculado | — |
| Velocidade de referência a PWM máximo | 0,30 m/s | Valor de projeto usado na antecipação do PI, não medido | `V_MAX = 0.30f` |
| Velocidade máxima manual | 0,25 m/s linear; 1,5 rad/s angular | Escala do agente (`cmd/vel` normalizado × limite) | `robo_agente.py` (doc. 09/12) |
| Massa total, dimensões externas | [A CONFIRMAR] | — | — |

**Motores e rodas.** Os dois motores NXT estão espelhados, um de cada lado. As rodas LEGO são montadas no cubo de saída laranja do próprio motor, sem engrenagem externa visível. O firmware compensa o espelhamento invertendo os sinais dos encoders (`ENC_E_SINAL = ENC_D_SINAL = -1`).

**Identificação dos lados.** Com o firmware V3, o robô anda para frente corretamente, mas gira ao contrário do comandado. O diagnóstico registrado é que o conjunto motor e encoder chamado de "esquerdo" no firmware (motor nos GPIO 14/32, encoder nos GPIO 21/22) está fisicamente à **direita** (ver [7.10](07-firmware-esp32.md#710-versões-do-firmware)). A correção usada na prova foi feita na ground station, não na fiação.

## 4.3 Distribuição dos componentes e torre de eletrônica

| Nível | Componentes |
|---|---|
| Chassi | Motores NXT na frente, rodízio esférico atrás. O espaço entre o chassi e a torre ficou livre na versão final |
| Primeiro piso da torre | Raspberry Pi em sua caixa, com as portas USB à esquerda. ESP32 em uma extensão traseira. Reguladores em um painel vertical à direita |
| Piso superior | Chave geral, distribuição de energia e miniprotoboard com a HW-627 |
| Frente | Caixa preta com a bateria; servos na face dianteira da caixa; pás |
| Topo | Mastro impresso com a câmera voltada para frente |

| Torre em montagem (10/12) | ESP32 na extensão traseira (11/12) |
|---|---|
| ![Torre com Raspberry Pi, caixa da bateria e mastro](assets/photos/montagem-06-torre.jpg) | ![ESP32 na extensão traseira da torre](assets/photos/montagem-09-esp32-extensao.jpg) |

Na montagem de 10/12, o ESP32 chegou a ficar abaixo do Raspberry Pi, entre o chassi e o primeiro piso ([foto](assets/photos/montagem-08-niveis-da-torre.jpg)). Na versão final, foi movido para a extensão traseira.

**Câmera.** A base da webcam está presa com fita ao disco do mastro ([foto](assets/photos/camera-vista-traseira.jpg)). Altura, avanço e inclinação não foram medidos. A distância `tz` medida pela AprilTag fica cerca de 2 cm acima da distância até a frente da lente, porque o centro óptico está dentro da câmera.

**Distribuição de massa.** Não há pesagem dos componentes, e o centro de gravidade não foi calculado. As fotografias mostram motores, servos, pás e bateria concentrados na frente, perto do eixo das rodas motrizes, o que favorece a aderência delas.

## 4.4 Mecanismo de coleta

### 4.4.1 Configuração final

O mecanismo tem **duas pás com rotações independentes**, cada uma movida por um servo MG996R por meio de uma biela. São **dois graus de liberdade atuados**, ambos rotacionais.

| Junta | Peça | Servo | Sinal no ESP32 | Limite lógico final | Posição ao ligar | Identificador MQTT |
|---|---|---|---|---|---|---|
| Q1 | Pá inferior | MG996R, lado direito | GPIO 18 | **0° a 90°** | 0° | `pa` |
| Q2 | Pá superior | MG996R, lado esquerdo | GPIO 19 | **0° a 45°** | 0° | `elevacao` |

Os limites estão no firmware (`Q1_MIN = 0, Q1_MAX = 90`; `Q2_MIN = 0, Q2_MAX = 45`) e são aplicados ao receber o comando e ao escrever no servo. O painel aceita de 0 a 180°; o ESP32 satura o valor recebido.

| Pá inferior: servo, biela e articulação | Pá superior: servo e biela |
|---|---|
| ![Servo e biela da pá inferior](assets/photos/mecanismo-biela-pa-inferior.jpg) | ![Servo e biela da pá superior](assets/photos/mecanismo-servo-pa-superior.jpg) |

### 4.4.2 Ângulo lógico × posição física

O **ângulo lógico** é o número enviado ao servo (`servo.write(q)`), convertido em pulsos de 500 µs (0°) a 2500 µs (180°). O **ângulo físico** da pá depende do encaixe do braço do servo e da geometria da biela. Não há sensor de posição: `q1` e `q2` na telemetria são os valores comandados.

O vídeo "Teste de Movimento 2" (11/12, 10:19) mostra a posição da pá em cada comando, anunciado em voz alta por quem operava:

![Posições das pás para diferentes valores de Q1 e Q2](assets/photos/mecanismo-posicoes-das-pas.jpg)

*Quadros de vídeo com o robô sobre um suporte. Rótulos acrescentados na documentação. A pá superior ainda tinha a forma reta, anterior ao ajuste final.*

| Comando | Posição observada | Inclinação aproximada |
|---|---|---|
| Q1 = 0 | Pá inferior na horizontal, rente ao piso | 0° |
| Q1 = 30 | Pá inferior levantada | ≈ 23° para cima |
| Q1 = máximo | Pá inferior na posição mais alta | ≈ 35° para cima |
| Q2 = 0 | Pá superior **aberta** (levantada) | ≈ 20° para cima |
| Q2 = 25 | Pá superior a meio curso | ≈ 11° para baixo |
| Q2 = máximo | Pá superior **fechada** sobre a inferior | ≈ 30° para baixo |

As inclinações foram estimadas sobre a imagem, sem correção de perspectiva. Servem para entender o sentido do movimento, não como calibração. O vídeo não mostra o valor numérico do "máximo"; no firmware final, ele corresponde a Q1 = 90 e Q2 = 45.

### 4.4.3 Sequência de operação

O vídeo da prova mostra o transporte e a soltura da peça; um teste no mesmo dia mostra a captura. A sequência de uso é:

1. **Preparar:** Q1 = 0 e Q2 = 0. A pá inferior fica rente ao piso e a superior, aberta.
2. **Aproximar:** avançar devagar até a peça ficar sobre a pá inferior ou entre as pás.
3. **Capturar:** aumentar Q2 para fechar a pá superior sobre a peça.
4. **Levantar:** aumentar Q1 para tirar a peça do piso, se necessário.
5. **Transportar:** dirigir com a pá superior fechada.
6. **Soltar:** baixar a pá inferior (Q1 = 0), abrir a superior (Q2 = 0) e **recuar**. A peça fica no piso.

![Sequência de transporte e soltura na competição](assets/photos/competicao-sequencia.jpg)

*Quadros de dois vídeos da competição, 11/12/2026, 14:53 e 14:54.*

Os ângulos exatos usados em cada passo da prova não foram registrados.

### 4.4.4 Acoplamento dos servos, eixos e articulações

| Item | Construção observada |
|---|---|
| Fixação dos servos | Abas de baixo no Suporte Servo Pá. Em cima, **cola quente** na caixa da bateria: a Travessa Servos do modelo não foi montada |
| Transmissão | Braço do servo → biela preta articulada por parafuso → pá. Não é acoplamento direto. A da pá inferior usa peças perfuradas de servo e cola quente |
| Pá superior | Gira em um eixo de madeira apoiado em duas colunas impressas |
| Pá inferior | Articulada na base das colunas, à frente do eixo das rodas |
| Batentes mecânicos | Nenhum identificado. Os limites são lógicos |

### 4.4.5 Evolução das pás

| Momento | Pá inferior | Pá superior |
|---|---|---|
| 10/12, montagem | Bandeja longa, com abas laterais e ponta em rampa | Lâmina reta e longa |
| 11/12, 11:17 | **Encurtada com arco de serra** | Lâmina reta |
| 11/12, 13:30 (último teste) | Curta | **Cortada e colada em segmentos**, formando uma curva que envolve a peça |
| 11/12, prova | Curta | Curva, com borda de cola quente e fita amarela |

![Corte da pá inferior em 11/12](assets/photos/ajuste-corte-pa-inferior.jpg)

Os modelos 3D originais, portanto, **não representam** as pás usadas na prova. Os motivos dos ajustes não foram registrados por escrito [A CONFIRMAR].

### 4.4.6 Presets

O painel oferece cinco presets (`HOME`, `READY`, `COLLECT`, `TRANSPORT`, `RELEASE`), traduzidos pelo `robo_agente.py`. Em 09/12 todos estavam em 90°/90°, sem calibração; com o firmware final, 90° em Q2 é saturado em 45°. Se não foram alterados depois, todos levariam a pá inferior ao alto e fechariam a superior. Os valores usados na prova não são conhecidos, porque o código do agente não está disponível.

## 4.5 Peças impressas em 3D e fixação

![Peças impressas do modelo](assets/cad/pecas-impressas.png)

*Peças do modelo 3D, geradas a partir dos STL. As escalas são diferentes entre si.*

| Peça | Fixação observada no robô | Arquivo em [`cad/stl/`](../cad/README.md) |
|---|---|---|
| Chassi | Motores NXT entre o corpo central e as laterais | `chassi-central`, `chassi-lateral-direita`, `chassi-lateral-esquerda` |
| Placas e colunas da torre | Encaixe e parafusos | `1-andar`, `2-andar`, `3-andar` |
| Mastro da câmera | Sobre a torre; câmera presa com fita | `torre-camera`, `bacia-camera` |
| Caixa da bateria | Sobre os motores, sem a tampa | `base-caixa-bateria`, `caixa-bateria`, `tampa-bateria` (não usada) |
| Suporte dos servos | Na frente do chassi | `suporte-servo-pa`, `travessa-servos` (não usada) |
| Colunas das pás | Na frente do chassi | `suporte-pa-direito`, `suporte-pa-esquerdo` |
| Pá inferior | Articulada; movida por biela | `pa-inferior`; **cortada** após a impressão |
| Pá superior | Eixo de madeira; movida por biela | `pa-superior`; **cortada e colada** após a impressão |

O material e os parâmetros de impressão usados no robô não foram registrados. As recomendações do projeto estão na [seção 6 das especificações](../ENG4061%20-%20especificacoes%20de%20montagem.md#6-recomendações-de-impressão).

Os vídeos de 10/12 mostram o acabamento das peças com alicate, chave de fenda e lixa A180 para ajustar furos e encaixes.

O robô só funcionou com adaptações improvisadas sobre essas peças. A [lista de adaptações](../ENG4061%20-%20especificacoes%20de%20montagem.md#8-do-modelo-ao-robô-real) compara modelo e robô real, item por item.

## 4.6 Conceito inicial × mecanismo construído

| Aspecto | Conceito inicial | Construído |
|---|---|---|
| Ferramenta | "Pá e vassoura": uma pá rotativa e uma vassoura com avanço e elevação | Duas pás articuladas (inferior e superior) |
| Graus de liberdade | 3 (`pa`, `avanco`, `elevacao`) | 2 (Q1, Q2) |
| Atuadores | 3 servos | 2 servos MG996R |
| Software | Agente de referência com planejador de trajetória das juntas, regiões proibidas e presets calibráveis (`rover/collector.py`) | Comandos diretos de ângulo e presets no `robo_agente.py`; limites no firmware |
| Interface | Painel "Pá e vassoura" com três juntas | Painel "Mecanismo de coleta" com duas juntas (alterado em 10/12/2026) |

Evidências: documento de estado ("O pré-projeto previa 3 graus de liberdade, mas o grupo decidiu usar só 2"); `JOINTS = ("pa", "avanco", "elevacao")` em [`rover/config.py`](../rover/config.py); painel em [`rover/ui/index.html`](../rover/ui/index.html). Os motivos da redução de 3 para 2 graus de liberdade não estão registrados [A CONFIRMAR].
