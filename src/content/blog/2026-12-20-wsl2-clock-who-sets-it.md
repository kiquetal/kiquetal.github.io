---
title:
  en: 'Who Sets the Clock Under WSL2: Windows Time, chrony and a 3-Hour Trap'
  es: 'Quién Ajusta el Reloj Bajo WSL2: Windows Time, chrony y una Trampa de 3 Horas'
excerpt:
  en: 'My WSL2 server was 2 to 4 seconds off and chrony logged 2,779 interference warnings in 24 hours. Two programs were setting the same clock. The fix was on Windows, and the offset dropped to 1 to 3 ms.'
  es: 'Mi servidor WSL2 estaba 2 a 4 segundos desviado y chrony registró 2.779 avisos de interferencia en 24 horas. Dos programas ajustaban el mismo reloj. La solución estaba en Windows y el desfase bajó a 1 a 3 ms.'
date: 2026-12-20
tags: ['wsl2', 'windows', 'ntp', 'chrony', 'homelab', 'linux']
draft: true
---

<div class="lang-en">

My API runs in Ubuntu on WSL2 on a Windows 11 mini PC. It stores times in UTC and
closes sessions after 3 hours, so a wrong clock breaks real behavior. On 19 Dec 2026
the machine was 2 to 4 seconds off, and the offset kept moving.

The cause was two programs setting the same clock. This post is about that, and
about where to fix it. The settings that keep WSL running after a reboot are in
[WSL2 as an always-on server](/blog/2026-12-20-wsl2-always-on-server). Hostnames,
IPs and IDs are left out on purpose.

**Decision record**

- **Goal:** one correct UTC clock for Ubuntu, Java and Postgres in WSL2.
- **Constraints:** Windows stays the host, chrony stays installed for monitoring, no paid software.
- **Decision:** Windows syncs by NTP and is the only setter. chrony in Ubuntu only measures.
- **Main risk I accept:** the fix depends on how WSL follows the Windows clock. A different WSL version could behave differently, and I did not test one.

**Contents**

