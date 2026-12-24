---
title:
  en: 'WSL2 as an Always-On Server: Idle Timeouts, a Boot Task and Tailscale Unattended Mode'
  es: 'WSL2 Como Servidor Siempre Encendido: Tiempos de Inactividad, una Tarea de Arranque y Tailscale Desatendido'
excerpt:
  en: 'I run an API in Ubuntu on WSL2 on a Windows 11 mini PC. Out of the box WSL stops when idle, nothing starts after a reboot, and a power cut left Tailscale offline. These are the four Windows-side settings that fixed it.'
  es: 'Corro una API en Ubuntu sobre WSL2 en un mini PC con Windows 11. De fábrica WSL se detiene cuando está inactivo, nada arranca tras un reinicio y un corte de luz dejó a Tailscale sin conexión. Estos son los cuatro ajustes del lado de Windows que lo arreglaron.'
date: 2026-12-20
tags: ['wsl2', 'windows', 'homelab', 'tailscale', 'ssh', 'linux']
draft: false
---

<div class="lang-en">

I moved an API from my laptop to a Windows 11 mini PC that stays on at home. The
services run in Ubuntu on WSL2 with systemd. WSL is built for a developer who sits
at the keyboard, not for a server, so two things went wrong in the first week: WSL
stopped by itself, and nothing came back after a power cut.

This post covers only the Windows side, including how to log in over SSH with keys only. The
Oracle VM setup (keys-only SSH, Tailscale and a Cloudflare tunnel) is in
[the Oracle VM post](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel), and I
do not repeat it. The clock problem has its own post:
[Who sets the clock under WSL2](/blog/2026-12-20-wsl2-clock-who-sets-it). Hostnames,
IPs and IDs are left out on purpose.

**Decision record**

- **Goal:** the Ubuntu services start after a reboot or a power cut, with nobody logged in.
- **Constraints:** one Windows 11 mini PC at home, Windows kept as the host OS, no paid software.
- **Decision:** fix it from the Windows side. WSL idle timeouts off, a boot task that starts the distro, no sleep on AC power, and Tailscale in unattended mode.
- **Main risk I accept:** the services depend on Windows and its updates. A Windows restart takes everything down for a few minutes.

**Contents**

