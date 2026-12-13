# 12. Navegação autônoma

Anterior: [11. Visão computacional](11-visao-computacional.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [13. Instalação e configuração](13-instalacao-e-configuracao.md)

> **Situação: experimental.** A aproximação por AprilTag foi testada com comandos reais ao ESP32 e as **rodas no ar**. Na competição, segundo os integrantes, o robô **chegou ao primeiro alvo em modo autônomo e passou automaticamente para o modo manual**; o restante da prova foi manual. É uma única ocorrência, sem vídeo nem log dessa fase. Não houve missão autônoma completa.

A descrição abaixo vem do documento de estado do projeto (09/12/2026). O código correspondente (`robo_agente.py` e `segue_tag.py`) ficou no Raspberry Pi, ao qual o grupo não tem mais acesso (ver [pendências](PENDENCIAS_ENTREGA.md)). Por isso, os parâmetros não puderam ser conferidos no código, e a versão usada na prova pode diferir da descrita aqui.

O repositório também contém outro controlador autônomo, em `rover/agent.py` e `rover/navigation.py`, descrito em [`legado/NAVEGACAO.md`](legado/NAVEGACAO.md). Ele foi escrito para outro hardware e **não foi usado no robô final**.

## 12.1 O que a autonomia faz e o que não faz

| Faz (projeto do agente) | Não faz |
|---|---|
| Procura uma AprilTag girando no lugar | Não constrói mapa nem estima a posição global |
| Aproxima-se da tag por controle visual | Não planeja caminhos |
| Para a 25 cm e sinaliza `ARTEFATO_ENCONTRADO` | Não desvia de obstáculos (não há sensor de distância) |
| Vai até a tag de descarga, se `DESCARGA_TAG` estiver definida | Não coleta nem descarrega sozinho: as pás são do operador |

## 12.2 Sequência de estados

O diagrama de estados está em [2. Arquitetura do sistema](02-arquitetura-do-sistema.md).

1. **`BUSCA`**: gira a 0,5 rad/s por 0,6 s, pausa 0,6 s e repete. A pausa dá uma imagem parada ao detector. Uma tag candidata precisa aparecer em 3 quadros seguidos.
2. **`BUSCA_ARTEFATO`**: aproxima-se da tag mais próxima, ignorando as já coletadas e a de descarga. Com `cmd/target`, só vale a tag escolhida. Se a tag sumir por mais de 0,5 s, volta a `BUSCA`.
3. **`ARTEFATO_ENCONTRADO`**: para na distância-alvo, marca a tag como `ENCONTRADA` em `mission` e aguarda o operador.
4. **`COLETA`**: começa quando o operador passa para `MANUAL`. A coleta é teleoperada.
5. De volta a `AUTONOMO`, a tag passa a `COLETADA`. Com `DESCARGA_TAG`, o estado é `NAVEGACAO` até a tag de descarga, onde o robô para em `IDLE`. Sem ela, o robô retorna a `BUSCA`.

**Diferença na prova.** Na versão de 09/12, o robô esperava em `ARTEFATO_ENCONTRADO`, ainda em `AUTONOMO`, até o operador trocar o modo. Os integrantes relatam que, na prova, a passagem para `MANUAL` foi automática. O agente foi, portanto, alterado depois de 09/12. Um integrante confirma ter feito alterações no Pi por SSH, mas não se lembra de quais. O critério exato da troca não está documentado.

A marcação `COLETADA` decorre da troca de modo. Nenhum sensor confirma que a peça está nas pás.

## 12.3 Lei de controle

Com $t_x$ (lateral, positivo à direita) e $t_z$ (à frente) vindos da pose da tag, ambos suavizados por um filtro com fator 0,5:

$$
\theta = \operatorname{atan2}(t_x, t_z)
$$

$$
\omega = \operatorname{sat}_{\pm 0{,}8}\left(-1{,}5\,\theta\right)
$$

$$
v = \begin{cases}
0, & |\theta| \ge 0{,}25 \\
\max\left(0,\ \min\left(0{,}12;\ 0{,}3\,(t_z - 0{,}25)\right)\right), & |\theta| < 0{,}25
\end{cases}
$$

A chegada é declarada quando $|t_z - 0{,}25| \le 0{,}03$ m e $|\theta| < 0{,}25$ rad.

| Parâmetro | Valor | Função |
|---|---|---|
| Distância de parada | 0,25 m | Distância da câmera à tag |
| Tolerância de distância | 0,03 m | Critério de chegada |
| Ganho linear | 0,3 s⁻¹ | O `segue_tag.py` usa 0,8 |
| Velocidade linear máxima | 0,12 m/s | — |
| Ganho angular | 1,5 s⁻¹ | — |
| Velocidade angular máxima | 0,8 rad/s | — |
| Limiar de alinhamento | 0,25 rad (≈ 14°) | Acima dele, o robô só gira |
| Tempo até declarar perda da tag | 0,5 s | — |
| Envio ao ESP32 | 20 Hz | O watchdog do firmware é de 200 ms |

Os comandos `v` e `w` chegam ao ESP32, que calcula a velocidade de cada roda e fecha a malha com os encoders ([7. Firmware do ESP32](07-firmware-esp32.md)).

O robô nunca anda de ré nessa lei de controle: se passar do ponto por mais de 3 cm, fica parado sem declarar chegada, até a tag sair do campo de visão ou o operador intervir. Essa consequência foi deduzida das equações, não observada em teste.

## 12.4 Condições de segurança

- O agente recusa `AUTONOMO` se o ESP32 não estiver conectado.
- `cmd/stop` zera as rodas e volta a `MANUAL`/`IDLE`.
- A perda do broker zera as rodas e força `MANUAL`. A autonomia não volta sozinha.
- O watchdog do ESP32 para os motores se o agente travar.
- No painel, o botão **Manual** fica desabilitado em `NAVEGACAO` e `BUSCA_ARTEFATO`. Para interromper nessas fases, use a **parada de emergência**.

`cmd/stop` é um comando de software e depende da rede. Ele não substitui um corte físico de energia.

## 12.5 Situação da validação

| Função | Evidência | Nível |
|---|---|---|
| Detecção da tag, distância e ângulo no Pi | Teste em bancada; distância conferida com trena | Validado em bancada |
| Seguidor (`segue_tag.py`) com o ESP32 | Testado com as rodas no ar | Parcialmente validado |
| Primeira tentativa de seguir a tag no dia da prova | Registro das 10:22 de 11/12: o modo autônomo não seguia a tag | Falhou; corrigido depois |
| Modo autônomo com ground station, câmera e tag | Vídeo "Teste Modo Autônomo 1" (11/12, 10:30): robô no suporte, câmera na mão, tag sobre a mesa | Parcialmente validado |
| Sequência de estados do agente por MQTT | Broker local, ESP32 falso e robô simulado | Parcialmente validado |
| Aproximação no chão até o alvo | Relato dos integrantes: funcionou uma vez, na prova. Sem vídeo, log ou medida da distância final | Parcialmente validado |
| Passagem automática para `MANUAL` no alvo | Relato dos integrantes: funcionou uma vez, na prova | Parcialmente validado |
| Ida até a descarga por tag | Sem registro | Implementado, mas não validado |
| Missão autônoma completa na arena | Só o primeiro alvo foi autônomo | Não concluído |

![Teste do modo autônomo com o robô suspenso e a câmera na mão](assets/photos/teste-autonomo-bancada.jpg)

*Teste de 11/12/2026. O robô está sobre um suporte verde e a câmera é movida à mão diante da tag. O teste mostra o sistema reagindo, mas **não é uma aproximação**: o robô não se desloca em relação à tag.*

## 12.6 O que falta para uma autonomia confiável

Uma aproximação bem-sucedida mostra que o conceito funciona, mas não mede a repetibilidade. Falta:

1. Ajustar a distância de parada à posição real de coleta das pás.
2. Ajustar ganhos e velocidades no chão, com o robô no peso final.
3. Medir a distância entre rodas, hoje estimada em 0,12 m. Ela afeta diretamente a velocidade de giro.
4. **Esclarecer e corrigir o sentido de giro.** Com o firmware V3, o robô gira ao contrário do `w` recebido. A ground station compensa isso só na teleoperação ([9.5](09-ground-station.md#95-teleoperação)); o agente, na versão de 09/12, mandava `w` direto ao ESP32, sem compensação. Pela lei de controle acima, um giro invertido afasta a tag do centro em vez de alinhá-la. O teste com as rodas no ar não revela esse problema.

   **Explicação mais provável para o sucesso na prova: o sinal de `w` foi corrigido no agente, por SSH, no próprio dia.** Os indícios:

   - às 10:22 de 11/12, o grupo registrou que o modo autônomo **não estava seguindo a tag**;
   - o diagnóstico daquele momento foi o giro invertido, com a sugestão de trocar o sinal de `w` só no modo autônomo, dentro do `robo_agente.py`;
   - um integrante confirma ter alterado o Pi por SSH;
   - as setas do painel continuaram corretas com a compensação ligada. Se a correção tivesse sido no firmware, elas teriam ficado invertidas.

   Nada disso comprova a mudança, porque o código não está disponível. Também é possível que o alvo já estivesse quase à frente, dentro do limiar de 14°, e exigisse pouca correção de rumo. **Ao reescrever o agente para este firmware, inverta o sinal de `w` no modo autônomo** e confira com as rodas no ar.
5. Repetir a aproximação a várias distâncias e ângulos, registrando vídeo e log.
6. Definir `DESCARGA_TAG`, se a área de descarga tiver uma tag. Na prova, a área era delimitada por fita vermelha.

Prioridades e justificativas estão em [17. Limitações e trabalhos futuros](17-limitacoes-e-trabalhos-futuros.md).
