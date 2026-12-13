# 16. Resultados da competição

Anterior: [15. Testes e validação](15-testes-e-validacao.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [17. Limitações e trabalhos futuros](17-limitacoes-e-trabalhos-futuros.md)

A competição ocorreu em **11/12/2026**. Esta página separa o que foi confirmado, o que tem indício forte e o que é hipótese. A pontuação, a classificação e o número total de artefatos não constam do material disponível e não são informados.

O projeto também é apresentado em [vídeo](https://youtu.be/nCnAPGk_e5o).

## 16.1 Resumo

| Item | Resultado |
|---|---|
| Participação | O rover03 operou na arena: modo autônomo até o primeiro alvo e manual no restante |
| Coleta | **Uma peça da categoria `exotico`** |
| Transporte e descarga | Peça solta na área de descarga, registrado em vídeo |
| MQTT com o servidor oficial | Funcionou: estados atualizados e artefatos registrados |
| Câmera do robô na ground station | Funcionou |
| Câmera do robô no painel oficial | **Não funcionou** |
| Câmera da arena na ground station | **Não funcionou** |
| YOLO | Não usado |
| Navegação autônoma | **Funcionou até o primeiro alvo**, com passagem automática para o modo manual (relato dos integrantes). Não usada depois disso |

![Peça exótica entre as pás, na arena](assets/photos/competicao-captura.jpg)

*Competição, 11/12/2026, 14:53.*

## 16.2 Configuração utilizada

| Parte | Configuração |
|---|---|
| Robô | Montagem descrita em [4](04-projeto-mecanico.md), com bateria LiPo 3S |
| Firmware | V3 com limites de 90° e 45° (gravação a confirmar, ver [7.10](07-firmware-esp32.md#710-versões-do-firmware)) |
| Agente | `robo_agente.py`: `AUTONOMO` até o primeiro alvo, depois `MANUAL`. Alterado por SSH antes da prova; versão exata não disponível |
| Ground station | Este repositório, em um MacBook, com `--video` |
| Rede | `ARENA-5G`, operando em 2437 MHz |
| Servidor | `192.168.50.3`, MQTT na porta 1883 |

## 16.3 Estratégia

O grupo usou a **autonomia para chegar ao primeiro alvo**, com troca automática para o modo manual, e a **operação manual** para a coleta e todo o restante. A combinação é coerente com o estado do projeto naquele dia:

- a montagem final terminou poucas horas antes da prova, e a pá inferior foi cortada às 11:17;
- os testes de autonomia registrados antes da prova foram com o robô suspenso;
- o YOLO depende do estado `ARTEFATO_ENCONTRADO`, que só ocorre em modo autônomo, e nunca havia sido testado com o robô no chão;
- a teleoperação já havia funcionado no chão, com bateria, às 11:48 e às 13:30.

**O custo da escolha:** o contrato prevê autonomia também nas navegações seguintes. Pilotar em `NAVEGACAO` no modo `MANUAL` gera alerta para o juiz e penalidade de tempo, e sem o YOLO os bônus ligados à detecção não ficam acessíveis. As penalidades e os bônus efetivamente aplicados não foram informados.

## 16.4 O que funcionou

**Aproximação autônoma do primeiro alvo.** Segundo os integrantes, o robô chegou ao primeiro alvo em modo autônomo e passou sozinho para o modo manual. Foi a primeira aproximação autônoma no chão de que se tem registro, e é um relato: os vídeos disponíveis começam com a peça já presa. Os limites dessa evidência estão em [12.5](12-navegacao-autonoma.md#125-situação-da-validação) e [12.6](12-navegacao-autonoma.md#126-o-que-falta-para-uma-autonomia-confiável).

**Coleta, transporte e soltura.** Os vídeos das 14:53 e 14:54 mostram a peça vermelha presa entre as pás, o deslocamento até a área de descarga, delimitada por fita vermelha, a abertura das pás e o recuo, com a peça no piso.

![Sequência da peça na arena](assets/photos/competicao-sequencia.jpg)

Os integrantes confirmam que a região marcada com fita era a área de descarga. A pontuação atribuída não foi informada.

**Comunicação MQTT.** O robô e a ground station se conectaram ao broker oficial. Os estados foram atualizados e os artefatos coletados puderam ser registrados no sistema da competição.

**Vídeo local.** A imagem da câmera do robô chegou à ground station.

**Mecanismo de duas pás.** Com dois servos e sem sensores, o mecanismo prendeu, transportou e soltou a peça.

## 16.5 Análise das falhas de vídeo

Não há logs da station, do navegador, do MediaMTX nem do servidor referentes à prova. As conclusões abaixo vêm do código, do histórico de comandos do notebook e dos vídeos gravados no dia.

### Câmera da arena na ground station

**Causa provável: a URL da câmera não estava configurada na instância usada.**

| Indício | O que mostra |
|---|---|
| Histórico de comandos | As duas últimas inicializações da station contra o servidor oficial usaram `--config config/gs.lab.json` |
| `config/gs.lab.json` | Tem `"arena_url": null` |
| `showCamera()` em [`app.js`](../rover/ui/app.js) | Sem URL, retorna sem tentar carregar nada. O painel fica em "Fonte indisponível" |
| Vídeo das 11:48 | Mostra "Fonte indisponível", na porta 8081 |
| Vídeo das 13:31, já na sala da competição | Painel ainda na porta **8081**, a do `gs.lab.json` |
| `config/gs.local.json` | Tinha a URL correta e estava pronto, mas não aparece nas inicializações registradas |

Com essa configuração, a câmera **não poderia aparecer**, mesmo com a rede perfeita. O histórico não registra horários, então os integrantes precisam confirmar que aquela instância foi a usada na prova. Se não foi, as hipóteses passam a ser bloqueio da página em `iframe`, falha de WebRTC ou câmera inativa no servidor.

Um fator contribuiu: o painel mostra a mesma mensagem, "Fonte indisponível", para falta de configuração e para falta de vídeo.

### Câmera do robô no painel oficial

**Causa não comprovada.** O caminho tem quatro trechos, e os dois primeiros funcionavam:

```mermaid
flowchart LR
    classDef ok fill:#d4edda,stroke:#1e7e34,color:#000
    classDef q fill:#fff3cd,stroke:#b8860b,color:#000
    A["Robô → notebook<br/>UDP 5000"]:::ok --> B["MediaMTX local<br/>POV visível"]:::ok --> C["Sinalização WHIP<br/>HTTP 8889"]:::q --> D["Mídia WebRTC<br/>UDP 8189"]:::q --> E["Painel oficial"]:::q
```

| Hipótese | A favor | Contra |
|---|---|---|
| Botão **Ativar WHIP** não acionado | Nos vídeos das 11:48 e 13:31, a retransmissão aparece como "Desativada" | **Pouco provável**: um integrante se lembra de ter clicado uma vez, sem efeito aparente. O estado exibido não foi anotado |
| Mídia UDP 8189 bloqueada (firewall do notebook ou isolamento entre clientes do Wi-Fi) | A sinalização pode funcionar e a mídia falhar. É um problema comum em WebRTC | Sem teste registrado |
| Servidor anunciando um IP inacessível | Mesmo sintoma | Sem acesso à configuração do servidor |
| Instabilidade do Wi-Fi | Relatada pelo grupo | O MQTT e o vídeo local funcionaram |
| Endereço ou credencial errados | — | O `.env` tinha o servidor correto e foi carregado antes da última inicialização |

A retransmissão passou no teste automatizado com um servidor local e autenticação. Isso indica que o programa consegue publicar, mas não reproduz a rede da arena.

**O que faltou para diagnosticar:** anotar o estado mostrado ao lado do botão. "SDP aceito pelo servidor" sem "WebRTC conectado" indicaria bloqueio da mídia; "Resposta WHIP 401" indicaria credencial; "Desativada" indicaria que a retransmissão não foi iniciada.

## 16.6 Outras dificuldades

| Dificuldade | Efeito | Situação |
|---|---|---|
| Reset do hub USB do Raspberry Pi | Pode derrubar ESP32 e câmera ao mesmo tempo | Relatado; causa não identificada ([5.11](05-projeto-eletrico.md#511-problemas-de-interferência-e-alimentação-observados)) |
| Instabilidade do Wi-Fi | Perda de comunicação | Relatado; sem medições |
| Giro invertido | Comandos trocados | Contornado no painel, não no firmware |
| Pás longas demais | Ajuste mecânico no dia | Cortadas e remodeladas |
| Cores invertidas no chicote da bateria | Risco de ligação errada | Documentado; chicote não refeito |
| Pouco tempo de robô integrado | Primeiro teste no chão gravado às 11:48 do dia da prova | — |

## 16.7 Lições aprendidas

1. **Integrar mais cedo.** Os subsistemas funcionaram isolados, mas o primeiro registro do robô completo andando no chão é do dia da prova.
2. **Congelar a configuração.** Um comando único de inicialização para a prova, testado na véspera, evitaria usar o arquivo de bancada.
3. **Ensaiar com o servidor oficial.** O vídeo com destino externo precisa de um teste na rede real, com o painel dos juízes aberto.
4. **Guardar logs.** Sem registros, a falha do WHIP não pôde ser explicada.
5. **Corrigir na origem.** Compensar o giro no painel resolveu a teleoperação, mas deixou a autonomia dependente de outra correção, que não ficou documentada.
6. **Simplificar ajudou.** Reduzir o mecanismo de três para dois graus de liberdade tornou viável montá-lo e operá-lo a tempo.
7. **Dividir a tarefa entre autonomia e operador** funcionou. O robô se aproximou sozinho do primeiro alvo, e a coleta manual não dependeu do YOLO nem de ajuste fino da parada.
8. **Versionar o código do robô.** O agente ficou só no Raspberry Pi. Sem acesso ao robô, a versão usada na prova não pode ser revisada nem entregue.
