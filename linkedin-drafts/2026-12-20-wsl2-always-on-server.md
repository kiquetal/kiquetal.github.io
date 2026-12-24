# LinkedIn Post: WSL2 as an always-on server (idle timeouts, boot task, Tailscale unattended)

> 📷 **Image to upload**: `assets/2026-12-20-wsl2-always-on-server-en.png` (Spanish: `assets/2026-12-20-wsl2-always-on-server-es.png`)
> (the four Windows-side settings). No machine names in it.
> Checked 24 Dec 2026: EN is 820x617, ES is 820x643, identical to the copies the blog serves. The restart caption was corrected to "Windows restarted at 23:23" to match the post. Use EN with the English post and ES with the Spanish post.

> ⚠️ **LinkedIn formatting rule**: LinkedIn does NOT support Markdown and collapses single line breaks. Everything below the "READY TO POST" marker uses a BLANK LINE between every block and `▸` as manual bullets. Copy it verbatim, keep the blank lines, do not re-wrap.

> ⛔ **Before posting**
> ▸ Merge order: Oracle VM post (done), then this one, then the clock post. Post this one first on LinkedIn, then the clock post a few days later.
> ▸ The blog post must be published (`draft: false`, merged to `master`) and the link checked before you post.
> ▸ No hostnames, IPs or machine names in the post or the image.

> 📣 **Amplification**: full bilingual write-up at https://kiquetal.dev/blog/2026-12-20-wsl2-always-on-server

---
## ✅ READY TO POST — English (copy verbatim, keep blank lines)

A power cut left my home server unreachable, even though the machine came back. 🔌

It is a Windows 11 mini PC running my API in Ubuntu on WSL2. WSL is built for a developer at the keyboard, not for a server. Here is what I changed on the Windows side. 👇

▸ WSL stops when idle. Fix: instanceIdleTimeout=-1 and vmIdleTimeout=-1 in .wslconfig.

▸ Nothing starts after a reboot, because WSL starts only when something runs wsl. Fix: a scheduled task at startup that runs wsl -d Ubuntu --exec sleep infinity, as S4U so no password is stored and nobody has to log in.

▸ The machine slept after 5 minutes on AC power. Fix: powercfg standby and hibernate timeouts at 0 on AC.

▸ Tailscale on Windows waits for a user to log in. After the power cut the client sat on "Tailscale is starting" and ssh timed out. Fix: tailscale set --unattended.

▸ SSH is two servers, not one. Windows OpenSSH and Ubuntu's sshd have separate settings. Ubuntu's offers only keys. The Windows one still accepts passwords on my machine, and the post says so. For an admin account the key goes in administrators_authorized_keys, and sshd ignores it silently if the file inherits permissions.

I checked it with a real restart. Windows restarted at 23:23, and WSL and all services were back at 23:27 with nobody logged in.

What it does not solve: a Windows restart is still an outage of a few minutes, there is no UPS, and Windows is part of the attack surface.

Limits, honestly: one machine, and I did not test a long Windows Update restart cycle.

Full write-up with the PowerShell, a traps table and sources:

👉 https://kiquetal.dev/blog/2026-12-20-wsl2-always-on-server

#WSL2 #Windows11 #Tailscale #SSH #Homelab #Linux #DevOps #SRE

---
## ✅ READY TO POST — Español (copiar tal cual, mantener líneas en blanco)

Un corte de luz dejó mi servidor de casa inaccesible, aunque la máquina volvió a encender. 🔌

Es un mini PC con Windows 11 que corre mi API en Ubuntu sobre WSL2. WSL está pensado para un desarrollador frente al teclado, no para un servidor. Esto es lo que cambié del lado de Windows. 👇

▸ WSL se detiene por inactividad. Solución: instanceIdleTimeout=-1 y vmIdleTimeout=-1 en .wslconfig.

▸ Nada arranca tras un reinicio, porque WSL arranca solo cuando algo ejecuta wsl. Solución: una tarea programada al inicio que ejecuta wsl -d Ubuntu --exec sleep infinity, como S4U para no guardar contraseña y sin que nadie inicie sesión.

▸ La máquina se suspendía a los 5 minutos en corriente alterna. Solución: tiempos de suspensión e hibernación en 0 con powercfg.

▸ Tailscale en Windows espera a que un usuario inicie sesión. Tras el corte, el cliente quedó en "Tailscale is starting" y ssh expiraba. Solución: tailscale set --unattended.

▸ SSH son dos servidores, no uno. OpenSSH de Windows y el sshd de Ubuntu tienen ajustes separados. El de Ubuntu ofrece solo llaves. El de Windows todavía acepta contraseñas en mi máquina, y el post lo dice. Para una cuenta de administrador, la llave va en administrators_authorized_keys, y sshd la ignora en silencio si el archivo hereda permisos.

Lo comprobé con un reinicio real. Windows reinició a las 23:23, y WSL y todos los servicios estaban de vuelta a las 23:27 sin nadie con sesión.

Lo que no resuelve: un reinicio de Windows sigue siendo una caída de unos minutos, no hay UPS y Windows es parte de la superficie de ataque.

Límites, con honestidad: una máquina, y no probé un ciclo largo de reinicio por Windows Update.

El artículo completo, con el PowerShell, una tabla de trampas y fuentes:

👉 https://kiquetal.dev/blog/2026-12-20-wsl2-always-on-server

#WSL2 #Windows11 #Tailscale #SSH #Homelab #Linux #DevOps #SRE
