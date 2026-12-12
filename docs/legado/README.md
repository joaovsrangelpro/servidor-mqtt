# Documentação legada: agente e firmware de referência

Os documentos desta pasta foram escritos em 23/11/2026 para o **agente de referência** (`rover/agent.py`, `rover/navigation.py`, `rover/drive.py` etc.) e para o **firmware de referência** (`firmware/esp32/`). Esse software foi desenvolvido antes da divulgação do contrato oficial e para um hardware genérico (protocolo serial com CRC, três juntas, intertravamento e sensor frontal).

**Ele não foi usado no rover03.** No robô construído rodam:

- o firmware V3 em [`firmware/rover03_v3/`](../../firmware/rover03_v3/) (ver [07-firmware-esp32.md](../07-firmware-esp32.md));
- o agente `robo_agente.py` no Raspberry Pi (ver [08-raspberry-pi.md](../08-raspberry-pi.md));
- deste repositório, somente a ground station (`python -m rover station`) e o `yolo_gs.py`.

Os documentos foram mantidos sem alteração de conteúdo porque descrevem código que continua no repositório, é coberto pelos testes automatizados e serve de base para a simulação (`./scripts/simulate.sh`).

| Documento | Assunto |
|---|---|
| [README_SOFTWARE_REFERENCIA.md](README_SOFTWARE_REFERENCIA.md) | README original do repositório: simulação, agente de referência e ensaio de vídeo |
| [RELATORIO_IMPLEMENTACAO.md](RELATORIO_IMPLEMENTACAO.md) | Relatório da implementação de referência e matriz de homologação de 23/11 |
| [MQTT.md](MQTT.md) | Interface MQTT implementada em `rover/contract.py` (ainda válida para a ground station) |
| [SERIAL.md](SERIAL.md) | Protocolo serial com CRC do firmware de referência (**não** é o do rover03) |
| [NAVEGACAO.md](NAVEGACAO.md) | Navegação e visão do agente de referência |
| [CONTROLE_SEGURANCA.md](CONTROLE_SEGURANCA.md) | Controle, calibração e segurança do agente de referência |
| [HARDWARE_PENDENTE.md](HARDWARE_PENDENTE.md) | Parâmetros físicos que o perfil de referência exigiria |
