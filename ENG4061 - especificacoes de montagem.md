# ENG4061 – Robô de duas rodas: especificações de montagem

Versão do modelo: Onshape **ENG4061_chassi**, assembly *Assembly Chassi (2 Rodas) - v1 (orelhas)*, estado de 12/12/2026.
Arquivos de impressão: [`cad/stl/`](cad/README.md), com o conteúdo do pacote **ENG4061 - robo completo.zip** (STLs em milímetros).

> **O robô real não ficou igual ao modelo.** Estas especificações descrevem o projeto em CAD. O robô que competiu em 11/12/2026 só funcionou com **gambiarras e outras adaptações** feitas durante a montagem e no próprio dia da prova: pás serradas e coladas, servos presos com cola quente, câmera e bateria presas com fita, uma peça impressa que não foi usada e suportes improvisados para a eletrônica. **Seguir só este documento não reproduz o robô da competição.** A [seção 8](#8-do-modelo-ao-robô-real) lista o que mudou.

![Robô real após a competição](docs/assets/photos/rover03-lateral-direita.jpg)

*Robô real, 11/12/2026, depois da prova.*

Documentos relacionados: [projeto mecânico](docs/04-projeto-mecanico.md) e [instruções de montagem do robô completo](docs/06-instrucoes-de-montagem.md), que incluem a parte elétrica e a calibração.

---

## 1. Peças

### 1.1 Peças impressas (23 arquivos, 25 peças)

![Peças impressas do modelo](docs/assets/cad/pecas-impressas.png)

*Imagem gerada a partir dos STL, sem escala comum entre as peças.*

| Grupo | Peça | Qtd | Tamanho aprox. (mm) |
|---|---|---|---|
| Chassi | Chassi central | 1 | 108 × 35 × 111 |
| | Chassi lateral direita | 1 | 72 × 35 × 38 |
| | Chassi lateral esquerda | 1 | 72 × 35 × 38 |
| Torre de eletrônica | 1º Andar | 1 | 150 × 72 × 39 |
| | 2º Andar (com 4 pilares de 50 mm) | 1 | 150 × 72 × 60 |
| | 3º Andar | 1 | 107 × 72 × 7 |
| Bateria | Base Caixa Bateria | 1 | 62 × 162 × 17 |
| | Caixa Bateria | 1 | 62 × 162 × 37 |
| | Tampa Bateria | 1 | 62 × 162 × 4,5 |
| Câmera | Torre Câmera | 1 | 27 × 36 × 42 |
| | Bacia Câmera | 1 | Ø56 × 12 |
| Pás | Suporte Servo Pá | 1 | 22 × 56 × 20 |
| | Travessa Servos | 1 | 30 × 90 × 10,5 |
| | Suporte Pá Direito | 1 | 35 × 55 × 79 |
| | Suporte Pá Esquerdo | 1 | 35 × 55 × 79 |
| | Pá Inferior (caçamba) | 1 | 132 × 26 × 72 |
| | Pá Superior (tampa) | 1 | 162 × 27 × 62 |
| | Eixo Pá Inferior (Ø8) | 1 | Ø8 × 94 |
| | Eixo Pá Superior (Ø8) | 1 | Ø8 × 95 |
| Transmissão | Horn Servo | **2** | 24 × 14 × 4 |
| | Braço do eixo da pá | **2** | 24 × 13 × 4 |
| | Biela Pá Superior | 1 | 30,5 × 8 × 2 |
| | Biela Pá Inferior | 1 | 45,5 × 8 × 3 |

### 1.2 Peças compradas (não impressas)

- 2× servo **MG996R** (manipulador das pás)
- 2× motor **Lego NXT** (tração)
- Rodas 56 × 26 mm
- Roda boba traseira (não definida no modelo; no robô real, um rodízio esférico metálico)
- Eletrônica: Raspberry Pi 3B, ESP32, driver DRV8833 (placa HW-627), 4× reguladores LM2596, câmera USB, bateria 3S

O modelo previa bateria 3S com BMS. No robô foi usada uma LiPo FLOUREON 3S de 4500 mAh, e nenhum BMS foi identificado nas fotografias. A lista completa está em [3. Lista de componentes](docs/03-lista-de-componentes.md).

---

## 2. Padrões de furo usados no modelo

| Furo no modelo | Função |
|---|---|
| Ø4,4 – Ø4,7 | Passagem de M4 (parafuso atravessa, com porca) |
| Ø4,6 + escareado Ø8,6 | Passagem de M4 escareado (Bacia da câmera) |
| Ø3,5 – Ø3,6 | Furo-guia: M4 rosqueado direto no plástico |
| Ø3,8 | Furo-guia: M4 rosqueado direto no chassi |
| Ø4,0 | Passagem de M4 justa (chassi / 1º andar) – se apertar, passar broca de 4,2 mm |
| Ø3,5 | Pivôs das bielas: passagem de M3 com folga (junta gira livre) |
| Ø3,4 | Passagem de M3 |
| Ø2,5 | Furo-guia: M3 rosqueado direto no plástico |
| Ø2,7 | Passagem de M2,5 (Raspberry Pi) |
| Ø8,5 | Furo das pás/suportes para eixo Ø8 (0,5 mm de folga) |
| Ø5,8 | Encaixe do Horn na estria do servo MG996R (~5,9 mm), sob pressão |

---

## 3. Parafusos por ligação

Quantidades **do projeto**. Os parafusos realmente usados no robô não foram inventariados, e algumas destas ligações não existiram nele ([seção 8](#8-do-modelo-ao-robô-real)).

### 3.1 M4

| Ligação | Qtd | Parafuso | Fixação |
|---|---|---|---|
| 1º Andar → Chassi central | 11 | M4×16 | porca |
| Suportes Pá Direito/Esquerdo → Chassi (furos laterais) | 2 | M4×16 | porca |
| Furo central: Suporte Servo Pá + Chassi + Suportes Pá | 1 | M4×20 | porca |
| Servo MG996R → Suporte Servo Pá (abas de baixo) | 4 | M4×20 | porca |
| Servo MG996R → Travessa Servos (abas de cima) | 4 | M4×20 | porca |
| Travessa Servos → pilares dos Suportes Pá | 2 | M4×12 | rosca no plástico |
| Laterais do chassi (aba de baixo) → Chassi central | 4 | M4×10 | rosca no chassi |
| Lateral → Motor NXT → parede do chassi | 4 | M4×25 | rosca no chassi |
| Traseira do motor NXT → Chassi | 2 | M4×30 | rosca no chassi |
| Suporte Servo Pá → parede frontal do chassi (2 furos de baixo) | 2 | M4×45 | porca |
| Base Caixa Bateria → Chassi | 3 | M4×55 (ou M4×60) | porca |
| Torre Câmera → 3º Andar | 4 | M4×16 | porca + arruela |
| Bacia Câmera → Torre Câmera | 2 | **M4×16 escareado (DIN 7991)** | rosca no plástico |

### 3.2 M3

| Ligação | Qtd | Parafuso | Fixação |
|---|---|---|---|
| Tampa Bateria → Caixa Bateria | 4 | M3×12 | rosca no plástico |
| Base Caixa Bateria → Caixa Bateria (por baixo) | 4 | M3×10 | rosca no plástico |
| Pivôs da pá superior (Horn↔Biela, Biela↔Braço) | 2 | M3×12 | porca autotravante + 2 arruelas |
| Pivôs da pá inferior (Horn↔Biela, Biela↔Braço) | 2 | M3×16 | porca autotravante + 2 arruelas |
| Horn Servo → eixo do servo | 2 | parafuso que vem com o MG996R | + arruela M3 |

### 3.3 M2,5

| Ligação | Qtd | Parafuso | Fixação |
|---|---|---|---|
| Raspberry Pi 3 → 2º Andar (furos 58 × 49 mm) | 4 | M2,5×10 | porca |

### 3.4 Lista de compras

| Item | Qtd |
|---|---|
| M4×10 | 4 |
| M4×12 | 2 |
| M4×16 | 17 |
| M4×16 escareado (DIN 7991) | 2 |
| M4×20 | 9 |
| M4×25 | 4 |
| M4×30 | 2 |
| M4×45 | 2 |
| M4×55 (ou ×60) | 3 |
| Porca M4 | 31 |
| Arruela M4 | 31 (recomendado em todas as porcas sobre plástico) |
| M3×10 | 4 |
| M3×12 | 6 |
| M3×16 | 2 |
| Porca M3 autotravante (nylon) | 4 |
| Arruela M3 | 10 |
| M2,5×10 + porca | 4 |

---

## 4. Encaixes sem parafuso

- **1º → 2º Andar:** as 6 colunas do 1º andar entram nos vãos da base do 2º andar (0,25 mm de folga por lado).
- **2º → 3º Andar:** os 4 pilares do 2º andar (corpo 10 × 7,5 mm, 50 mm de altura) terminam num pino de 6 × 6 × 4 mm que entra no 3º andar; o 3º andar se apoia no degrau do pilar.
- **Pás nos eixos:** furos Ø8,5 nas pás, nos suportes e nos braços; eixos Ø8.

---

## 5. Ordem de montagem sugerida

Ordem para montar **conforme o modelo**. O símbolo 🔧 marca os passos em que o robô real foi diferente.

1. **Tração:** prender cada motor NXT entre o chassi central e a lateral correspondente (M4×10, M4×25 e M4×30). A lateral **direita** vai no motor direito, a **esquerda** no esquerdo. Colocar as rodas.
2. **Base da torre:** parafusar o 1º Andar no chassi central (11× M4×16).
3. 🔧 **Bateria:** montar Base + Caixa (M3×10), parafusar a Base no chassi (3× M4×55), colocar a bateria e fechar com a Tampa (M3×12). A bateria fica deitada de roda a roda.
4. **Suportes das pás:** parafusar Suporte Pá Direito e Esquerdo no chassi (M4×16 + o M4×20 central, que também prende o Suporte Servo Pá).
5. 🔧 **Servos:** colocar os dois servos lado a lado, com os eixos para fora. Prender as abas de baixo dos dois no Suporte Servo Pá e as abas de cima na Travessa Servos (M4×20, 4 em cada peça); fixar o Suporte Servo Pá na parede frontal (M4×45) e a Travessa nos pilares dos suportes (M4×12).
6. 🔧 **Pás:** passar o Eixo Pá Inferior pelos suportes e pela Pá Inferior, e o Eixo Pá Superior pela Pá Superior; colocar os Braços do eixo nas pontas.
7. 🔧 **Transmissão:** pressionar os Horns na estria dos servos (com o servo na posição central; com o firmware final, use a posição 0°, veja a nota abaixo) e prender com o parafuso do servo + arruela; montar as bielas nos pivôs (M3 + autotravante + arruelas). Apertar a autotravante até encostar e voltar ¼ a ½ volta, para a junta girar sem folga.
8. 🔧 **Eletrônica:** Raspberry Pi no 2º Andar (M2,5×10); encaixar o 2º Andar nas colunas do 1º e o 3º Andar nos pilares do 2º.
9. 🔧 **Câmera:** Torre Câmera no 3º Andar (4× M4×16 com porca e arruela), Bacia na Torre (2× M4×16 escareado), câmera na Bacia (abraçadeira pelos 4 furos do fundo).

**Posição dos servos no passo 7.** O firmware usado no robô leva os dois servos a 0° ao ligar e limita o curso a 0–90° (pá inferior) e 0–45° (pá superior). Monte os horns com os servos em 0°, a pá inferior rente ao piso e a superior aberta, como na [etapa 3 das instruções](docs/06-instrucoes-de-montagem.md#etapa-3--montagem-do-mecanismo-de-coleta).

---

## 6. Recomendações de impressão

- **2º Andar:** imprimir com os pilares **na vertical** e 3 ou mais perímetros.
- **Bielas, Horn Servo e Braço do eixo da pá:** 100% de preenchimento (parede de ~2,25 mm em volta dos furos).
- **Suporte Pá Direito:** 4 ou mais perímetros (parede fina em volta do furo-guia M4 do pilar).
- **Pás:** o furo do eixo é longo (62–72 mm); se o eixo travar, passar broca de 8,5 mm.
- **Horn Servo:** se não entrar na estria, passar broca de 6 mm; se ficar frouxo, reduzir o furo no modelo.
- Ao importar no fatiador, **não** converter unidades: os arquivos já estão em milímetros.

---

## 7. Pontos de atenção conhecidos

- **Colisão com a caixa da bateria:** em parte do giro dos servos, o pivô do horn bate na quina frontal da base da caixa da bateria (pá de cima: ~20–40° para trás a partir da posição do modelo; pá de baixo: ~110–125°). Limitar o ângulo dos servos no código do ESP32 ou chanfrar essa quina. O firmware final já limita os ângulos, mas a relação entre eles e os ângulos do modelo não foi medida: confira o curso à mão antes de energizar.
- **Travamento das pás no eixo:** as pás e os braços giram livres no eixo Ø8. É preciso travar (parafuso sem cabeça M3, cola, ou lado chato no eixo) para o servo transmitir torque.
- **Roda boba traseira:** não modelada; prevista embaixo do 1º Andar, na traseira. É onde fica o rodízio metálico do robô real.

---

## 8. Do modelo ao robô real

A montagem aconteceu em 10 e 11/12/2026, e a prova foi na tarde do dia 11. O modelo serviu de base: chassi, andares da torre, colunas das pás e suporte dos servos aparecem nas fotografias. O que não encaixou, não ficou pronto ou não funcionou foi resolvido com serra, cola quente e fita.

### 8.1 Adaptações identificadas

| Parte | No modelo | No robô da competição | Foto |
|---|---|---|---|
| Pá inferior | Caçamba inteira, 132 mm | **Encurtada com arco de serra** horas antes da prova | [corte](docs/assets/photos/ajuste-corte-pa-inferior.jpg) |
| Pá superior | Lâmina reta, 162 mm | **Cortada e colada em segmentos**, formando uma curva que envolve a peça; borda de cola quente e faixa de fita amarela | [frontal](docs/assets/photos/rover03-frontal.jpg) |
| Travessa Servos | Prende as abas de cima dos servos às colunas | **Não montada.** Os topos das colunas ficaram livres e os servos foram fixados com **cola quente** na caixa da bateria | [servo](docs/assets/photos/mecanismo-servo-pa-superior.jpg) |
| Eixo da pá superior | Impresso, Ø8 | **Haste de madeira** | [frontal](docs/assets/photos/rover03-frontal.jpg) |
| Transmissão da pá inferior | Horn, Biela e Braço impressos, unidos por parafusos | Disco redondo perfurado no servo, no lugar do Horn; biela unida com cola quente a um braço perfurado. Parecem acessórios comuns de servo | [biela](docs/assets/photos/mecanismo-biela-pa-inferior.jpg) |
| Bateria | Deitada dentro da caixa, com tampa parafusada | **Inclinada e parcialmente fora da caixa**, com fita e **sem tampa** | [frontal](docs/assets/photos/rover03-frontal.jpg) |
| Câmera | Presa à Bacia com abraçadeira | Base da webcam presa com **fita** | [câmera](docs/assets/photos/camera-vista-traseira.jpg) |
| Raspberry Pi | Parafusado no 2º Andar (M2,5) | Dentro da própria caixa, apoiado no andar, com fita | [lateral](docs/assets/photos/rover03-lateral-esquerda.jpg) |
| ESP32 | Sem suporte previsto | Placa improvisada atrás da torre; topo isolado com fita amarela | [extensão](docs/assets/photos/montagem-09-esp32-extensao.jpg) |
| Reguladores LM2596 | Sem suporte previsto | Colados em uma placa vertical na lateral | [painel](docs/assets/photos/reguladores-lm2596-painel.jpg) |
| Driver DRV8833 | Sem suporte previsto | Em miniprotoboard, sobre o 3º Andar | [superior](docs/assets/photos/rover03-superior.jpg) |
| Cabos | Não modelados | Soltos sobre a torre, presos por abraçadeira | [superior](docs/assets/photos/rover03-superior.jpg) |
| Furos e encaixes | Folgas da seção 2 | Ajustados com alicate, chave de fenda e lixa A180 | — |

Adaptações fora da mecânica:

- O robô girava ao contrário do comando. A correção foi feita **no painel**, invertendo as setas, e não no firmware ([7.10](docs/07-firmware-esp32.md#710-versões-do-firmware)).
- O chicote da bateria ficou com **as cores invertidas**: vermelho ligado a preto ([5.7.3](docs/05-projeto-eletrico.md#573-polaridade-do-conector-da-bateria)). Confira a polaridade com multímetro.

A tabela vem das fotografias e dos vídeos de 10 e 11/12/2026. O motivo de cada mudança não foi registrado, as medidas finais das pás não foram tiradas e o grupo não tem mais acesso ao robô. Podem existir adaptações que as imagens não mostram, principalmente na parte inferior.

### 8.2 Ao reproduzir

As soluções improvisadas bastaram para a prova, mas não são recomendadas como projeto:

1. Monte a **Travessa Servos**. Ela existe para dar aos servos o apoio que a cola quente substituiu.
2. Reprojete as pás na forma final. Os STL das pás são os **originais**, anteriores aos cortes; ajuste o comprimento com as peças da competição em mãos.
3. Trave pás e braços nos eixos (seção 7).
4. Acrescente ao modelo suportes para ESP32, reguladores e driver, e confira as medidas da bateria antes de imprimir a caixa.
5. Prenda a câmera com abraçadeira ou parafuso. Com fita, ela muda de ângulo e isso afeta a medida das AprilTags.
