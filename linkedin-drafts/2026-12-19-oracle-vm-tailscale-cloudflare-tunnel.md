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

I put a small service on an Oracle Cloud Always Free VM and made it a server nobody on the internet can connect to. It still serves one public page. 🧵

What I did, coming from AWS. 👇

▸ NO PASSWORD LOGIN. SSH accepts keys only. Installing a key does not turn passwords off. You must set PasswordAuthentication no AND KbdInteractiveAuthentication no, and check with sshd -T, because on Ubuntu the first value found wins and cloud-init can override you.

▸ NO INBOUND PORT. Empty security list plus an NSG with no inbound TCP or UDP. Oracle drops the packet silently, so a scan just times out.

▸ TAILSCALE IS THE WAY IN. I open port 22 for my own IP only, install Tailscale, confirm SSH works over it, then delete the rule.

▸ A CLOUDFLARE TUNNEL for the public part. cloudflared connects outbound, and path rules publish only the public pages. /dashboard and /socket.io get a 404 at Cloudflare, before they reach the VM.

▸ THE CRITICAL LINE: inside a container, localhost is the container itself. http://localhost:3001 works on the host but fails from cloudflared in Docker Compose. Target the service name instead: http://app:3001.

Two more things that surprised me coming from AWS:

▸ Oracle ADDS the security list and the NSG: a packet passes if either allows it. In AWS both must allow. So the security list has to be empty.

▸ A published Docker port bypasses iptables. Write 127.0.0.1:3001:3001, never just 3001:3001.

Honest limits: the open-22-then-delete path is what I ran. Joining Tailscale from cloud-init at first boot, so port 22 is never open, and the Tailscale access policy are written down but untested. The post labels them.

Full write-up with diagrams, commands and a test script:

👉 https://kiquetal.dev/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel

#Oracle #OCI #Tailscale #Cloudflare #SSH #CloudSecurity #HomeLab #DevSecOps #AWS

---
## ✅ READY TO POST — Español (copiar tal cual, mantener líneas en blanco)

Puse un servicio pequeño en una VM Always Free de Oracle Cloud y lo dejé como un servidor al que nadie en internet puede conectarse. Aun así sirve una página pública. 🧵

Lo que hice, viniendo de AWS. 👇

▸ SIN LOGIN POR CONTRASEÑA. SSH acepta solo llaves. Instalar una llave no apaga las contraseñas. Hay que poner PasswordAuthentication no Y KbdInteractiveAuthentication no, y verificar con sshd -T, porque en Ubuntu gana el primer valor encontrado y cloud-init puede pisarte.

▸ SIN PUERTO DE ENTRADA. Security list vacía más un NSG sin TCP ni UDP de entrada. Oracle descarta el paquete en silencio, así que un escaneo solo da timeout.

▸ TAILSCALE ES LA ENTRADA. Abro el puerto 22 solo para mi IP, instalo Tailscale, confirmo que SSH funciona por ahí y borro la regla.

▸ UN TÚNEL DE CLOUDFLARE para la parte pública. cloudflared se conecta hacia afuera, y las reglas de ruta publican solo las páginas públicas. /dashboard y /socket.io reciben 404 en Cloudflare, antes de llegar a la VM.

▸ LA LÍNEA CRÍTICA: dentro de un contenedor, localhost es el propio contenedor. http://localhost:3001 funciona en el host pero falla desde cloudflared en Docker Compose. Apuntá al nombre del servicio: http://app:3001.

Dos cosas más que me sorprendieron viniendo de AWS:

▸ Oracle SUMA la security list y el NSG: un paquete pasa si cualquiera lo permite. En AWS deben permitirlo ambos. Por eso la security list tiene que estar vacía.

▸ Un puerto publicado de Docker se salta iptables. Escribí 127.0.0.1:3001:3001, nunca solo 3001:3001.

Límites, con honestidad: el camino de abrir el 22 y luego borrar la regla es el que ejecuté. Unir Tailscale desde cloud-init en el primer arranque, para que el 22 nunca se abra, y la política de acceso de Tailscale están escritos pero sin probar. El post lo indica.

Texto completo con diagramas, comandos y un script de prueba:

👉 https://kiquetal.dev/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel

#Oracle #OCI #Tailscale #Cloudflare #SSH #CloudSecurity #HomeLab #DevSecOps #AWS
