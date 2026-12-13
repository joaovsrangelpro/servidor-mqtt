# Raspberry Pi do rover03

O agente que roda no robô é o `robo_agente.py`, instalado como serviço systemd `rover-agente` no Raspberry Pi 3B. **O código não está neste repositório**: ele ficou apenas no Pi, em `~/rover/`, e o grupo não tem mais acesso ao robô. Nenhuma cópia foi encontrada no notebook. A documentação está em [docs/08-raspberry-pi.md](../docs/08-raspberry-pi.md).

| Arquivo | Situação |
|---|---|
| [`rover.env.example`](rover.env.example) | Modelo de configuração, somente com placeholders |
| `robo_agente.py` | Indisponível |
| `instalar_pi.sh` | Indisponível |
| `rover-agente.service` | Indisponível |
| `segue_tag.py`, `teste_apriltag.py`, `calibrar_camera.py` | Indisponível |
| `calibracao.npz` | Indisponível. Refazer a calibração ao reproduzir |

Para reproduzir o robô, é preciso reescrever o agente a partir da descrição em [8](../docs/08-raspberry-pi.md), [10](../docs/10-comunicacao-mqtt.md) e [12](../docs/12-navegacao-autonoma.md).

## Se o Raspberry Pi ou o cartão SD for recuperado

Copie os arquivos a partir da raiz do repositório (o Pi pede a senha do usuário):

```bash
scp <usuario>@robotica1.local:'~/rover/{robo_agente.py,instalar_pi.sh,rover-agente.service,rover.env.exemplo,calibracao.npz}' raspberry_pi/
scp <usuario>@robotica1.local:'~/SegueTag/{segue_tag.py,teste_apriltag.py}' raspberry_pi/
```

**Não copie o `rover.env`**: ele contém a senha MQTT da equipe. Antes de versionar, confira que nenhum arquivo copiado contém a senha:

```bash
grep -rn -i "password\|senha" raspberry_pi/
```

O agente de referência deste repositório (`python -m rover agent`) não é usado no robô.
