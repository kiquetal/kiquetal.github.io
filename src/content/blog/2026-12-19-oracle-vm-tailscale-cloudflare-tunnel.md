---
title:
  en: 'A Server With No Open Ports: Keys-Only SSH, Tailscale and a Cloudflare Tunnel on an Oracle Free VM'
  es: 'Un Servidor Sin Puertos Abiertos: SSH Solo con Llaves, Tailscale y un Túnel de Cloudflare en una VM Gratis de Oracle'
excerpt:
  en: 'I moved a small service to an Oracle Cloud Always Free VM and removed the user and password logic. SSH accepts keys only, the cloud firewall accepts nothing from the internet, Tailscale is the way in for me, and a Cloudflare tunnel publishes only the public part of the app.'
  es: 'Moví un servicio pequeño a una VM Always Free de Oracle Cloud y eliminé el usuario y la contraseña. SSH acepta solo llaves, el firewall de la nube no acepta nada de internet, Tailscale es mi entrada y un túnel de Cloudflare publica solo la parte pública de la app.'
date: 2026-12-19
tags: ['oracle-cloud', 'tailscale', 'cloudflare-tunnel', 'ssh', 'homelab', 'security', 'docker']
draft: true
---

<div class="lang-en">

I wanted a small always-on server that nobody on the internet can connect to,
and that still serves one public page. The result is an Oracle Cloud Always
Free VM with these properties:

- **No password login.** SSH accepts keys only, and root login is off.
- **No inbound connection from the internet.** Not even port 22.
- **Tailscale is my way in.** Only my own devices can reach SSH.
- **A Cloudflare tunnel** publishes only the public part of one app.

I know AWS better than OCI, so I map each Oracle piece to its AWS equivalent.
The notes come from a real VM built on 18 Dec 2026 (Ubuntu 24.04 on
`VM.Standard.A1.Flex`, `us-sanjose-1`). Placeholders like `<vm-public-ip>` stand
for my real values.

**Contents**

