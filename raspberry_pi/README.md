# Raspberry Pi do rover03

O agente que roda no robô é o `robo_agente.py`, instalado como serviço systemd `rover-agente` no Raspberry Pi 3B. **O código ainda não foi copiado para este repositório**: ele existe apenas no Pi, em `~/rover/`. A documentação está em [docs/08-raspberry-pi.md](../docs/08-raspberry-pi.md).

| Arquivo | Situação |
|---|---|
| [`rover.env.example`](rover.env.example) | Modelo de configuração, somente com placeholders |
| `robo_agente.py` | **Pendente**: copiar do Pi |
| `instalar_pi.sh` | **Pendente**: copiar do Pi |
| `rover-agente.service` | **Pendente**: copiar do Pi |
| `segue_tag.py`, `teste_apriltag.py`, `calibrar_camera.py` | **Pendente**: copiar do Pi / notebook |
| `calibracao.npz` | **Pendente**: copiar do Pi (não contém segredos) |

Para copiar, a partir da raiz do repositório no notebook (o Pi pede a senha do usuário):

```bash
scp <usuario>@robotica1.local:'~/rover/{robo_agente.py,instalar_pi.sh,rover-agente.service,rover.env.exemplo,calibracao.npz}' raspberry_pi/
scp <usuario>@robotica1.local:'~/SegueTag/{segue_tag.py,teste_apriltag.py}' raspberry_pi/
```

**Não copie o `rover.env`**: ele contém a senha MQTT da equipe. Antes de versionar, confira que nenhum arquivo copiado contém a senha:

```bash
grep -rn -i "password\|senha" raspberry_pi/
```

O agente de referência deste repositório (`python -m rover agent`) não é usado no robô.