- [What I tested and what I did not](#tested)
- [Problem 1: WSL stops when idle](#idle)
- [Problem 2: nothing starts after a reboot](#boot)
- [Problem 3: Tailscale offline after a power cut](#tailscale)
- [Problem 4: reaching it over SSH, keys only](#ssh)
- [What this does not solve](#limits)
- [Traps](#traps)
- [Fact-check & resources](#fact-check)

![The four Windows-side settings: idle timeouts, boot task, no sleep on AC power, Tailscale unattended mode](/blog/2026-12-20-wsl2-always-on-server/wsl2-always-on-server-en.png)

<a id="tested"></a>

## What I tested and what I did not

| Part | Tested on the real machine |
|---|---|
| `.wslconfig` idle timeouts set to `-1` | yes |
| Boot task that starts the distro with nobody logged in | yes (Windows restart, services back in about 4 minutes) |
| No sleep or hibernate on AC power | yes |
| Tailscale unattended mode after a power cut | yes (it was the failure that led to this setting) |
| Asking each SSH server what it accepts, and the keys-only drop-in on Ubuntu in WSL | yes (18 Dec 2026) |
| Admin key file with its permissions, and the three client aliases (which `sshd` answers each one, host key fingerprint, `scp`) | yes (20 Dec 2026) |
| Windows `KbdInteractiveAuthentication no` and `AllowUsers`, with a scheduled task that restored the file | yes (20 Dec 2026, see Problem 4) |
| Leaving the Windows server on keys only | **no** (I restored the original, it still accepts passwords) |
| A mixed-case account name against a lowercase `AllowUsers` pattern | **no** (my account is lowercase) |
| Behavior after a long Windows Update restart cycle | **no** |

<a id="idle"></a>

## Problem 1: WSL stops when idle

WSL shuts a distro down when nothing is running in it, and shuts the whole virtual
machine down a little later. A server with no open session counts as idle. The
setting lives in `.wslconfig` in your Windows user folder:

```ini
[general]
instanceIdleTimeout=-1

[wsl2]
vmIdleTimeout=-1
```

Microsoft documents `-1` for `instanceIdleTimeout` (the default is 15000 ms). Its page
lists only the default, 60000 ms, for `vmIdleTimeout`. I use `-1` for both, and the
machine stayed up. Back up the old file first. Systemd in the distro is a
separate switch, `[boot] systemd=true` in `/etc/wsl.conf`.

<a id="boot"></a>

## Problem 2: nothing starts after a reboot

WSL starts a distro when someone runs `wsl`. After a reboot with nobody logged in,
nothing runs it, so Ubuntu and every service in it stay down.

The fix is a scheduled task at startup that starts the distro and keeps one
process alive in it, so the distro never counts as idle:

```powershell
$action    = New-ScheduledTaskAction -Execute 'wsl.exe' -Argument '-d Ubuntu --exec /bin/sleep infinity'
$trigger   = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) `
               -LogonType S4U -RunLevel Highest
$settings  = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) `
               -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable
Register-ScheduledTask -TaskName 'WSL Always On' -Action $action -Trigger $trigger `
  -Principal $principal -Settings $settings -Force
```

`S4U` runs the task as your user without a stored password and without a login
session. Add `-AllowStartIfOnBatteries -DontStopIfGoingOnBatteries` if the machine
has a battery.

Also turn off sleep and hibernate on AC power. Mine was set to sleep after 5
minutes:

```powershell
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
```

I checked it with a real restart. Windows restarted at 23:23, and WSL and all
services were back at 23:27 with nobody logged in.

<a id="tailscale"></a>

## Problem 3: Tailscale offline after a power cut

After a power cut on 18 Dec 2026, the machine came back but I could not reach it.
The Tailscale client on Windows sat in "NoState / Tailscale is starting" and `ssh`
timed out. Tailscale on Windows waits for a user to log in unless you tell it
otherwise:

```powershell
& "$env:ProgramFiles\Tailscale\tailscale.exe" set --unattended
```

To undo it: `tailscale set --unattended=false`.

<a id="ssh"></a>

## Problem 4: reaching it over SSH, keys only

A server nobody can log in to is not useful, and one that accepts passwords is a
risk. Here the Windows host and the Ubuntu inside WSL are **two separate SSH
servers**, each with its own settings. Turning passwords off on one does not change
the other. Tailscale already limits who can reach either, but keys only is worth
setting on both.

**What I found on 18 Dec 2026.** I asked each server what it accepts, without
sending any password:

```bash
ssh -o BatchMode=yes -o PreferredAuthentications=password -o PubkeyAuthentication=no <host> true
```

The Windows server answered `Permission denied (publickey,password,keyboard-interactive)`.
The Ubuntu server answered `Permission denied (publickey)`. If the list contains
`password` or `keyboard-interactive`, that server still accepts passwords.

**Windows (OpenSSH Server).**

- A user in the Administrators group is read from
  `C:\ProgramData\ssh\administrators_authorized_keys`, not from
  `~\.ssh\authorized_keys`. Microsoft's page says the same.
- That file must be accessible only by `SYSTEM` and `Administrators`. Otherwise
  `sshd` ignores it silently and keeps asking for a password:

```powershell
icacls $env:ProgramData\ssh\administrators_authorized_keys /inheritance:r /grant "SYSTEM:F" /grant "Administrators:F"
```

- Settings go in `C:\ProgramData\ssh\sshd_config`, **above** any `Match` block. A
  line placed below `Match Group administrators` applies only to that group.
- Restart with `Restart-Service sshd`, and keep one working session open while you
  test.

**Ubuntu in WSL.** Use a drop-in file and leave the main file alone:

```bash
sudo tee /etc/ssh/sshd_config.d/10-keys-only.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
EOF
sudo systemctl restart ssh
```

Ubuntu reads the drop-in files first, and the **first** value found for a setting
wins. A file that sorts earlier, such as `50-cloud-init.conf` on cloud images, can
still say `PasswordAuthentication yes`. Check the active value with
`sudo sshd -T | grep -iE 'passwordauth|kbdinteractive|permitroot'`.

**Three aliases on the client.** The aliases live only in the client's
`~/.ssh/config`. The important part is which `sshd` answers each one:

```text
# Windows host (administration): the Windows sshd
Host win-host
    HostName <windows-tailscale-name>
    User <windows-user>
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes

# Ubuntu in WSL: Ubuntu's own sshd, on its own Tailscale node
Host wsl-ubuntu
    HostName <wsl-tailscale-name>
    User <linux-user>
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes

# Ubuntu in WSL through the Windows sshd: the fallback
Host wsl-via-windows
    HostName <windows-tailscale-name>
    User <windows-user>
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes
    RequestTTY yes
    RemoteCommand wsl -d Ubuntu
```

I first had only the Windows host and the `RemoteCommand` alias, and I called the
second one "the WSL alias". It was not. It logs in through the **Windows** `sshd`
and then starts Ubuntu, so the keys-only settings I had put on Ubuntu did not apply
to it. I only saw this on 20 Dec 2026, when I asked each alias which server
answered:

| Alias | Server that answered |
|---|---|
| `win-host` | `OpenSSH_for_Windows_9.5` |
| `wsl-via-windows` | `OpenSSH_for_Windows_9.5` |
| `wsl-ubuntu` | `OpenSSH_10.2p1 Ubuntu` |

You can ask the same way, without logging in:

```bash
ssh -v -o BatchMode=yes -o PreferredAuthentications=none <alias> true 2>&1 | grep -m1 'remote software version'
```

Before trusting the Ubuntu node the first time, I compared its host key with the one
read inside Ubuntu (through the Windows route). The fingerprints matched.

With `wsl-ubuntu`, `ssh`, `scp` and `ssh wsl-ubuntu <command>` work normally.
With `wsl-via-windows` they do not: `RemoteCommand` means you cannot add a command
after the alias, and SSH refuses with `Cannot execute command-line and remote
command`. Use it only as a fallback when the Ubuntu node's Tailscale is down. To run
one command in WSL through Windows, use `ssh win-host wsl -d Ubuntu -- <command>`.
`IdentitiesOnly yes` avoids `Too many authentication failures` when an agent holds
many keys.

**Optional: Tailscale addresses only.** The Windows firewall rule for SSH can accept
port 22 only from the Tailscale range:

```powershell
Set-NetFirewallRule -Name sshd -RemoteAddress 100.64.0.0/10
```

If you lose access, reset it with `Set-NetFirewallRule -Name sshd -RemoteAddress Any`.

**What I tested on the Windows server (20 Dec 2026).** Microsoft's page says the only
authentication methods in Windows OpenSSH are `password` and `publickey`, and it
lists `KbdInteractiveAuthentication` as not available. On my build
(`OpenSSH_9.5p2 for Windows`) that did not match what I saw. I changed the live
`sshd_config`, restarted `sshd` and asked what the server offers after each step:

| Setting above the `Match` block | What the server offered |
|---|---|
| Stock file | `publickey,password,keyboard-interactive` |
| `PasswordAuthentication no` only | `publickey,keyboard-interactive` |
| plus `KbdInteractiveAuthentication no` | `publickey` only, and key login still worked |

So `sshd -t` accepted `KbdInteractiveAuthentication no`, and it was the line that
removed the last password path. With only `PasswordAuthentication no`, a password
can still be typed through keyboard-interactive.

`AllowUsers` was enforced: with `AllowUsers someoneelse` my key login was refused.
With `AllowUsers KIQUETAL` (upper case) the lower-case account `kiquetal` still
logged in, so on this build the match ignored case in that direction. Microsoft
says account names must be lowercase. My account name is already lowercase, so I
could not test a mixed-case account against a lowercase pattern.

I ran each step from a scheduled task that restored the original file by itself a
few minutes later, so a bad line could not lock me out. At the end the file was
identical to the original and the test tasks were deleted. **The server is back to
accepting passwords.** Turning them off for good is a one-line decision I have not
taken yet.

**Which `sshd` protects which path.** The Windows `sshd` still accepts passwords on my
machine, and `wsl-via-windows` and `win-host` both go through it. Ubuntu's own
`sshd` already offers only `publickey` (`sshd -T` shows `passwordauthentication no`,
`kbdinteractiveauthentication no` and `permitrootlogin no`), and only `wsl-ubuntu`
uses it. So keys only has to be set on the Windows `sshd` too, as long as an alias
goes through it.

<a id="limits"></a>

## What this does not solve

- **A Windows restart is an outage.** Everything is back in about 4 minutes, but it is not high availability. Set active hours so Windows Update does not restart it at a bad time.
- **The Windows host is part of the attack surface.** A flaw in Windows or its OpenSSH server affects the services in WSL too.
- **No UPS.** A power cut still stops the machine. This only makes the recovery automatic.
- **WSL is not a security boundary for your data.** Do not rely on it to isolate the services from Windows.

<a id="traps"></a>

## Traps

| Symptom | Cause | Fix |
|---|---|---|
| Ubuntu is down after a reboot, nothing logged in | WSL starts only when something runs `wsl` | The boot task above |
| Services die some minutes after the last SSH session closes | Idle timeouts | `instanceIdleTimeout=-1` and `vmIdleTimeout=-1` |
| Machine unreachable after a power cut, Tailscale "starting" | Tailscale waits for a user login | `tailscale set --unattended` |

<a id="fact-check"></a>

## Fact-check & resources

Everything above ran on my machine. Where Microsoft's documents state a default,
this is what they say:

- WSL configuration: `instanceIdleTimeout` (default 15000 ms, `-1` disables) and, on Windows 11, `vmIdleTimeout` (default 60000 ms) are set in `.wslconfig`. Systemd is `[boot] systemd=true` in `/etc/wsl.conf`. [Advanced settings configuration in WSL](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
- Windows OpenSSH server: `administrators_authorized_keys` and its permissions, `password` and `publickey` as the only authentication methods, `KbdInteractiveAuthentication` listed as not available, and lowercase account names for `AllowUsers`. [OpenSSH Server configuration for Windows](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_server_configuration)
- Tailscale unattended mode on Windows: [Tailscale CLI, `set --unattended`](https://tailscale.com/kb/1080/cli)

I checked these pages on 20 Dec 2026. The WSL page documents `-1` only for
`instanceIdleTimeout`, and the Tailscale CLI page lists `--unattended` as Windows
only. I did not compare them against my exact Windows build, so if a value differs
on yours, trust your build's documentation.

</div>

<div class="lang-es">

Moví una API de mi laptop a un mini PC con Windows 11 que queda encendido en casa.
Los servicios corren en Ubuntu sobre WSL2 con systemd. WSL está pensado para un
desarrollador sentado frente al teclado, no para un servidor, así que en la primera
semana fallaron dos cosas: WSL se detuvo solo y nada volvió tras un corte de luz.

Este post cubre solo el lado de Windows, incluido cómo entrar por SSH solo con llaves. La
configuración de la VM de Oracle (SSH solo con llaves, Tailscale y un túnel de Cloudflare) está en
[el post de la VM de Oracle](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel)
y no la repito. El problema del reloj tiene su propio post:
[Quién ajusta el reloj bajo WSL2](/blog/2026-12-20-wsl2-clock-who-sets-it). Dejé
fuera nombres de host, IPs e IDs a propósito.

**Registro de decisión**

- **Objetivo:** que los servicios de Ubuntu arranquen tras un reinicio o un corte de luz, sin nadie con sesión iniciada.
- **Restricciones:** un mini PC con Windows 11 en casa, Windows como sistema anfitrión, sin software de pago.
- **Decisión:** arreglarlo desde el lado de Windows. Tiempos de inactividad de WSL desactivados, una tarea de arranque que inicia la distro, sin suspensión en corriente alterna y Tailscale en modo desatendido.
- **Riesgo principal que acepto:** los servicios dependen de Windows y sus actualizaciones. Un reinicio de Windows deja todo caído unos minutos.

**Contenido**

- [Qué probé y qué no](#probado)
- [Problema 1: WSL se detiene por inactividad](#inactividad)
- [Problema 2: nada arranca tras un reinicio](#arranque)
- [Problema 3: Tailscale sin conexión tras un corte de luz](#tailscale-es)
- [Problema 4: llegar por SSH, solo con llaves](#ssh-es)
- [Qué no resuelve esto](#limites)
- [Trampas](#trampas)
- [Verificación de datos y recursos](#verificacion)

![Los cuatro ajustes del lado de Windows: tiempos de inactividad, tarea de arranque, sin suspensión en corriente alterna, Tailscale desatendido](/blog/2026-12-20-wsl2-always-on-server/wsl2-always-on-server-es.png)

<a id="probado"></a>

## Qué probé y qué no

| Parte | Probado en la máquina real |
|---|---|
| Tiempos de inactividad de `.wslconfig` en `-1` | sí |
| Tarea de arranque que inicia la distro sin sesión iniciada | sí (reinicio de Windows, servicios de vuelta en unos 4 minutos) |
| Sin suspensión ni hibernación en corriente alterna | sí |
| Modo desatendido de Tailscale tras un corte de luz | sí (fue la falla que llevó a este ajuste) |
| Preguntar a cada servidor SSH qué acepta, y el drop-in de solo llaves en Ubuntu dentro de WSL | sí (18 dic 2026) |
| Archivo de llaves de administrador con sus permisos, y los tres alias del cliente (qué `sshd` responde a cada uno, huella de la llave de host, `scp`) | sí (20 dic 2026) |
| `KbdInteractiveAuthentication no` y `AllowUsers` en Windows, con una tarea programada que restauraba el archivo | sí (20 dic 2026, ver Problema 4) |
| Dejar el servidor de Windows solo con llaves | **no** (restauré el original, aún acepta contraseñas) |
| Una cuenta con mayúsculas contra un patrón `AllowUsers` en minúsculas | **no** (mi cuenta está en minúsculas) |
| Comportamiento tras un ciclo largo de reinicio por Windows Update | **no** |

<a id="inactividad"></a>

## Problema 1: WSL se detiene por inactividad

WSL apaga una distro cuando no corre nada en ella, y apaga toda la máquina virtual
un poco después. Un servidor sin sesión abierta cuenta como inactivo. El ajuste
vive en `.wslconfig`, en la carpeta de tu usuario de Windows:

```ini
[general]
instanceIdleTimeout=-1

[wsl2]
vmIdleTimeout=-1
```

Microsoft documenta `-1` para `instanceIdleTimeout` (el valor por defecto es 15000 ms).
Su página lista solo el valor por defecto, 60000 ms, para `vmIdleTimeout`. Yo uso `-1`
en ambos y la máquina se mantuvo encendida. Haz copia del archivo anterior. Systemd dentro
de la distro es otro interruptor, `[boot] systemd=true` en `/etc/wsl.conf`.

<a id="arranque"></a>

## Problema 2: nada arranca tras un reinicio

WSL inicia una distro cuando alguien ejecuta `wsl`. Tras un reinicio sin nadie con
sesión, nada lo ejecuta, así que Ubuntu y todos sus servicios quedan caídos.

La solución es una tarea programada al arranque que inicia la distro y mantiene un
proceso vivo dentro, para que nunca cuente como inactiva:

```powershell
$action    = New-ScheduledTaskAction -Execute 'wsl.exe' -Argument '-d Ubuntu --exec /bin/sleep infinity'
$trigger   = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) `
               -LogonType S4U -RunLevel Highest
$settings  = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) `
               -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable
Register-ScheduledTask -TaskName 'WSL Always On' -Action $action -Trigger $trigger `
  -Principal $principal -Settings $settings -Force
```

`S4U` ejecuta la tarea como tu usuario sin guardar la contraseña y sin una sesión
de inicio. Agrega `-AllowStartIfOnBatteries -DontStopIfGoingOnBatteries` si la
máquina tiene batería.

Desactiva también la suspensión y la hibernación en corriente alterna. La mía
estaba configurada para suspender a los 5 minutos:

```powershell
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
```

Lo comprobé con un reinicio real. Windows reinició a las 23:23, y WSL y todos los
servicios estaban de vuelta a las 23:27 sin nadie con sesión.

<a id="tailscale-es"></a>

## Problema 3: Tailscale sin conexión tras un corte de luz

Tras un corte de luz el 18 de diciembre de 2026, la máquina volvió pero no pude
llegar a ella. El cliente de Tailscale en Windows quedó en "NoState / Tailscale is
starting" y `ssh` expiraba. Tailscale en Windows espera a que un usuario inicie
sesión, salvo que se le indique otra cosa:

```powershell
& "$env:ProgramFiles\Tailscale\tailscale.exe" set --unattended
```

Para deshacerlo: `tailscale set --unattended=false`.

<a id="ssh-es"></a>

## Problema 4: llegar por SSH, solo con llaves

Un servidor al que nadie puede entrar no sirve, y uno que acepta contraseñas es un
riesgo. Aquí el anfitrión Windows y el Ubuntu dentro de WSL son **dos servidores SSH
distintos**, cada uno con su propia configuración. Apagar las contraseñas en uno no
cambia el otro. Tailscale ya limita quién llega a cualquiera de los dos, pero solo
llaves conviene en ambos.

**Lo que encontré el 18 de diciembre de 2026.** Le pregunté a cada servidor qué
acepta, sin enviar ninguna contraseña:

```bash
ssh -o BatchMode=yes -o PreferredAuthentications=password -o PubkeyAuthentication=no <host> true
```

El servidor de Windows respondió `Permission denied (publickey,password,keyboard-interactive)`.
El servidor de Ubuntu respondió `Permission denied (publickey)`. Si la lista contiene
`password` o `keyboard-interactive`, ese servidor aún acepta contraseñas.

**Windows (OpenSSH Server).**

- A un usuario del grupo Administradores se le lee
  `C:\ProgramData\ssh\administrators_authorized_keys`, no
  `~\.ssh\authorized_keys`. La página de Microsoft dice lo mismo.
- Ese archivo debe ser accesible solo por `SYSTEM` y `Administrators`. Si no,
  `sshd` lo ignora en silencio y sigue pidiendo contraseña:

```powershell
icacls $env:ProgramData\ssh\administrators_authorized_keys /inheritance:r /grant "SYSTEM:F" /grant "Administrators:F"
```

- Los ajustes van en `C:\ProgramData\ssh\sshd_config`, **por encima** de cualquier
  bloque `Match`. Una línea debajo de `Match Group administrators` se aplica solo a
  ese grupo.
- Reinicia con `Restart-Service sshd` y mantén una sesión abierta mientras pruebas.

**Ubuntu en WSL.** Usa un archivo drop-in y deja intacto el archivo principal:

```bash
sudo tee /etc/ssh/sshd_config.d/10-keys-only.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
EOF
sudo systemctl restart ssh
```

Ubuntu lee primero los archivos drop-in, y gana el **primer** valor encontrado para
un ajuste. Un archivo que ordena antes, como `50-cloud-init.conf` en imágenes de
nube, aún puede decir `PasswordAuthentication yes`. Revisa el valor activo con
`sudo sshd -T | grep -iE 'passwordauth|kbdinteractive|permitroot'`.

**Tres alias en el cliente.** Los alias viven solo en el `~/.ssh/config` del cliente.
Lo importante es qué `sshd` responde a cada uno:

```text
# Anfitrión Windows (administración): el sshd de Windows
Host win-host
    HostName <nombre-tailscale-windows>
    User <usuario-windows>
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes

# Ubuntu en WSL: el sshd propio de Ubuntu, en su propio nodo de Tailscale
Host wsl-ubuntu
    HostName <nombre-tailscale-wsl>
    User <usuario-linux>
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes

# Ubuntu en WSL a través del sshd de Windows: el respaldo
Host wsl-via-windows
    HostName <nombre-tailscale-windows>
    User <usuario-windows>
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes
    RequestTTY yes
    RemoteCommand wsl -d Ubuntu
```

Al principio tenía solo el anfitrión Windows y el alias con `RemoteCommand`, y al
segundo lo llamaba "el alias de WSL". No lo era. Entra por el `sshd` de **Windows** y
después inicia Ubuntu, así que los ajustes de solo llaves que puse en Ubuntu no le
aplicaban. Lo noté recién el 20 de diciembre de 2026, cuando le pregunté a cada alias
qué servidor respondía:

| Alias | Servidor que respondió |
|---|---|
| `win-host` | `OpenSSH_for_Windows_9.5` |
| `wsl-via-windows` | `OpenSSH_for_Windows_9.5` |
| `wsl-ubuntu` | `OpenSSH_10.2p1 Ubuntu` |

Puedes preguntarlo igual, sin iniciar sesión:

```bash
ssh -v -o BatchMode=yes -o PreferredAuthentications=none <alias> true 2>&1 | grep -m1 'remote software version'
```

Antes de confiar en el nodo de Ubuntu por primera vez, comparé su llave de host con la
leída dentro de Ubuntu (por la ruta de Windows). Las huellas coincidieron.

Con `wsl-ubuntu`, `ssh`, `scp` y `ssh wsl-ubuntu <comando>` funcionan normalmente. Con
`wsl-via-windows` no: `RemoteCommand` impide agregar un comando después del alias, y
SSH se niega con `Cannot execute command-line and remote command`. Úsalo solo como
respaldo cuando el Tailscale del nodo de Ubuntu esté caído. Para ejecutar un comando en
WSL a través de Windows, usa `ssh win-host wsl -d Ubuntu -- <comando>`.
`IdentitiesOnly yes` evita `Too many authentication failures` cuando un agente tiene
muchas llaves.

**Opcional: solo direcciones de Tailscale.** La regla del firewall de Windows para
SSH puede aceptar el puerto 22 solo desde el rango de Tailscale:

```powershell
Set-NetFirewallRule -Name sshd -RemoteAddress 100.64.0.0/10
```

Si pierdes el acceso, restablécela con `Set-NetFirewallRule -Name sshd -RemoteAddress Any`.

**Lo que probé en el servidor de Windows (20 dic 2026).** La página de Microsoft dice
que los únicos métodos de autenticación en OpenSSH de Windows son `password` y
`publickey`, y lista `KbdInteractiveAuthentication` como no disponible. En mi
versión (`OpenSSH_9.5p2 for Windows`) eso no coincidió con lo que vi. Cambié el
`sshd_config` real, reinicié `sshd` y pregunté qué ofrece el servidor tras cada paso:

| Ajuste sobre el bloque `Match` | Lo que ofreció el servidor |
|---|---|
| Archivo original | `publickey,password,keyboard-interactive` |
| Solo `PasswordAuthentication no` | `publickey,keyboard-interactive` |
| más `KbdInteractiveAuthentication no` | solo `publickey`, y el login con llave siguió funcionando |

Así que `sshd -t` aceptó `KbdInteractiveAuthentication no`, y esa línea fue la que
quitó el último camino de contraseña. Con solo `PasswordAuthentication no`, aún se
puede escribir una contraseña por keyboard-interactive.

`AllowUsers` se aplicó: con `AllowUsers someoneelse` mi login con llave fue
rechazado. Con `AllowUsers KIQUETAL` (mayúsculas) la cuenta en minúsculas `kiquetal`
entró igual, así que en esta versión la coincidencia ignoró las mayúsculas en esa
dirección. Microsoft dice que los nombres de cuenta deben ir en minúsculas. Mi cuenta
ya está en minúsculas, así que no pude probar una cuenta con mayúsculas contra un
patrón en minúsculas.

Ejecuté cada paso desde una tarea programada que restauraba el archivo original por
sí sola unos minutos después, para que una línea mala no me dejara fuera. Al final el
archivo quedó idéntico al original y las tareas de prueba se borraron. **El servidor
volvió a aceptar contraseñas.** Apagarlas de forma definitiva es una decisión de una
línea que todavía no tomé.

**Qué `sshd` protege qué camino.** El `sshd` de Windows aún acepta contraseñas en mi
máquina, y tanto `wsl-via-windows` como `win-host` pasan por él. El `sshd` propio de
Ubuntu ya ofrece solo `publickey` (`sshd -T` muestra `passwordauthentication no`,
`kbdinteractiveauthentication no` y `permitrootlogin no`), y solo `wsl-ubuntu` lo
usa. Así que solo llaves hay que ponerlo también en el `sshd` de Windows, mientras
algún alias pase por él.

<a id="limites"></a>

## Qué no resuelve esto

- **Un reinicio de Windows es una caída.** Todo vuelve en unos 4 minutos, pero no es alta disponibilidad. Define las horas activas para que Windows Update no reinicie en un mal momento.
- **El anfitrión Windows es parte de la superficie de ataque.** Un fallo en Windows o en su servidor OpenSSH afecta también a los servicios en WSL.
- **Sin UPS.** Un corte de luz sigue apagando la máquina. Esto solo hace automática la recuperación.
- **WSL no es una frontera de seguridad para tus datos.** No cuentes con él para aislar los servicios de Windows.

<a id="trampas"></a>

## Trampas

| Síntoma | Causa | Solución |
|---|---|---|
| Ubuntu caído tras un reinicio, nadie con sesión | WSL arranca solo cuando algo ejecuta `wsl` | La tarea de arranque de arriba |
| Los servicios mueren unos minutos después de cerrar la última sesión SSH | Tiempos de inactividad | `instanceIdleTimeout=-1` y `vmIdleTimeout=-1` |
| Máquina inaccesible tras un corte de luz, Tailscale "starting" | Tailscale espera el inicio de sesión de un usuario | `tailscale set --unattended` |

<a id="verificacion"></a>

## Verificación de datos y recursos

Todo lo anterior corrió en mi máquina. Donde los documentos de Microsoft indican un
valor por defecto, esto es lo que dicen:

- Configuración de WSL: `instanceIdleTimeout` (por defecto 15000 ms, `-1` lo desactiva) y, en Windows 11, `vmIdleTimeout` (por defecto 60000 ms) se definen en `.wslconfig`. Systemd es `[boot] systemd=true` en `/etc/wsl.conf`. [Advanced settings configuration in WSL](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
- Servidor OpenSSH de Windows: `administrators_authorized_keys` y sus permisos, `password` y `publickey` como únicos métodos de autenticación, `KbdInteractiveAuthentication` listado como no disponible, y nombres de cuenta en minúsculas para `AllowUsers`. [OpenSSH Server configuration for Windows](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_server_configuration)
- Modo desatendido de Tailscale en Windows: [Tailscale CLI, `set --unattended`](https://tailscale.com/kb/1080/cli)

Revisé estas páginas el 20 de diciembre de 2026. La página de WSL documenta `-1`
solo para `instanceIdleTimeout`, y la del CLI de Tailscale lista `--unattended`
solo para Windows. No las comparé con mi versión exacta de Windows, así que si un
valor difiere en la tuya, confía en la documentación de tu versión.

</div>
