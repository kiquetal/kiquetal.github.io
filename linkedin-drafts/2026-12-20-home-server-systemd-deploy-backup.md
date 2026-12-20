# LinkedIn Post: Running a small API on a home server (systemd, deploy script, tested backup)

> 📷 **Image to upload**: `assets/2026-12-20-home-server-systemd-deploy-backup-en.png` (Spanish: `assets/2026-12-20-home-server-systemd-deploy-backup-es.png`)
> (four parts: keep it running, deploy, back up every night, know when a night is missed). No machine names in it.

> ⚠️ **LinkedIn formatting rule**: LinkedIn does NOT support Markdown and collapses single line breaks. Everything below the "READY TO POST" marker uses a BLANK LINE between every block and `▸` as manual bullets. Copy it verbatim, keep the blank lines, do not re-wrap.

> ⛔ **Before posting**
> ▸ Merge order: Oracle VM post, "WSL2 as an always-on server", the clock post, then this one.
> ▸ The blog post must be published (`draft: false`, merged to `master`) and the link checked before you post.
> ▸ No hostnames, IPs, tunnel IDs or monitor URLs in the post or the image.

> 📣 **Amplification**: full bilingual write-up at https://kiquetal.dev/blog/2026-12-20-home-server-systemd-deploy-backup

---
## ✅ READY TO POST — English (copy verbatim, keep blank lines)

My Quarkus API runs on a home server with no Kubernetes, no CI runner and no deploy tool. Just systemd, one shell script and a backup timer. 🏠

Here is the whole setup. 👇

▸ systemd keeps it alive. Restart=always with RestartSec=5 means that after a boot, if Postgres is not ready yet, the API fails, waits and tries again. No wait logic to write.

▸ Deploy is a short script: git merge --ff-only, build the jar, restart, then wait for the readiness endpoint. The build runs before the restart, so a failed build never touches the running API.

▸ The backup is a systemd timer at 03:30 with Persistent=true. If the machine was off at that time, it runs at the next boot. That setting matters on a server that can lose power.

▸ The script rejects an empty dump, keeps 14 days, and a second timer on my laptop pulls a copy every 6 hours.

▸ A push heartbeat to a monitor every 25 hours. If the timer never fires, the script cannot report anything, so only the silence raises the alert.

And the part I care about most: I restored a backup into an empty database and compared the row counts. Same numbers. Until you do that once, you have files, not backups.

Limits, honestly: there is no rollback, a deploy restarts the API, the backups are not encrypted, and I have not restored from the laptop copy yet. I also did not force a failed build to confirm the old API keeps running.

Full write-up with the unit file, the scripts and a table of what it does not cover:

👉 https://kiquetal.dev/blog/2026-12-20-home-server-systemd-deploy-backup

#systemd #Quarkus #PostgreSQL #Backup #Homelab #DevOps #SRE

---
## ✅ READY TO POST — Español (copiar tal cual, mantener líneas en blanco)

Mi API Quarkus corre en un servidor casero sin Kubernetes, sin runner de CI y sin herramienta de despliegue. Solo systemd, un script de shell y un timer de respaldo. 🏠

Esta es toda la configuración. 👇

▸ systemd la mantiene viva. Restart=always con RestartSec=5 significa que, tras un arranque, si Postgres aún no está listo, la API falla, espera y reintenta. No hay que escribir lógica de espera.

▸ El despliegue es un script corto: git merge --ff-only, compilar el jar, reiniciar y esperar el endpoint de disponibilidad. La compilación corre antes del reinicio, así que una compilación fallida nunca toca la API en marcha.

▸ El respaldo es un timer de systemd a las 03:30 con Persistent=true. Si la máquina estaba apagada a esa hora, corre en el siguiente arranque. Ese ajuste importa en un servidor que puede perder la luz.

▸ El script rechaza un volcado vacío, conserva 14 días, y un segundo timer en mi laptop trae una copia cada 6 horas.

▸ Un latido push a un monitor cada 25 horas. Si el timer nunca se dispara, el script no puede reportar nada, así que solo el silencio levanta la alerta.

Y lo que más me importa: restauré un respaldo en una base vacía y comparé los conteos de filas. Los mismos números. Hasta que lo haces una vez, tienes archivos, no respaldos.

Límites, con honestidad: no hay reversión, un despliegue reinicia la API, los respaldos no están cifrados y todavía no restauré desde la copia de la laptop. Tampoco forcé una compilación fallida para confirmar que la API vieja sigue en marcha.

El artículo completo, con el archivo de unidad, los scripts y una tabla de lo que no cubre:

👉 https://kiquetal.dev/blog/2026-12-20-home-server-systemd-deploy-backup

#systemd #Quarkus #PostgreSQL #Backup #Homelab #DevOps #SRE