- [What I tested and what I did not](#tested)
- [One clock, one setter](#clock)
- [Check it](#check)
- [What this does not solve](#limits)
- [Traps](#traps)
- [Fact-check & resources](#fact-check)

<a id="tested"></a>

## What I tested and what I did not

| Part | Tested on the real machine |
|---|---|
| w32time on NTP with a 64 s poll | yes (measured over a few minutes, not days) |
| chrony with `-x`, only measuring | yes (no interference message in the next 15 minutes) |
| Time zone by symlink and `useWindowsTimezone=false` | yes |
| A different WSL version | **no** |
| Behavior over several days | **no** |

<a id="clock"></a>

## One clock, one setter

![Before and after: Windows Time stopped and chrony fighting WSL's time daemon, versus Windows Time on NTP with chrony only measuring](/blog/2026-12-20-wsl2-clock-who-sets-it/wsl2-clock-who-sets-it-en.png)

The API stores times in UTC and closes sessions after 3 hours, so a wrong clock
breaks real behavior. On 19 Dec the machine was 2 to 4 seconds off, and the offset
kept moving.

There is one clock here, and it must have one setter. WSL makes the Linux clock
follow Windows through Hyper-V time, using its own time daemon outside the
distro. So the place to fix time is Windows:

```text
NTP server
   │  every 64 s
   ▼
Windows: w32time ──► Windows clock
                        │  Hyper-V time
                        ▼
WSL's own time daemon ──► the kernel clock that Ubuntu, Java and Postgres use
                              ▲
Ubuntu: chrony -x ── only measures it, never sets it
```

What was wrong:

| Symptom | Cause |
|---|---|
| Windows, and so WSL, drifted 2 to 4 s | The `w32time` service was Manual and Stopped. Windows did not sync at all |
| chrony logged "System clock interference detected" 2,779 times in 24 h | chrony in Ubuntu also set the clock and fought WSL's daemon |
| After I started `w32time`, 0.22 s stayed for 20 minutes | Windows' standalone defaults correct the clock about once an hour |

What I changed on Windows, in an elevated PowerShell:

| Setting | Before | After |
|---|---|---|
| `w32time` service | Manual, Stopped | Automatic, Running |
| NTP servers | `time.windows.com,0x9` | `time.cloudflare.com,0x8 time.windows.com,0x8` |
| `MinPollInterval` / `MaxPollInterval` | 10 / 15 (17 minutes to 9 hours) | 6 / 6 (64 s) |
| `UpdateInterval` | 360000 | 100 |
| `FrequencyCorrectRate` | 4 | 2 |

The last three are the values Microsoft documents for high-accuracy time. They go
under `HKLM:\SYSTEM\CurrentControlSet\Services\W32Time\Config`.

```powershell
Set-Service w32time -StartupType Automatic
Start-Service w32time
w32tm /config /manualpeerlist:"time.cloudflare.com,0x8 time.windows.com,0x8" /syncfromflags:manual /update
$k = 'HKLM:\SYSTEM\CurrentControlSet\Services\W32Time\Config'
Set-ItemProperty $k MinPollInterval 6
Set-ItemProperty $k MaxPollInterval 6
Set-ItemProperty $k UpdateInterval 100
Set-ItemProperty $k FrequencyCorrectRate 2
Restart-Service w32time
w32tm /resync /force
```

In Ubuntu, I stopped chrony from setting the clock. WSL's init looks like a
container to systemd, so the default chrony unit already adds `-x`. My setup script
had overridden that line, so chrony set the clock again. The override now keeps
`-x`:

```ini
# /etc/systemd/system/chrony.service.d/wsl.conf
[Service]
ExecStart=
ExecStart=!/usr/sbin/chronyd -n -x -F 1
```

I also removed a `makestep 1 -1` line from chrony's config.

**Result.** Offset against the NTP server, over a few minutes: +0.003, +0.001,
+0.001, -0.001, -0.001 s. No interference message in the next 15 minutes. The API,
web and tunnel stayed up.

**Time zone trap.** `timedatectl set-timezone` under WSL also moved the clock by
the zone offset (3 hours for me). Set the zone with a symlink instead, and stop WSL
from copying the Windows zone at every boot:

```bash
sudo ln -sf /usr/share/zoneinfo/<Your/Zone> /etc/localtime
echo '<Your/Zone>' | sudo tee /etc/timezone
printf '\n[time]\nuseWindowsTimezone=false\n' | sudo tee -a /etc/wsl.conf
```

<a id="check"></a>

## Check it

```bash
# Ubuntu: asks NTP and changes nothing
sudo chronyd -Q -t 12 "server time.cloudflare.com iburst"
```

```powershell
# Windows: Source and Last Successful Sync Time
w32tm /query /status
```

Do not trust "System time" in `chronyc tracking` once chrony runs with `-x`. It
never corrects, so that number only grows. Use `sudo chronyc`, because as a normal
user it may answer from WSL's daemon, and both listen on `127.0.0.1:323`.

<a id="limits"></a>

## What this does not solve

- **The measurement is short.** I measured over a few minutes, then watched for 15 minutes. I did not measure over days.
- **It depends on my WSL version.** I did not test others.
- **Other VMs and dual boot.** This is about one WSL2 distro on a Windows host that is always online.

<a id="traps"></a>

## Traps

| Symptom | Cause | Fix |
|---|---|---|
| `timedatectl` moved the clock by hours | Under WSL it also shifts the clock by the zone offset | Symlink for the zone, `useWindowsTimezone=false` |
| Registry commands failed over SSH | Inline PowerShell quoting broke them | Send a `.ps1` file instead of an inline command |

<a id="fact-check"></a>

## Fact-check & resources

Everything above ran on my machine. Sources for the settings:

- WSL configuration: `useWindowsTimezone` and the other `/etc/wsl.conf` options are described in [Advanced settings configuration in WSL](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
- Windows Time high-accuracy values: [Configuring systems for high accuracy](https://learn.microsoft.com/en-us/windows-server/networking/windows-time-service/configuring-systems-for-high-accuracy)

I checked these pages on 20 Dec 2026. The high-accuracy page lists the same four
values I set (MinPollInterval 6, MaxPollInterval 6, UpdateInterval 100,
FrequencyCorrectRate 2), and the WSL page lists `useWindowsTimezone` with default
`true`. I did not compare them against my exact Windows build, so if a value
differs on yours, trust your build's documentation.

</div>

<div class="lang-es">

Mi API corre en Ubuntu sobre WSL2 en un mini PC con Windows 11. Guarda las horas en
UTC y cierra sesiones a las 3 horas, así que un reloj incorrecto rompe
comportamiento real. El 19 de diciembre de 2026 la máquina estaba 2 a 4 segundos
desviada y el desfase seguía moviéndose.

La causa eran dos programas ajustando el mismo reloj. Este post trata de eso y de
dónde arreglarlo. Los ajustes que mantienen WSL en marcha tras un reinicio están en
[WSL2 como servidor siempre encendido](/blog/2026-12-20-wsl2-always-on-server).
Dejé fuera nombres de host, IPs e IDs a propósito.

**Registro de decisión**

- **Objetivo:** un solo reloj UTC correcto para Ubuntu, Java y Postgres en WSL2.
- **Restricciones:** Windows sigue como anfitrión, chrony sigue instalado para monitorear, sin software de pago.
- **Decisión:** Windows sincroniza por NTP y es el único que ajusta. chrony en Ubuntu solo mide.
- **Riesgo principal que acepto:** la solución depende de cómo WSL sigue el reloj de Windows. Otra versión de WSL podría comportarse distinto y no probé ninguna.

**Contenido**

- [Qué probé y qué no](#probado)
- [Un reloj, un solo que lo ajusta](#reloj)
- [Verifícalo](#verificar)
- [Qué no resuelve esto](#limites)
- [Trampas](#trampas)
- [Verificación de datos y recursos](#verificacion)

<a id="probado"></a>

## Qué probé y qué no

| Parte | Probado en la máquina real |
|---|---|
| w32time por NTP con sondeo de 64 s | sí (medido durante unos minutos, no días) |
| chrony con `-x`, solo midiendo | sí (sin mensajes de interferencia en los siguientes 15 minutos) |
| Zona horaria con enlace simbólico y `useWindowsTimezone=false` | sí |
| Otra versión de WSL | **no** |
| Comportamiento durante varios días | **no** |

<a id="reloj"></a>

## Un reloj, un solo que lo ajusta

![Antes y después: Windows Time detenido y chrony peleando con el daemon de hora de WSL, frente a Windows Time por NTP con chrony solo midiendo](/blog/2026-12-20-wsl2-clock-who-sets-it/wsl2-clock-who-sets-it-es.png)

La API guarda las horas en UTC y cierra sesiones a las 3 horas, así que un reloj
incorrecto rompe comportamiento real. El 19 de diciembre la máquina estaba 2 a 4
segundos desviada, y el desfase seguía moviéndose.

Aquí hay un solo reloj y debe tener un solo que lo ajuste. WSL hace que el reloj de
Linux siga a Windows mediante la hora de Hyper-V, con su propio daemon de hora fuera
de la distro. Por eso el lugar para arreglar la hora es Windows:

```text
Servidor NTP
   │  cada 64 s
   ▼
Windows: w32time ──► reloj de Windows
                        │  hora de Hyper-V
                        ▼
daemon de hora propio de WSL ──► el reloj del kernel que usan Ubuntu, Java y Postgres
                                    ▲
Ubuntu: chrony -x ── solo lo MIDE, nunca lo ajusta
```

Qué estaba mal:

| Síntoma | Causa |
|---|---|
| Windows, y por lo tanto WSL, se desviaba de 2 a 4 s | El servicio `w32time` estaba en Manual y Detenido. Windows no sincronizaba nunca |
| chrony registró "System clock interference detected" 2.779 veces en 24 h | chrony en Ubuntu también ajustaba el reloj y peleaba con el daemon de WSL |
| Tras iniciar `w32time`, 0,22 s se mantuvo durante 20 minutos | Los valores por defecto de Windows autónomo corrigen el reloj más o menos una vez por hora |

Lo que cambié en Windows, en un PowerShell elevado:

| Ajuste | Antes | Después |
|---|---|---|
| Servicio `w32time` | Manual, Detenido | Automático, En ejecución |
| Servidores NTP | `time.windows.com,0x9` | `time.cloudflare.com,0x8 time.windows.com,0x8` |
| `MinPollInterval` / `MaxPollInterval` | 10 / 15 (17 minutos a 9 horas) | 6 / 6 (64 s) |
| `UpdateInterval` | 360000 | 100 |
| `FrequencyCorrectRate` | 4 | 2 |

Los últimos tres son los valores que Microsoft documenta para hora de alta
precisión. Van en `HKLM:\SYSTEM\CurrentControlSet\Services\W32Time\Config`.

```powershell
Set-Service w32time -StartupType Automatic
Start-Service w32time
w32tm /config /manualpeerlist:"time.cloudflare.com,0x8 time.windows.com,0x8" /syncfromflags:manual /update
$k = 'HKLM:\SYSTEM\CurrentControlSet\Services\W32Time\Config'
Set-ItemProperty $k MinPollInterval 6
Set-ItemProperty $k MaxPollInterval 6
Set-ItemProperty $k UpdateInterval 100
Set-ItemProperty $k FrequencyCorrectRate 2
Restart-Service w32time
w32tm /resync /force
```

En Ubuntu, evité que chrony ajuste el reloj. El init de WSL parece un contenedor
para systemd, así que la unidad de chrony por defecto ya agrega `-x`. Mi script de
instalación había sobrescrito esa línea y chrony volvía a ajustar el reloj. Ahora la
sobrescritura conserva `-x`:

```ini
# /etc/systemd/system/chrony.service.d/wsl.conf
[Service]
ExecStart=
ExecStart=!/usr/sbin/chronyd -n -x -F 1
```

También quité una línea `makestep 1 -1` de la configuración de chrony.

**Resultado.** Desfase contra el servidor NTP, durante unos minutos: +0,003, +0,001,
+0,001, -0,001, -0,001 s. Sin mensajes de interferencia en los siguientes 15
minutos. La API, la web y el túnel siguieron arriba.

**Trampa de la zona horaria.** `timedatectl set-timezone` bajo WSL también movió el
reloj por el desfase de la zona (3 horas en mi caso). Configura la zona con un
enlace simbólico, y evita que WSL copie la zona de Windows en cada arranque:

```bash
sudo ln -sf /usr/share/zoneinfo/<Tu/Zona> /etc/localtime
echo '<Tu/Zona>' | sudo tee /etc/timezone
printf '\n[time]\nuseWindowsTimezone=false\n' | sudo tee -a /etc/wsl.conf
```

<a id="verificar"></a>

## Verifícalo

```bash
# Ubuntu: consulta NTP y no cambia nada
sudo chronyd -Q -t 12 "server time.cloudflare.com iburst"
```

```powershell
# Windows: Source y Last Successful Sync Time
w32tm /query /status
```

No confíes en "System time" de `chronyc tracking` cuando chrony corre con `-x`.
Nunca corrige, así que ese número solo crece. Usa `sudo chronyc`, porque como
usuario normal puede responder el daemon de WSL, y ambos escuchan en
`127.0.0.1:323`.

<a id="limites"></a>

## Qué no resuelve esto

- **La medición es corta.** Medí durante unos minutos y luego observé 15 minutos. No medí durante días.
- **Depende de mi versión de WSL.** No probé otras.
- **Otras máquinas virtuales y arranque dual.** Esto trata de una distro WSL2 en un anfitrión Windows siempre conectado.

<a id="trampas"></a>

## Trampas

| Síntoma | Causa | Solución |
|---|---|---|
| `timedatectl` movió el reloj varias horas | Bajo WSL también desplaza el reloj por el desfase de la zona | Enlace simbólico para la zona, `useWindowsTimezone=false` |
| Los comandos de registro fallaron por SSH | El entrecomillado de PowerShell en línea los rompió | Enviar un archivo `.ps1` en vez de un comando en línea |

<a id="verificacion"></a>

## Verificación de datos y recursos

Todo lo anterior corrió en mi máquina. Fuentes de los ajustes:

- Configuración de WSL: `useWindowsTimezone` y las otras opciones de `/etc/wsl.conf` se describen en [Advanced settings configuration in WSL](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
- Valores de alta precisión de Windows Time: [Configuring systems for high accuracy](https://learn.microsoft.com/en-us/windows-server/networking/windows-time-service/configuring-systems-for-high-accuracy)

Revisé estas páginas el 20 de diciembre de 2026. La página de alta precisión lista
los mismos cuatro valores que configuré (MinPollInterval 6, MaxPollInterval 6,
UpdateInterval 100, FrequencyCorrectRate 2), y la de WSL lista `useWindowsTimezone`
con valor por defecto `true`. No los comparé con mi versión exacta de Windows, así
que si un valor difiere en la tuya, confía en la documentación de tu versión.

</div>
