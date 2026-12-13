# Modelos 3D do rover03

As 23 peças impressas, em STL e em **milímetros** (25 unidades: o *Horn Servo* e o *Braço do eixo da pá* são impressos duas vezes). O GitHub mostra cada arquivo em 3D ao abri-lo.

Vêm do modelo Onshape **ENG4061_chassi**, assembly *Assembly Chassi (2 Rodas) - v1 (orelhas)*, no estado de 12/12/2026.

> **O modelo não é o robô final.** Várias peças foram cortadas, coladas, trocadas ou deixadas de fora na montagem real. Veja a [lista de adaptações](../ENG4061%20-%20especificacoes%20de%20montagem.md#8-do-modelo-ao-robô-real) antes de imprimir.

![Peças impressas do rover03](../docs/assets/cad/pecas-impressas.png)

*Imagem gerada a partir dos STL. As peças não estão na mesma escala.*

| Grupo | Arquivos em [`stl/`](stl/) |
|---|---|
| Chassi | [`chassi-central`](stl/chassi-central.stl), [`chassi-lateral-direita`](stl/chassi-lateral-direita.stl), [`chassi-lateral-esquerda`](stl/chassi-lateral-esquerda.stl) |
| Torre de eletrônica | [`1-andar`](stl/1-andar.stl), [`2-andar`](stl/2-andar.stl), [`3-andar`](stl/3-andar.stl) |
| Bateria | [`base-caixa-bateria`](stl/base-caixa-bateria.stl), [`caixa-bateria`](stl/caixa-bateria.stl), [`tampa-bateria`](stl/tampa-bateria.stl) |
| Câmera | [`torre-camera`](stl/torre-camera.stl), [`bacia-camera`](stl/bacia-camera.stl) |
| Pás | [`suporte-servo-pa`](stl/suporte-servo-pa.stl), [`travessa-servos`](stl/travessa-servos.stl), [`suporte-pa-direito`](stl/suporte-pa-direito.stl), [`suporte-pa-esquerdo`](stl/suporte-pa-esquerdo.stl), [`pa-inferior`](stl/pa-inferior.stl), [`pa-superior`](stl/pa-superior.stl), [`eixo-pa-inferior`](stl/eixo-pa-inferior.stl), [`eixo-pa-superior`](stl/eixo-pa-superior.stl) |
| Transmissão | [`horn-servo-2x`](stl/horn-servo-2x.stl), [`braco-do-eixo-da-pa-2x`](stl/braco-do-eixo-da-pa-2x.stl), [`biela-pa-superior`](stl/biela-pa-superior.stl), [`biela-pa-inferior`](stl/biela-pa-inferior.stl) |

Dimensões, parafusos, ordem de montagem e recomendações de impressão estão nas [especificações de montagem](../ENG4061%20-%20especificacoes%20de%20montagem.md).

Os arquivos são os do pacote original do grupo, apenas renomeados. As malhas foram verificadas em 12/12/2026: todas são fechadas, e as dimensões coincidem com a tabela das especificações. O arquivo editável (STEP ou link do Onshape) não está no repositório.
