# LinkedIn Post: A server with no open ports (Oracle free VM, keys-only SSH, Tailscale, Cloudflare tunnel)

> 📷 **Image to upload**: `assets/2026-12-19-oracle-vm-no-open-ports.png`
> (what happens to a packet from the internet: dropped silently by Oracle, and how I and the visitors really get in). Same image for the EN and ES posts. The text is in English; remake it for ES if you want.

> ⚠️ **LinkedIn formatting rule**: LinkedIn does NOT support Markdown and collapses single line breaks. Everything below the "READY TO POST" marker uses a BLANK LINE between every block and `▸` as manual bullets. Copy it verbatim, keep the blank lines, do not re-wrap.

> ⛔ **Before posting**
> ▸ The blog post is still `draft: true` on branch `blog/oracle-vm-tailscale-cloudflare-tunnel`. The link 404s until it is merged to `master` and deployed.
> ▸ Claims I kept honest: the "open port 22 for my IP only, then delete the rule" path was tested. The "never open 22, cloud-init joins Tailscale" path and the tagged-node access policy were NOT tested. The post says so. If you test them first, update the post and the line near the end of this draft.
> ▸ No real hostnames, IPs or OCIDs in the post or here. Keep it that way if you edit.

> 📣 **Amplification**: full bilingual write-up at https://kiquetal.dev/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel. Post on LinkedIn and cross-post to the AWS Builder Center only if you want the AWS angle (the post maps each Oracle piece to its AWS equivalent).

---
## ✅ READY TO POST — English (copy verbatim, keep blank lines)

A scan of my server just times out. No open port, no password login, and it still serves a public page. 🧵

It is an Oracle Cloud Always Free VM. I come from AWS, so these are the things that surprised me. 👇

▸ KEYS ONLY IS NOT AUTOMATIC. Installing an SSH key does not turn passwords off. Set PasswordAuthentication no AND KbdInteractiveAuthentication no, then check with sshd -T. On Ubuntu the first value found wins, and cloud-init can override yours.

▸ ORACLE ADDS THE SECURITY LIST AND THE NSG. A packet passes if either allows it. In AWS both must allow. So the security list has to be empty. Then Oracle drops everything silently and a scan just times out.

▸ THE CRITICAL LINE: inside a container, localhost is the container itself. http://localhost:3001 works on the host but fails from cloudflared in Docker Compose. Target the service name instead: http://app:3001.

▸ A published Docker port bypasses iptables. Write 127.0.0.1:3001:3001, never just 3001:3001.

How I get in: I open port 22 for my own IP only, install Tailscale, check that SSH works over it, then delete the rule. Visitors reach only the public pages, through a Cloudflare tunnel with path rules. /dashboard gets a 404 at Cloudflare, before it reaches the VM.

"No open ports" is a claim about the network. It does not cover a bug in the app the tunnel publishes, a stolen laptop, or my Tailscale, Cloudflare and Oracle accounts. The post has the full table.

Tested: open 22 for my IP, install Tailscale, delete the rule. Not tested: cloud-init at first boot and the Tailscale access policy.

Full write-up with diagrams, commands and a test script:

👉 https://kiquetal.dev/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel

#Oracle #OCI #Tailscale #Cloudflare #SSH #CloudSecurity #HomeLab #DevSecOps #AWS

---
## ✅ READY TO POST — Español (copiar tal cual, mantener líneas en blanco)

Un escaneo a mi servidor solo da timeout. Sin puerto abierto, sin login por contraseña, y aun así sirve una página pública. 🧵

Es una VM Always Free de Oracle Cloud. Vengo de AWS, así que estas son las cosas que me sorprendieron. 👇

▸ SOLO LLAVES NO ES AUTOMÁTICO. Instalar una llave SSH no apaga las contraseñas. Poné PasswordAuthentication no Y KbdInteractiveAuthentication no, y verificá con sshd -T. En Ubuntu gana el primer valor encontrado, y cloud-init puede pisar el tuyo.

▸ ORACLE SUMA LA SECURITY LIST Y EL NSG. Un paquete pasa si cualquiera lo permite. En AWS deben permitirlo ambos. Por eso la security list tiene que estar vacía. Entonces Oracle descarta todo en silencio y un escaneo solo da timeout.

▸ LA LÍNEA CRÍTICA: dentro de un contenedor, localhost es el propio contenedor. http://localhost:3001 funciona en el host pero falla desde cloudflared en Docker Compose. Apuntá al nombre del servicio: http://app:3001.

▸ Un puerto publicado de Docker se salta iptables. Escribí 127.0.0.1:3001:3001, nunca solo 3001:3001.

Cómo entro: abro el puerto 22 solo para mi propia IP, instalo Tailscale, compruebo que SSH funciona por ahí y borro la regla. Los visitantes llegan solo a las páginas públicas, por un túnel de Cloudflare con reglas de ruta. /dashboard recibe 404 en Cloudflare, antes de llegar a la VM.

"Sin puertos abiertos" es una afirmación sobre la red. No cubre un bug en la app que publica el túnel, una laptop robada, ni mis cuentas de Tailscale, Cloudflare y Oracle. El post tiene la tabla completa.

Probado: abrir el 22 para mi IP, instalar Tailscale, borrar la regla. Sin probar: cloud-init en el primer arranque y la política de acceso de Tailscale.

Texto completo con diagramas, comandos y un script de prueba:

👉 https://kiquetal.dev/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel

#Oracle #OCI #Tailscale #Cloudflare #SSH #CloudSecurity #HomeLab #DevSecOps #AWS