- [What I tested and what I did not](#tested)
- [The picture](#picture)
- [AWS to OCI: where they differ](#aws-oci)
- [Step 1: remove the password logic](#keys-only)
- [Step 2: close the cloud firewall](#firewall)
- [Step 3: Tailscale as the only way in](#tailscale)
- [Step 4: Cloudflare tunnel for the public part](#tunnel)
- [Test it from outside](#test)
- [Traps](#traps)

<a id="tested"></a>

## What I tested and what I did not

| Part | Tested on the real VM |
|---|---|
| Empty security list plus rules in an NSG | yes |
| Tailscale from the signed apt repository, SSH only over Tailscale | yes |
| SSH hardening drop-in, unattended upgrades, Docker bound to `127.0.0.1` | yes |
| Cloudflare tunnel in Docker Compose with path rules | yes |
| cloud-init joining Tailscale with an auth key at first boot | **no** |
| Tagged node and the Tailscale access policy | **no** |
| `oci compute instance launch` with `--nsg-ids` and `--user-data-file` | **no** |

The VM was built in a different order (port 22 open first, closed later). The
untested parts are marked below. Run them once on a throwaway VM first.

<a id="picture"></a>

## The picture

```text
 1. INCOMING from the internet: any address, any port (TCP 22, 80, 443, UDP, ping)
          |
          v
    internet gateway
          |
          v
    Oracle checks the VM's network card. The two rule sets are ADDED together:
      security list (subnet)   allows: nothing                      (0 rules)
      NSG (attached to the VM) allows: only ICMP type 3 code 4      (path MTU)
          |
          +-- no rule allows it ---> DROPPED silently. No reply, the client times out.
          |                          It never reaches the VM, its iptables or sshd.
          +-- ICMP type 3 code 4 --> passes (nothing listens for it; it only keeps big packets working)

 2. OUTBOUND, started by the VM (the NSG allows all outbound; replies come back in
    because the rules are stateful):
      tailscaled   --TCP 443--> Tailscale coordination servers and relays
      tailscaled   --UDP------> my devices (direct path)
      cloudflared  --7844-----> Cloudflare (the tunnel)

 3. HOW TRAFFIC REALLY GETS IN (no inbound port is involved):
      me:       laptop 100.a.b.c --> Tailscale --> tailscaled --> sshd :22 (keys only)
      visitors: browser --> Cloudflare --> tunnel --> cloudflared --> app (public paths only)
```

The VM starts every connection itself. Oracle remembers each outbound
connection and lets the replies in, so Tailscale and the tunnel work with no
inbound rule.

![Final state: no inbound path, Tailscale for me, Cloudflare tunnel for visitors](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/final-state.png)

<a id="aws-oci"></a>

## AWS to OCI: where they differ

| AWS | OCI | Note |
|---|---|---|
| VPC | VCN | |
| Security group | Network Security Group (NSG) | On the VM's network card. Stateful, allow rules only |
| Network ACL | Security List | On the subnet. **Stateful by default** (an AWS NACL is stateless) |
| ARN | OCID | The CLI asks for OCIDs everywhere |
| User data | cloud-init script | Readable from the VM's metadata service |
| SSM Session Manager | Console connection | Tailscale does this job here |

Three differences caught me:

1. **Security list and NSG are added together.** A packet passes if the
   security list **or** an NSG allows it. In AWS, both must allow. So for the
   NSG to be the real firewall, the security list must allow nothing.
2. **Oracle's Ubuntu image ships with an iptables host firewall** that rejects
   everything except SSH and replies. Opening a port at Oracle is not enough.
   Do not add UFW on top, because two rule sets can lock you out.
3. **The instance wizard opens SSH to the world.** "Create new virtual cloud
   network" makes a default security list with TCP 22 from `0.0.0.0/0`. Use the
   VCN wizard instead.

<a id="keys-only"></a>

## Step 1: remove the password logic

A server that accepts a user name and password is only as safe as the password.
A key pair is different: the private key stays on my laptop, the VM holds the
public key, and nothing secret travels to the server.

Installing a key does **not** turn passwords off. The server keeps offering
both until `PasswordAuthentication no` is set. I set it with a drop-in file:

```bash
sudo tee /etc/ssh/sshd_config.d/10-keys-only.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
X11Forwarding no
EOF
sudo sshd -t && sudo systemctl reload ssh
```

Two details matter:

- `KbdInteractiveAuthentication no` is needed too. With only
  `PasswordAuthentication no`, the server can still ask for a password through
  the keyboard-interactive method.
- On Ubuntu the **first** value found for a setting wins. Cloud images ship
  `50-cloud-init.conf`, which can set `PasswordAuthentication yes`. A file named
  `10-...` sorts first. Check the result with `sudo sshd -T`, not by reading
  files:

```bash
sudo sshd -T | grep -iE '^(passwordauthentication|kbdinteractiveauthentication|permitrootlogin|x11forwarding) '
```

Test from the client. A password-only attempt must fail:

```bash
ssh -o PubkeyAuthentication=no -o PreferredAuthentications=password ubuntu@<vm-tailscale-ip> true
# Permission denied (publickey)
```

If the list says `password` or `keyboard-interactive`, passwords are still
accepted. Keep one working session open while you change this, so you can undo it.

The same applies to a Windows OpenSSH server, where password login is **on** by
default. On 18 Dec 2026 my Windows server offered
`publickey,password,keyboard-interactive` while the Linux one offered only
`publickey`. Each SSH server has its own settings.

<a id="firewall"></a>

## Step 2: close the cloud firewall

Do this **before** any VM exists.

1. Create the network with the **VCN wizard** (Create VCN with Internet
   Connectivity).
2. **Empty the public subnet's security list.** Delete every ingress and egress
   rule. It must show 0 and 0.
3. **Create an NSG** with two rules:

| Direction | Address | Protocol | Why |
|---|---|---|---|
| Ingress | `0.0.0.0/0` | ICMP type 3 code 4 | Path MTU discovery. Without it, large packets can stall silently |
| Egress | `0.0.0.0/0` | all | Tailscale, updates, Docker Hub, the tunnel |

Both are stateful. No TCP or UDP inbound, ever. The same with the CLI (these
rules were tested):

```bash
cat > nsg-rules.json <<'EOF'
[
 {"direction":"INGRESS","protocol":"1","source":"0.0.0.0/0","sourceType":"CIDR_BLOCK","isStateless":false,
  "icmpOptions":{"type":3,"code":4},"description":"path MTU discovery"},
 {"direction":"EGRESS","protocol":"all","destination":"0.0.0.0/0","destinationType":"CIDR_BLOCK","isStateless":false,
  "description":"all outbound"}
]
EOF
NSG=$(oci network nsg create -c <compartment-ocid> --vcn-id <vcn-ocid> --display-name <server>-nsg \
        --wait-for-state AVAILABLE --query 'data.id' --raw-output)
oci network nsg rules add --nsg-id "$NSG" --security-rules file://nsg-rules.json
oci network security-list update --security-list-id <public-subnet-security-list-ocid> \
    --ingress-security-rules '[]' --egress-security-rules '[]' --force
```

A VM created in this subnet **without** an NSG gets nothing, not even outbound
access. Always attach one.

When you create the VM, choose an existing VCN and the public subnet, assign a
public IPv4 (it gives outbound access through the internet gateway, and nothing
can come in), turn on the NSG, and paste your own SSH public key.

<a id="tailscale"></a>

## Step 3: Tailscale as the only way in

There are two ways to get Tailscale onto the VM.

**Path A: open port 22 for a moment (tested).** This is how I built the real VM.

![Port 22 lifecycle: open for my IP only, install Tailscale, delete the rule, verify](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/port-22-lifecycle.png)

1. Add an NSG ingress rule: TCP 22 from `<your-ip>/32` only, never `0.0.0.0/0`.
2. SSH in with your key. Install Tailscale and apply the keys-only drop-in from Step 1.
3. Confirm `ssh ubuntu@<vm-tailscale-ip>` works **before** touching the rule.
4. Delete the NSG rule. Port 22 is closed again.
5. Run the checks at the end of this step: the public IP times out and a password attempt is refused.

If step 3 fails, the rule is still there, so you can fix it. If Tailscale breaks
later, repeat step 1 the same way, or use the console connection.

**Path B: never open port 22 (not tested).** cloud-init installs Tailscale at
first boot, so the VM is never reachable from the internet. The cost is that a
failed first boot leaves no way in except Path A's rule or the console
connection. The rest of this step describes Path B.

The VM joins as a **tagged** node, so it belongs to the tailnet and not to my
user. Two reasons:

- **Key expiry.** Node keys expire after about 180 days by default and the node
  goes offline. With no other way in, that is a lockout. Tagged devices have
  expiry disabled by default.
- **Least privilege.** The policy can let my devices reach the server while the
  server cannot start connections to my devices. If the VM is compromised, it
  cannot reach my laptop.

**Access policy** (not tested). Adding rules replaces the default allow-all, so
keep a rule for your own devices:

```jsonc
{
  "tagOwners": { "tag:server": ["autogroup:admin"] },
  "acls": [
    {"action": "accept", "src": ["autogroup:member"], "dst": ["autogroup:self:*"]},
    {"action": "accept", "src": ["autogroup:member"], "dst": ["tag:server:22"]},
  ],
}
```

**Auth key**: one-time (not reusable), not ephemeral, tag `tag:server`, shortest
expiry. Anyone holding the key can add a device until it is used or expires. It
ends up in the VM's user data, which is readable from the metadata service, so a
short life matters.

**First-boot script** (cloud-init, not tested as written). I install Tailscale
from its signed apt repository, not by piping a script into a shell:

```bash
#!/bin/bash
set -euo pipefail
exec > /var/log/first-boot.log 2>&1

printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\nX11Forwarding no\n' \
  > /etc/ssh/sshd_config.d/10-keys-only.conf
sshd -t && systemctl reload ssh

curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.noarmor.gpg > /usr/share/keyrings/tailscale-archive-keyring.gpg
curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.tailscale-keyring.list > /etc/apt/sources.list.d/tailscale.list
apt-get update -q
DEBIAN_FRONTEND=noninteractive apt-get install -y -q tailscale
systemctl enable --now tailscaled
tailscale up --authkey='<tskey-auth-...>' --hostname='<server-name>'
systemctl enable --now unattended-upgrades
```

Tailscale adds its own `ts-input` chain at the top of `INPUT`, which accepts
traffic on `tailscale0`. So SSH over Tailscale passes before the image's other
rules. Do not run `netfilter-persistent save` later: it would write Tailscale's
chain into `/etc/iptables/rules.v4`.

Verify from the laptop:

```bash
ssh -i ~/.ssh/<key> ubuntu@<vm-tailscale-ip> hostname                              # works
timeout 6 bash -c 'echo > /dev/tcp/<vm-public-ip>/22' && echo OPEN || echo closed  # closed
ssh -o BatchMode=yes -o ConnectTimeout=8 ubuntu@<vm-public-ip> true                # timed out
```

In `~/.ssh/config`, use the Tailscale IP as `HostName`, not the MagicDNS name,
so it works even when Tailscale's DNS does not.

If you also run Tailscale on a Windows machine, turn on unattended mode
(`tailscale set --unattended`). Without it, Tailscale stays disconnected after a
reboot until someone logs in, and the machine is unreachable after a power cut.

<a id="tunnel"></a>

## Step 4: Cloudflare tunnel for the public part

SSH is private. For the public page, `cloudflared` opens an **outbound**
connection to Cloudflare and visitors travel down it. No inbound port.

**The rule:** the tunnel target is looked up by `cloudflared`, from wherever
`cloudflared` runs. Cloudflare's servers never look it up.

| | On the host | In Docker Compose |
|---|---|---|
| Target | `http://localhost:<port>` | `http://<service-name>:<port>` |
| Who answers the name | the host | Docker's DNS, only on the Compose network |

Inside a container, `localhost` is that container, so `http://localhost:3001`
from a containerized `cloudflared` reaches nothing. On the VM both run in one
Compose project:

```yaml
services:
  app:
    image: <app-image>:<pinned-version>
    ports:
      - "127.0.0.1:3001:3001"     # for my SSH tunnel only
  cloudflared:
    image: cloudflare/cloudflared:<pinned-version>
    command: tunnel --no-autoupdate run
    env_file: cloudflared.env     # TUNNEL_TOKEN=..., mode 600, never in git
    restart: unless-stopped
    depends_on: [app]
```

The public hostname target, set in the Cloudflare dashboard, is `HTTP`,
`app:3001`.

**The Docker trap.** A published port (`-p 3001:3001`) listens on all
addresses, and Docker's NAT rules bypass the `INPUT` chain, so iptables does not
protect it. Always write `127.0.0.1:3001:3001`. Here Oracle's NSG would still
block it, but one layer is not enough.

### Publish only part of the app

Many apps have a public part and a private admin on the same port. A tunnel
rule can have a **path**, a regular expression. Matching requests go to the app.
Everything else falls to the final `http_status:404` at Cloudflare, before it
reaches the VM.

For a status page under `/status/` with its data under `/api/status-page/`,
two rules with the same hostname:

```text
^/($|status/|assets/|upload/|icon|favicon)
^/api/(entry-page$|status-page/)
```

![Tunnel path rules: matching paths go through the tunnel, everything else gets a 404 at Cloudflare](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/tunnel-path-rules.png)

To find the paths the public part needs, open it in a browser and list
everything it loads in the network tab. Allow those prefixes and nothing else.
Then check the dangerous ones are **not** covered: admin pages, the login or
websocket endpoint (`/socket.io`), push or webhook URLs, metrics.

To reach the private part, use an SSH tunnel over Tailscale:

```bash
ssh -N -L 3001:localhost:3001 <server-name>    # then open http://localhost:3001
```

<a id="test"></a>

## Test it from outside

A new hostname can be cached as "does not exist" for up to 30 minutes. Ask
Cloudflare's name server directly and point curl at the answer:

```bash
NS=$(dig +short NS <zone> | head -1)
IP=$(dig +short <public-host> @"$NS" | head -1)
R="--resolve <public-host>:443:$IP"
for p in / /status/x /api/status-page/x; do            # must work
  echo "$p $(curl -s $R -o /dev/null -w '%{http_code}' https://<public-host>$p)"; done
for p in /dashboard /setup /socket.io/ /api/push/x /metrics /%64ashboard; do   # must be 404
  echo "$p $(curl -s $R -o /dev/null -w '%{http_code}' https://<public-host>$p)"; done
```

Also try paths that climb out of an allowed prefix, with `curl --path-as-is`:
`/status/../dashboard` and `/status/%2e%2e/socket.io/`. They pass a prefix rule.
What matters is what the app answers. On my setup it returned the same public
page shell as `/`, not a websocket handshake, push JSON or a metrics response.
Check the **body**, not only the status code. Browsers remove `..` before
sending, so this only matters for hand-made requests.

To read back what Cloudflare saved:

```bash
docker logs <cloudflared-container> 2>&1 | grep "Updated to new configuration" | tail -1
```

<a id="traps"></a>

## Traps

| Symptom | Cause | Fix |
|---|---|---|
| `Provided Tunnel token is not valid` | The token was pasted twice | Keep one token in the file. Decode it and check the field names `a`, `t`, `s` without printing it |
| The public hostname does not resolve | The Domain dropdown had another zone selected | Pick the right zone and delete the stray record |
| Part of the public page returns 404 | A copied regex contained an invisible `│` (U+2502) from a wrapped terminal | Use short rules that do not wrap. Look for non-ASCII characters in the cloudflared log |
| `route dns` writes `<host>.<other-zone>` | `cert.pem` from an old `cloudflared tunnel login` points at another zone | Check the date of `~/.cloudflared/cert.pem`, or use a remotely managed tunnel |
| `Out of host capacity` | Free shapes are full in small regions | Retry off-peak, try the other free shape, or upgrade to Pay As You Go |
| Locked out | Tailscale down or its key expired | Add a temporary NSG ingress rule for `<your-ip>/32` on TCP 22, fix, then delete it. Or use the console connection |

Other free-tier points: Always Free resources exist only in the **home region**
and the home region cannot be changed. Oracle may reclaim a VM idle for 7 days.
Set a budget alert at 1% so any spending is visible.

The idea is the same on AWS: nothing inbound at the cloud firewall, every
connection starts from the VM, and the way in is an identity-checked overlay
(Tailscale, or SSM Session Manager on AWS) instead of an open port.

</div>

<div class="lang-es hidden">

Quería un servidor pequeño, siempre encendido, al que nadie en internet pueda
conectarse, y que aun así sirva una página pública. El resultado es una VM
Always Free de Oracle Cloud con estas propiedades:

- **Sin login por contraseña.** SSH acepta solo llaves y el login de root está apagado.
- **Sin conexiones entrantes desde internet.** Ni siquiera el puerto 22.
- **Tailscale es mi entrada.** Solo mis propios dispositivos llegan a SSH.
- **Un túnel de Cloudflare** publica solo la parte pública de una app.

Conozco AWS mejor que OCI, así que relaciono cada pieza de Oracle con su
equivalente en AWS. Las notas vienen de una VM real creada el 18 de diciembre de
2026 (Ubuntu 24.04 en `VM.Standard.A1.Flex`, `us-sanjose-1`). Los marcadores
como `<vm-public-ip>` representan mis valores reales.

**Contenido**

- [Qué probé y qué no](#probado)
- [El esquema](#esquema)
- [AWS a OCI: dónde difieren](#aws-oci-es)
- [Paso 1: quitar la lógica de contraseña](#solo-llaves)
- [Paso 2: cerrar el firewall de la nube](#firewall-es)
- [Paso 3: Tailscale como única entrada](#tailscale-es)
- [Paso 4: túnel de Cloudflare para la parte pública](#tunel)
- [Probar desde afuera](#probar)
- [Trampas](#trampas)

<a id="probado"></a>

## Qué probé y qué no

| Parte | Probado en la VM real |
|---|---|
| Security list vacía más reglas en un NSG | sí |
| Tailscale desde el repositorio apt firmado, SSH solo por Tailscale | sí |
| Archivo drop-in de SSH, actualizaciones automáticas, Docker en `127.0.0.1` | sí |
| Túnel de Cloudflare en Docker Compose con reglas por ruta | sí |
| cloud-init uniendo Tailscale con una auth key en el primer arranque | **no** |
| Nodo con etiqueta y la política de acceso de Tailscale | **no** |
| `oci compute instance launch` con `--nsg-ids` y `--user-data-file` | **no** |

La VM se creó en otro orden (puerto 22 abierto primero, cerrado después). Las
partes sin probar están marcadas abajo. Pruébalas antes en una VM desechable.

<a id="esquema"></a>

## El esquema

```text
 1. ENTRANTE desde internet: cualquier dirección, cualquier puerto (TCP 22, 80, 443, UDP, ping)
          |
          v
    internet gateway
          |
          v
    Oracle revisa la tarjeta de red de la VM. Los dos juegos de reglas se SUMAN:
      security list (subred)   permite: nada                        (0 reglas)
      NSG (en la VM)           permite: solo ICMP tipo 3 código 4   (path MTU)
          |
          +-- ninguna regla lo permite --> DESCARTADO en silencio. Sin respuesta, el cliente da timeout.
          |                                Nunca llega a la VM, a su iptables ni a sshd.
          +-- ICMP tipo 3 código 4 ------> pasa (nadie escucha; solo evita que se atasquen paquetes grandes)

 2. SALIENTE, iniciado por la VM (el NSG permite toda la salida; las respuestas
    vuelven porque las reglas son stateful):
      tailscaled   --TCP 443--> servidores de coordinación y relays de Tailscale
      tailscaled   --UDP------> mis dispositivos (camino directo)
      cloudflared  --7844-----> Cloudflare (el túnel)

 3. CÓMO ENTRA EL TRÁFICO DE VERDAD (sin ningún puerto de entrada):
      yo:         laptop 100.a.b.c --> Tailscale --> tailscaled --> sshd :22 (solo llaves)
      visitantes: navegador --> Cloudflare --> túnel --> cloudflared --> app (solo rutas públicas)
```

La VM inicia todas las conexiones. Oracle recuerda cada conexión saliente y deja
entrar las respuestas, así que Tailscale y el túnel funcionan sin regla de entrada.

![Estado final: sin entrada, Tailscale para mí, túnel de Cloudflare para visitantes](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/final-state.png)

<a id="aws-oci-es"></a>

## AWS a OCI: dónde difieren

| AWS | OCI | Nota |
|---|---|---|
| VPC | VCN | |
| Security group | Network Security Group (NSG) | En la tarjeta de red de la VM. Stateful, solo reglas de permitir |
| Network ACL | Security List | En la subred. **Stateful por defecto** (una NACL de AWS es stateless) |
| ARN | OCID | La CLI pide OCIDs en todas partes |
| User data | script cloud-init | Se puede leer desde el servicio de metadatos de la VM |
| SSM Session Manager | Console connection | Aquí Tailscale hace ese trabajo |

Tres diferencias me sorprendieron:

1. **Security list y NSG se suman.** Un paquete pasa si la security list **o** un
   NSG lo permite. En AWS deben permitirlo ambos. Para que el NSG sea el firewall
   real, la security list no debe permitir nada.
2. **La imagen Ubuntu de Oracle trae un firewall iptables** que rechaza todo
   salvo SSH y las respuestas. Abrir un puerto en Oracle no basta. No agregues
   UFW encima: dos juegos de reglas pueden dejarte fuera.
3. **El asistente de instancias abre SSH al mundo.** "Create new virtual cloud
   network" crea una security list con TCP 22 desde `0.0.0.0/0`. Usa el
   asistente de VCN.

<a id="solo-llaves"></a>

## Paso 1: quitar la lógica de contraseña

Un servidor que acepta usuario y contraseña es tan seguro como la contraseña.
Un par de llaves es distinto: la llave privada se queda en mi laptop, la VM
guarda la pública, y ningún secreto viaja al servidor.

Instalar una llave **no** apaga las contraseñas. El servidor sigue ofreciendo
ambas hasta que se pone `PasswordAuthentication no`. Lo hice con un archivo
drop-in:

```bash
sudo tee /etc/ssh/sshd_config.d/10-keys-only.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
X11Forwarding no
EOF
sudo sshd -t && sudo systemctl reload ssh
```

Dos detalles importan:

- También hace falta `KbdInteractiveAuthentication no`. Con solo
  `PasswordAuthentication no`, el servidor aún puede pedir contraseña por el
  método keyboard-interactive.
- En Ubuntu gana el **primer** valor encontrado. Las imágenes cloud traen
  `50-cloud-init.conf`, que puede poner `PasswordAuthentication yes`. Un archivo
  llamado `10-...` se ordena primero. Verifica el resultado con `sudo sshd -T`,
  no leyendo archivos:

```bash
sudo sshd -T | grep -iE '^(passwordauthentication|kbdinteractiveauthentication|permitrootlogin|x11forwarding) '
```

Prueba desde el cliente. Un intento solo con contraseña debe fallar:

```bash
ssh -o PubkeyAuthentication=no -o PreferredAuthentications=password ubuntu@<vm-tailscale-ip> true
# Permission denied (publickey)
```

Si la lista dice `password` o `keyboard-interactive`, aún se aceptan
contraseñas. Mantén una sesión abierta mientras cambias esto, para poder revertir.

Lo mismo aplica a un servidor OpenSSH de Windows, donde el login por contraseña
está **activo** por defecto. El 18 de diciembre de 2026 mi servidor Windows
ofrecía `publickey,password,keyboard-interactive` y el Linux solo `publickey`.
Cada servidor SSH tiene su propia configuración.

<a id="firewall-es"></a>

## Paso 2: cerrar el firewall de la nube

Hazlo **antes** de que exista cualquier VM.

1. Crea la red con el **asistente de VCN** (Create VCN with Internet Connectivity).
2. **Vacía la security list de la subred pública.** Borra todas las reglas de
   entrada y salida. Debe mostrar 0 y 0.
3. **Crea un NSG** con dos reglas:

| Dirección | Dirección IP | Protocolo | Por qué |
|---|---|---|---|
| Entrada | `0.0.0.0/0` | ICMP tipo 3 código 4 | Path MTU discovery. Sin esto, los paquetes grandes pueden detenerse en silencio |
| Salida | `0.0.0.0/0` | todo | Tailscale, actualizaciones, Docker Hub, el túnel |

Ambas son stateful. Ningún TCP o UDP entrante, nunca. Lo mismo con la CLI (estas
reglas se probaron):

```bash
cat > nsg-rules.json <<'EOF'
[
 {"direction":"INGRESS","protocol":"1","source":"0.0.0.0/0","sourceType":"CIDR_BLOCK","isStateless":false,
  "icmpOptions":{"type":3,"code":4},"description":"path MTU discovery"},
 {"direction":"EGRESS","protocol":"all","destination":"0.0.0.0/0","destinationType":"CIDR_BLOCK","isStateless":false,
  "description":"all outbound"}
]
EOF
NSG=$(oci network nsg create -c <compartment-ocid> --vcn-id <vcn-ocid> --display-name <server>-nsg \
        --wait-for-state AVAILABLE --query 'data.id' --raw-output)
oci network nsg rules add --nsg-id "$NSG" --security-rules file://nsg-rules.json
oci network security-list update --security-list-id <public-subnet-security-list-ocid> \
    --ingress-security-rules '[]' --egress-security-rules '[]' --force
```

Una VM creada en esta subred **sin** NSG no obtiene nada, ni siquiera salida.
Adjunta siempre uno.

Al crear la VM, elige una VCN existente y la subred pública, asigna una IPv4
pública (da salida por el internet gateway y nada puede entrar), activa el NSG y
pega tu propia llave pública SSH.

<a id="tailscale-es"></a>

## Paso 3: Tailscale como única entrada

Hay dos formas de poner Tailscale en la VM.

**Camino A: abrir el puerto 22 por un momento (probado).** Así construí la VM real.

![Ciclo de vida del puerto 22: abierto solo para mi IP, instalar Tailscale, borrar la regla, verificar](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/port-22-lifecycle.png)

1. Agrega una regla de entrada al NSG: TCP 22 desde `<your-ip>/32` únicamente, nunca `0.0.0.0/0`.
2. Entra por SSH con tu llave. Instala Tailscale y aplica el drop-in de solo llaves del Paso 1.
3. Confirma que `ssh ubuntu@<vm-tailscale-ip>` funciona **antes** de tocar la regla.
4. Borra la regla del NSG. El puerto 22 vuelve a estar cerrado.
5. Ejecuta las verificaciones al final de este paso: la IP pública da timeout y un intento con contraseña es rechazado.

Si falla el punto 3, la regla sigue ahí y puedes arreglarlo. Si Tailscale se
rompe después, repite el punto 1 igual, o usa la console connection.

**Camino B: nunca abrir el puerto 22 (sin probar).** cloud-init instala
Tailscale en el primer arranque, así la VM nunca es alcanzable desde internet. El
costo es que un primer arranque fallido no deja entrada, salvo la regla del
Camino A o la console connection. El resto de este paso describe el Camino B.

La VM se une como nodo **con etiqueta** (tag), así pertenece a la tailnet y no a
mi usuario. Dos razones:

- **Expiración de llave.** Las llaves de nodo expiran a los ~180 días por
  defecto y el nodo queda sin conexión. Sin otra entrada, eso es quedarse
  fuera. Los dispositivos con etiqueta tienen la expiración desactivada.
- **Mínimo privilegio.** La política puede dejar que mis dispositivos lleguen al
  servidor sin que el servidor inicie conexiones hacia ellos. Si la VM se
  compromete, no alcanza mi laptop.

**Política de acceso** (sin probar). Agregar reglas reemplaza el permitir-todo
por defecto, así que conserva una regla para tus propios dispositivos:

```jsonc
{
  "tagOwners": { "tag:server": ["autogroup:admin"] },
  "acls": [
    {"action": "accept", "src": ["autogroup:member"], "dst": ["autogroup:self:*"]},
    {"action": "accept", "src": ["autogroup:member"], "dst": ["tag:server:22"]},
  ],
}
```

**Auth key**: de un solo uso (no reutilizable), no efímera, etiqueta
`tag:server`, expiración lo más corta posible. Quien tenga la llave puede agregar
un dispositivo hasta que se use o expire. Termina en el user data de la VM, que
se puede leer desde el servicio de metadatos, así que la vida corta importa.

**Script de primer arranque** (cloud-init, sin probar tal cual). Instalo
Tailscale desde su repositorio apt firmado, no enviando un script a un shell:

```bash
#!/bin/bash
set -euo pipefail
exec > /var/log/first-boot.log 2>&1

printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\nX11Forwarding no\n' \
  > /etc/ssh/sshd_config.d/10-keys-only.conf
sshd -t && systemctl reload ssh

curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.noarmor.gpg > /usr/share/keyrings/tailscale-archive-keyring.gpg
curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.tailscale-keyring.list > /etc/apt/sources.list.d/tailscale.list
apt-get update -q
DEBIAN_FRONTEND=noninteractive apt-get install -y -q tailscale
systemctl enable --now tailscaled
tailscale up --authkey='<tskey-auth-...>' --hostname='<server-name>'
systemctl enable --now unattended-upgrades
```

Tailscale agrega su propia cadena `ts-input` al inicio de `INPUT`, que acepta el
tráfico en `tailscale0`. Así SSH por Tailscale pasa antes que las otras reglas
de la imagen. No ejecutes `netfilter-persistent save` después: escribiría la
cadena de Tailscale en `/etc/iptables/rules.v4`.

Verifica desde la laptop:

```bash
ssh -i ~/.ssh/<key> ubuntu@<vm-tailscale-ip> hostname                              # funciona
timeout 6 bash -c 'echo > /dev/tcp/<vm-public-ip>/22' && echo OPEN || echo closed  # closed
ssh -o BatchMode=yes -o ConnectTimeout=8 ubuntu@<vm-public-ip> true                # timeout
```

En `~/.ssh/config`, usa la IP de Tailscale como `HostName`, no el nombre
MagicDNS, para que funcione aunque el DNS de Tailscale no lo haga.

Si además usas Tailscale en una máquina Windows, activa el modo desatendido
(`tailscale set --unattended`). Sin él, Tailscale queda desconectado tras un
reinicio hasta que alguien inicia sesión, y la máquina es inalcanzable después de
un corte de luz.

<a id="tunel"></a>

## Paso 4: túnel de Cloudflare para la parte pública

SSH es privado. Para la página pública, `cloudflared` abre una conexión
**saliente** hacia Cloudflare y los visitantes viajan por ella. Sin puerto entrante.

**La regla:** el destino del túnel lo resuelve `cloudflared`, desde donde
`cloudflared` corre. Los servidores de Cloudflare nunca lo resuelven.

| | En el host | En Docker Compose |
|---|---|---|
| Destino | `http://localhost:<puerto>` | `http://<nombre-del-servicio>:<puerto>` |
| Quién responde el nombre | el host | el DNS de Docker, solo en la red de Compose |

Dentro de un contenedor, `localhost` es ese contenedor, así que
`http://localhost:3001` desde un `cloudflared` en contenedor no llega a nada. En
la VM ambos corren en un mismo proyecto Compose:

```yaml
services:
  app:
    image: <app-image>:<pinned-version>
    ports:
      - "127.0.0.1:3001:3001"     # solo para mi túnel SSH
  cloudflared:
    image: cloudflare/cloudflared:<pinned-version>
    command: tunnel --no-autoupdate run
    env_file: cloudflared.env     # TUNNEL_TOKEN=..., modo 600, nunca en git
    restart: unless-stopped
    depends_on: [app]
```

El destino del hostname público, definido en el panel de Cloudflare, es `HTTP`,
`app:3001`.

**La trampa de Docker.** Un puerto publicado (`-p 3001:3001`) escucha en todas
las direcciones, y las reglas NAT de Docker se saltan la cadena `INPUT`, así que
iptables no lo protege. Escribe siempre `127.0.0.1:3001:3001`. Aquí el NSG de
Oracle lo bloquearía igual, pero una sola capa no basta.

### Publicar solo parte de la app

Muchas apps tienen una parte pública y un admin privado en el mismo puerto. Una
regla del túnel puede tener una **ruta** (path), una expresión regular. Las
peticiones que coinciden van a la app. Todo lo demás cae en el
`http_status:404` final en Cloudflare, antes de llegar a la VM.

Para una página de estado en `/status/` con sus datos en `/api/status-page/`, dos
reglas con el mismo hostname:

```text
^/($|status/|assets/|upload/|icon|favicon)
^/api/(entry-page$|status-page/)
```

![Reglas de ruta del túnel: las rutas que coinciden pasan por el túnel, el resto recibe 404 en Cloudflare](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/tunnel-path-rules.png)

Para encontrar las rutas que necesita la parte pública, ábrela en el navegador y
lista todo lo que carga en la pestaña de red. Permite esos prefijos y nada más.
Luego verifica que las peligrosas **no** estén cubiertas: páginas de admin, el
login o endpoint websocket (`/socket.io`), URLs de push o webhook, métricas.

Para llegar a la parte privada, usa un túnel SSH por Tailscale:

```bash
ssh -N -L 3001:localhost:3001 <server-name>    # luego abre http://localhost:3001
```

<a id="probar"></a>

## Probar desde afuera

Un hostname nuevo puede quedar en caché como "no existe" hasta 30 minutos.
Pregunta directamente al servidor DNS de Cloudflare y apunta curl a la respuesta:

```bash
NS=$(dig +short NS <zone> | head -1)
IP=$(dig +short <public-host> @"$NS" | head -1)
R="--resolve <public-host>:443:$IP"
for p in / /status/x /api/status-page/x; do            # deben funcionar
  echo "$p $(curl -s $R -o /dev/null -w '%{http_code}' https://<public-host>$p)"; done
for p in /dashboard /setup /socket.io/ /api/push/x /metrics /%64ashboard; do   # deben dar 404
  echo "$p $(curl -s $R -o /dev/null -w '%{http_code}' https://<public-host>$p)"; done
```

Prueba también rutas que salen de un prefijo permitido, con `curl --path-as-is`:
`/status/../dashboard` y `/status/%2e%2e/socket.io/`. Pasan una regla de prefijo.
Lo que importa es qué responde la app. En mi caso devolvió la misma página
pública que `/`, no un handshake websocket, JSON de push ni una respuesta de
métricas. Revisa el **cuerpo**, no solo el código de estado. Los navegadores
eliminan `..` antes de enviar, así que esto solo importa con peticiones hechas a mano.

Para leer lo que Cloudflare guardó:

```bash
docker logs <cloudflared-container> 2>&1 | grep "Updated to new configuration" | tail -1
```

<a id="trampas"></a>

## Trampas

| Síntoma | Causa | Solución |
|---|---|---|
| `Provided Tunnel token is not valid` | El token se pegó dos veces | Deja un solo token en el archivo. Decodifícalo y revisa los campos `a`, `t`, `s` sin imprimirlo |
| El hostname público no resuelve | El desplegable Domain tenía otra zona seleccionada | Elige la zona correcta y borra el registro sobrante |
| Parte de la página pública da 404 | Una regex copiada traía un `│` invisible (U+2502) de una terminal con saltos de línea | Usa reglas cortas que no se partan. Busca caracteres no ASCII en el log de cloudflared |
| `route dns` escribe `<host>.<otra-zona>` | El `cert.pem` de un `cloudflared tunnel login` antiguo apunta a otra zona | Revisa la fecha de `~/.cloudflared/cert.pem`, o usa un túnel administrado remotamente |
| `Out of host capacity` | Las formas gratis se llenan en regiones pequeñas | Reintenta fuera de hora pico, prueba la otra forma gratis, o pasa a Pay As You Go |
| Te quedaste fuera | Tailscale caído o su llave expiró | Agrega una regla temporal de entrada al NSG para `<your-ip>/32` en TCP 22, arregla y bórrala. O usa la console connection |

Otros puntos del plan gratis: los recursos Always Free existen solo en la
**región principal** (home region), y esta no se puede cambiar. Oracle puede
reclamar una VM inactiva por 7 días. Crea una alerta de presupuesto al 1% para
ver cualquier gasto.

La idea es la misma en AWS: nada de entrada en el firewall de la nube, toda
conexión la inicia la VM, y la entrada es una red superpuesta con identidad
(Tailscale, o SSM Session Manager en AWS) en vez de un puerto abierto.

</div>
