# 17. Limitações e trabalhos futuros

Anterior: [16. Resultados da competição](16-resultados-da-competicao.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [18. Solução de problemas](18-solucao-de-problemas.md)

Nada nesta página foi implementado. São propostas baseadas nos problemas observados.

## 17.1 Limitações conhecidas

| Área | Limitação |
|---|---|
| Autonomia | Uma única aproximação bem-sucedida no chão, por relato. Correção do giro provável, mas sem registro. Sem missão completa |
| YOLO | Não integrado à operação manual; pouco testado com peças reais |
| Vídeo | Sem publicação comprovada no servidor oficial |
| Energia | Bateria sem medição, tensões e destinos dos reguladores não registrados, chicote com cores invertidas, fusível não identificado |
| Comunicação | USB e Wi-Fi instáveis, sem causa comprovada |
| Mecânica | Montagem final com improvisos: pás serradas e coladas, servos com cola quente, câmera e bateria com fita, ângulos não calibrados ([lista de adaptações](../ENG4061%20-%20especificacoes%20de%20montagem.md#8-do-modelo-ao-robô-real)) |
| Reprodutibilidade | Código do agente indisponível, sem acesso ao robô; dataset do YOLO na versão 1, e não na 2, usada no treino; STL das pás sem os ajustes finais |

## 17.2 Indispensáveis para a confiabilidade

Em ordem de prioridade:

| # | Melhoria | Problema que resolve | Proposta | Como verificar |
|---|---|---|---|---|
| 1 | Versionar o agente do Pi | O robô não pode ser reproduzido nem revisado | Se o cartão SD for recuperado, copiar o `robo_agente.py` e os arquivos associados, sem o `rover.env`. Caso contrário, reescrever o agente a partir de [8](08-raspberry-pi.md) e [12](12-navegacao-autonoma.md) | Instalar em um cartão SD limpo só com o repositório |
| 2 | Refazer o chicote da bateria e instalar fusível | Risco de inversão de polaridade e de curto | Vermelho no positivo, preto no negativo, fusível junto à bateria | Multímetro em cada ponto |
| 3 | Corrigir o giro no firmware | Giro oposto ao comando, compensado fora do firmware | Gravar `historico/main_v3_correcao_lados.cpp` com os limites das pás e **desfazer a compensação do painel ao mesmo tempo**, além da do agente, se existir | `teste_giro.py` com rodas no ar e depois no chão |
| 4 | Separar as alimentações | Possível causa do reset do USB | Regulador dedicado ao Pi; ramo próprio para os servos, com folga para cerca de 5 A; terra em estrela | `vcgencmd get_throttled` e `dmesg` com as pás em movimento |
| 5 | Medir a bateria | LiPo pode descarregar demais sem aviso | Divisor no GPIO 34 para 12,6 V e faixa 3S no agente; alarme de célula | Comparar com multímetro |
| 6 | Um único perfil de competição | Station iniciada com o arquivo de bancada | Script de inicialização com configuração fixa e verificação de `arena_url` | Ensaio completo na véspera |
| 7 | Ensaiar o WHIP em rede real | Vídeo não chegou ao painel oficial | Testar com servidor em outra máquina; registrar o estado do painel; verificar UDP 8189 | Imagem visível no servidor e latência medida |
| 8 | Reduzir interferência | USB e Wi-Fi instáveis | Cabos de motor trançados e longe dos cabos USB; ferrites; cabos mais curtos | Repetir o teste de movimento contando desconexões |
| 9 | Conexões firmes | Mau contato dos encoders | Trocar a protoboard por placa soldada ou conectores com trava | Balançar os cabos com a telemetria aberta |
| 10 | Calibrar as pás | Ângulos e presets sem referência | Medir a posição física, definir presets reais e reprojetar as pás na forma final | Repetir a captura, por exemplo, 10 vezes por tipo de peça |

Os itens 3 e 6 são pequenos e eliminam os dois problemas mais bem explicados desta análise.

## 17.3 Importantes para a missão completa

| Melhoria | Proposta |
|---|---|
| Validar a autonomia | Depois do item 3: medir a distância entre rodas, ajustar ganhos no chão, testar a aproximação a várias distâncias e ângulos |
| Integrar o YOLO | Definir com a organização como registrar a detecção em operação manual; ampliar o dataset com fotos da própria câmera na iluminação da arena |
| Melhorar a câmera | Suporte rígido, altura e ângulo registrados, exposição fixa |
| Estabilizar a rede | Registrar sinal e quedas; considerar adaptador USB de 5 GHz ou outro modelo de Pi, se a rede permitir |
| Melhorar o painel | Mensagens diferentes para "sem URL" e "sem vídeo"; tratar respostas vazias; limitar o ângulo a 90° e 45° |
| Testes de integração | Testes automatizados do `robo_agente.py` com ESP32 simulado e broker local, executados a cada mudança |

## 17.4 Extensões opcionais

- Sensor de presença de peça entre as pás.
- Sensor de distância frontal.
- Comunicação Pi–ESP32 por UART nos GPIO, sem passar pelo hub USB.
- Sensor de corrente para detectar roda ou servo travado.
- Odometria publicada para reconstruir a trajetória.
- Gravação automática de vídeo e mensagens MQTT de cada rodada.
