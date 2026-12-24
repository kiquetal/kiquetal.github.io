# LinkedIn Post: Who sets the clock under WSL2 (Windows Time, chrony and a 3-hour trap)

> 📷 **Image to upload**: `assets/2026-12-20-wsl2-clock-who-sets-it-en.png` (Spanish: `assets/2026-12-20-wsl2-clock-who-sets-it-es.png`)
> (before and after: two programs setting the clock, versus Windows as the only setter). No machine names in it.
> Checked 24 Dec 2026: the EN image is 820x909 and the ES image is 820x933, both identical to the copies the blog serves. Use EN with the English post and ES with the Spanish post. Alt text: "Before: Windows Time stopped and chrony fights WSL's time daemon, 2 to 4 s off. After: Windows Time on NTP, chrony only measures, 1 to 3 ms off."

> ⚠️ **LinkedIn formatting rule**: LinkedIn does NOT support Markdown and collapses single line breaks. Everything below the "READY TO POST" marker uses a BLANK LINE between every block and `▸` as manual bullets. Copy it verbatim, keep the blank lines, do not re-wrap.

> ⛔ **Before posting**
> ▸ Merge order followed: Oracle VM post, then "WSL2 as an always-on server", then this one. Post the always-on LinkedIn text first, then this one a few days later.
> ▸ The blog post must be published (`draft: false`, merged to `master`) and the link checked before you post.
> ▸ No hostnames, IPs or machine names in the post or the image.

> 📣 **Amplification**: full bilingual write-up at https://kiquetal.dev/blog/2026-12-20-wsl2-clock-who-sets-it

---
## ✅ READY TO POST — English (copy verbatim, keep blank lines)

My WSL2 server was 2 to 4 seconds off, and chrony logged "System clock interference detected" 2,779 times in 24 hours. 🕰️

The API stores times in UTC and closes sessions after 3 hours, so a wrong clock breaks real behavior. Here is what was going on. 👇

▸ Two programs were setting the same clock. WSL makes the Linux clock follow Windows. My chrony in Ubuntu also set it. They fought.

▸ Windows was not helping. The Windows Time service was set to Manual and was stopped, so Windows never synced at all.

▸ After I started it, 0.22 s stayed for 20 minutes. Standalone Windows defaults correct the clock about once an hour.

The fix was on Windows, not in Ubuntu:

▸ Windows Time on Automatic, NTP from time.cloudflare.com, poll every 64 s, UpdateInterval 100, FrequencyCorrectRate 2 (the values Microsoft lists for high accuracy).

▸ chrony in Ubuntu with -x, so it only measures and never sets the clock.

Result over a few minutes: 1 to 3 ms off NTP, and no interference message in the next 15 minutes.

One trap: timedatectl under WSL also moved the clock by the zone offset, 3 hours for me. Set the zone with a symlink and put useWindowsTimezone=false in /etc/wsl.conf.

Limits, honestly: one machine, one WSL version, a few minutes of measurement, not days.

The rule I took from it: one clock, one setter. Under WSL, fix the time on Windows.

Full write-up with the settings table, the commands and a check you can run:

👉 https://kiquetal.dev/blog/2026-12-20-wsl2-clock-who-sets-it

#WSL2 #Windows11 #Linux #NTP #chrony #Homelab #DevOps #SRE

---
## ✅ READY TO POST — Español (copiar tal cual, mantener líneas en blanco)

Mi servidor WSL2 estaba 2 a 4 segundos desviado, y chrony registró "System clock interference detected" 2.779 veces en 24 horas. 🕰️

La API guarda las horas en UTC y cierra sesiones a las 3 horas, así que un reloj incorrecto rompe comportamiento real. Esto es lo que pasaba. 👇

▸ Dos programas ajustaban el mismo reloj. WSL hace que el reloj de Linux siga a Windows. Mi chrony en Ubuntu también lo ajustaba. Peleaban entre sí.

▸ Windows tampoco ayudaba. El servicio Windows Time estaba en Manual y detenido, así que Windows nunca sincronizaba.

▸ Después de iniciarlo, 0,22 s se mantuvo durante 20 minutos. Los valores por defecto de Windows autónomo corrigen el reloj más o menos una vez por hora.

La solución estaba en Windows, no en Ubuntu:

▸ Windows Time en Automático, NTP desde time.cloudflare.com, sondeo cada 64 s, UpdateInterval 100, FrequencyCorrectRate 2 (los valores que Microsoft lista para alta precisión).

▸ chrony en Ubuntu con -x, para que solo mida y nunca ajuste el reloj.

Resultado durante unos minutos: 1 a 3 ms de diferencia con NTP, y sin mensajes de interferencia en los siguientes 15 minutos.

Una trampa: timedatectl bajo WSL también movió el reloj por el desfase de la zona, 3 horas en mi caso. Configura la zona con un enlace simbólico y pon useWindowsTimezone=false en /etc/wsl.conf.

Límites, con honestidad: una máquina, una versión de WSL, unos minutos de medición, no días.

La regla que me quedó: un reloj, un solo que lo ajusta. Bajo WSL, arregla la hora en Windows.

El artículo completo, con la tabla de ajustes, los comandos y una verificación que puedes correr:

👉 https://kiquetal.dev/blog/2026-12-20-wsl2-clock-who-sets-it

#WSL2 #Windows11 #Linux #NTP #chrony #Homelab #DevOps #SRE
