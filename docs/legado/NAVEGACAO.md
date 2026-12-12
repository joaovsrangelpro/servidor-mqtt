# Navegação e visão

`Drive` estima a pose pela média das rodas esquerda e direita e integra deslocamento e giro pelo ângulo médio do intervalo. Configure a origem de odometria, orientação inicial, os pontos de busca e a zona de descarga na mesma referência da arena. A odometria deriva com escorregamento, diferenças de tração e raio efetivo. A arquitetura atual usa AprilTag para distância e direção relativas e odometria para a volta. A arena não forneceu posições globais das tags para o estimador.

## Sequência

| Fase | Ação |
|---|---|
| Busca | Varrer nos pontos configurados e selecionar um artefato estável que o manifesto permite |
| Trânsito | Seguir o alvo visual com correção de direção |
| Alinhamento e aproximação | Parar o avanço quando o erro angular cresce. Usar o alcance da tag associada ou sensor frontal quando alinhado |
| Identificação | Zerar a tração e emitir identificação válida uma vez por tag ou trilha |
| Coleta | Posicionar pá e vassoura, executar passos configurados e aguardar sensor ou confirmação local |
| Transporte | Recolher o mecanismo e voltar ao destino por odometria |
| Descarga e retorno | Executar `RELEASE`, voltar a `HOME` e reiniciar a busca |

O sensor frontal veta avanço na zona próxima a obstáculo. Sem alcance frontal válido, a autonomia mantém o avanço parado. A perda momentânea de um alvo interrompe o avanço e volta à busca depois do timeout. A perda de percepção, excesso de tempo em uma fase e pausa ou fim de rodada desarmam a autonomia. A ground station sinaliza a exigência de modo autônomo durante `NAVEGACAO` e `BUSCA_ARTEFATO`. O operador pode assumir o modo manual fora dessas fases, inclusive durante a descarga, ou parar a qualquer momento.

## Visão

A captura permite OpenCV e Picamera2. A configuração do modelo corresponde ao checkpoint local `ENG4061_modelo_best.pt`. O arquivo `data.yaml` do ZIP lista 32 rótulos, enquanto o checkpoint carregado expõe 30. `dado-preto` e `haste preta` aparecem somente no ZIP e têm variantes com sublinhado no checkpoint. As cinco variantes `cilindro_*` mapeiam para `cilindro`. As famílias `anel_*`, `dado_*` e `haste_*` aguardam confirmação junto à taxonomia oficial. O rótulo e a confiança aparecem nas imagens anotadas. O filtro temporal e a supressão de caixas sobrepostas limitam duplicatas.

AprilTags usam `solvePnP` com IPPE Square e intrínsecos da câmera. A pose 3D permanece expressa no sistema da câmera. Distância horizontal e direção usadas para aproximação aplicam os deslocamentos `x_m`, `y_m` e o ângulo horizontal `yaw_rad` de montagem. Use a câmera nivelada ou estenda a transformação extrínseca quando houver inclinação relevante. Reprojeção com erro acima de 3 px invalida a pose. O sistema só associa uma tag quando o centro de uma única tag válida cai dentro da caixa. Uma tag sem detecção de objeto não gera mensagem de pontuação.

`config/camera-calibration.example.json` descreve o formato. Calibre na resolução de captura e em distâncias de trabalho, confira os sinais do alinhamento e verifique o tamanho físico da borda externa da tag. O teste de visão usa um marcador sintético com calibração conhecida e uma imagem real do dataset.
