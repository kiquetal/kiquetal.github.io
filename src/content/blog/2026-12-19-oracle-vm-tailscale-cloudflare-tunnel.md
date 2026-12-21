---
title:
  en: 'A Server With No Open Ports: Keys-Only SSH, Tailscale and a Cloudflare Tunnel on an Oracle Free VM'
  es: 'Un Servidor Sin Puertos Abiertos: SSH Solo con Llaves, Tailscale y un Túnel de Cloudflare en una VM Gratis de Oracle'
excerpt:
  en: 'I moved a small service to an Oracle Cloud Always Free VM and removed the user and password logic. SSH accepts keys only, the cloud firewall accepts nothing from the internet, Tailscale is the way in for me, and a Cloudflare tunnel publishes only the public part of the app.'
  es: 'Moví un servicio pequeño a una VM Always Free de Oracle Cloud y eliminé el usuario y la contraseña. SSH acepta solo llaves, el firewall de la nube no acepta nada de internet, Tailscale es mi entrada y un túnel de Cloudflare publica solo la parte pública de la app.'
date: 2026-12-21
updated: 2026-12-21
tags: ['oracle-cloud', 'tailscale', 'cloudflare-tunnel', 'ssh', 'homelab', 'security', 'docker']
draft: false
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

**Decision record**

- **Goal:** a server nobody on the internet can connect to, that still serves one public page.
- **Constraints:** one VM on the Oracle Always Free tier, no paid services, and I reach it from a laptop on my ISP connection.
- **Decision:** no inbound port at all. Keys-only SSH reached over Tailscale, and a Cloudflare tunnel that publishes only the public paths of one app.
- **Main risk I accept:** the accounts around the VM (Tailscale, Cloudflare, Oracle) and any bug in the public app are still ways in. No firewall rule covers them.

**Contents**

- [What I tested and what I did not](#tested)
- [The picture](#picture)
- [AWS to OCI: where they differ](#aws-oci)
- [Step 1: remove the password logic](#keys-only)
- [Step 2: close the cloud firewall](#firewall)
- [Step 3: Tailscale as the only way in](#tailscale)
- [Step 4: Cloudflare tunnel for the public part](#tunnel)
- [Test it from outside](#test)
- [What this protects against, and what it does not](#threats)
- [Why Tailscale, and not something else](#why-not)
- [Traps](#traps)
- [Fact-check & resources](#fact-check)

<a id="tested"></a>

## What I tested and what I did not

| Part | Tested on the real VM |
|---|---|
| Empty security list plus rules in an NSG | yes |
| Tailscale from the signed apt repository, SSH only over Tailscale | yes |
| SSH hardening drop-in, unattended upgrades, Docker bound to `127.0.0.1` | yes |
| Cloudflare tunnel in Docker Compose with path rules | yes |
| Open port 22 for my `/32`, install Tailscale, delete the rule (Step 3) | yes |
| cloud-init joining Tailscale at first boot, so 22 is never open | **no** (not in the main flow) |
| Tagged node and the Tailscale access policy | **no** (not in the main flow) |

The main flow is the one I ran: port 22 open for my own address first, closed
after Tailscale works. The untested ideas are marked as such. Run them once on a
throwaway VM before you rely on them.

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

![Final state: no inbound path, Tailscale for me, Cloudflare tunnel for visitors](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/final-state.png?v=1)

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
| Ingress | `0.0.0.0/0` | ICMP type 3 code 4 | Path MTU discovery. Oracle's docs call this rule critical when stateless rules are used, and the default security list includes it. I keep it as a precaution with stateful rules |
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

Port 22 is closed from Step 2, and I need it for a few minutes to install
Tailscale. So I open it for my own address only, and then remove it. This is how
I built the real VM.

![Port 22 lifecycle: open for my IP only, install Tailscale, delete the rule, verify](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/port-22-lifecycle.png?v=1)

**1. Open port 22 for me only.** Add an NSG ingress rule: TCP 22 from
`<your-ip>/32`, never `0.0.0.0/0`. The image's iptables already allows 22, so
this rule is enough.

**2. Install Tailscale over SSH.** I use Tailscale's signed apt repository, not a
script piped into a shell. Apply the keys-only drop-in from Step 1 in the same
session.

```bash
curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.noarmor.gpg | sudo tee /usr/share/keyrings/tailscale-archive-keyring.gpg >/dev/null
curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.tailscale-keyring.list | sudo tee /etc/apt/sources.list.d/tailscale.list
sudo apt-get update && sudo apt-get install -y tailscale
sudo tailscale up --hostname=<server-name>      # prints a login URL, open it in a browser
```

Change `noble` if your Ubuntu release is different. Tailscale adds its own
`ts-input` chain at the top of `INPUT`, which accepts traffic on `tailscale0`, so
SSH over Tailscale passes before the image's other rules. Do not run
`netfilter-persistent save` later: it would write Tailscale's chain into
`/etc/iptables/rules.v4`.

**3. Check the new path before touching the rule.** From the laptop, on Tailscale:

```bash
ssh -i ~/.ssh/<key> ubuntu@<vm-tailscale-ip> hostname
```

If this fails, the NSG rule is still there and you can fix it.

**4. Delete the NSG rule.** Port 22 is closed again.

**5. Verify that it is closed:**

```bash
ssh -i ~/.ssh/<key> ubuntu@<vm-tailscale-ip> hostname                              # works
timeout 6 bash -c 'echo > /dev/tcp/<vm-public-ip>/22' && echo OPEN || echo closed  # closed
ssh -o BatchMode=yes -o ConnectTimeout=8 ubuntu@<vm-public-ip> true                # timed out
```

On the VM, `ss -ltn` should show `:22` and your service on `127.0.0.1` only, and
`sudo iptables -S INPUT | head -3` should start with `-A INPUT -j ts-input`.

If Tailscale breaks later, repeat step 1 the same way, fix it, and delete the
rule again. The other fallback is the console connection, which needs a local
user password set up while you still have access.

In `~/.ssh/config`, use the Tailscale IP as `HostName`, not the MagicDNS name, so
it works even when Tailscale's DNS does not.

If you also run Tailscale on a Windows machine, turn on unattended mode
(`tailscale set --unattended`). Without it, Tailscale stays disconnected after a
reboot until someone logs in, and the machine is unreachable after a power cut.

**What happens when I connect.** This is the path of one `ssh` command once the
port is closed. The laptop and the VM both keep an outbound connection to
Tailscale's control server, so the laptop learns the VM's key and endpoints
there. The SSH packets then travel inside WireGuard, directly or through a
Tailscale relay. On the VM, `ts-input` accepts them on `tailscale0` before the
image's other rules, and `sshd` offers only `publickey`.

![Sequence: SSH over Tailscale, from the laptop to sshd, with no inbound rule at Oracle](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/ssh-over-tailscale-en.png?v=1)

**Not in my build, and not tested:** joining Tailscale from a cloud-init script
at first boot, so port 22 is never opened, and a tagged node with an access
policy that lets my devices reach the server but not the server reach my
devices. Tagged nodes also have key expiry disabled by default, which avoids a
lockout when the node key expires after about 180 days. I list these as possible
next steps. Test them on a throwaway VM before relying on them.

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

![Tunnel path rules: matching paths go through the tunnel, everything else gets a 404 at Cloudflare](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/tunnel-path-rules.png?v=1)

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

<a id="threats"></a>

## What this protects against, and what it does not

"No open ports" is a claim about the network. It says nothing about the other
ways in.

| Threat | Covered? | Why |
|---|---|---|
| Internet scans and probes of the VM's ports | Yes | No inbound rule allows any TCP or UDP port. Oracle drops the packets, so a scan times out |
| SSH password guessing | Yes | Keys only. `sshd -T` shows passwords off, and port 22 is not reachable from the internet anyway |
| Someone reaches the admin pages through the tunnel | Mostly | Path rules return 404 at Cloudflare. The `../` edge case reaches the app, so the app must answer safely |
| A bug in the public part of the app | **No** | The tunnel exposes those paths on purpose. Keep the app updated and publish as few paths as possible |
| Stolen laptop with the SSH key and Tailscale logged in | **No** | The key and the network path are both on that machine. Protect the key with a passphrase, and remove the device in the Tailscale admin console if it is lost |
| Compromised Tailscale account | Partly | An attacker can add a device and reach port 22, but still needs an SSH key. Network access alone is not enough |
| Compromised Cloudflare account, or a leaked `TUNNEL_TOKEN` | **No** | They can change the routes to publish more paths. Keep the token in a mode 600 file outside git, and rotate it if it leaks |
| The VM itself is compromised through the app | **No** | Outbound is open, so the VM can call out. The tagged-node policy (not tested) would at least stop it from starting connections to my devices |
| Someone gets into the Oracle account or console | **No** | That bypasses every rule above. Use MFA, and a separate IAM user for routine CLI use |
| The VM goes away (idle reclamation, a bad change) | **No** | This is availability. Keep a second, external check and nothing on the VM that cannot be recreated |

What the design gives me: reaching port 22 takes both a Tailscale connection and
an SSH key, and the public side is limited to a list of paths. What it does not
give me is protection from a bug in the app that the tunnel publishes, or from
the accounts (Tailscale, Cloudflare, Oracle) that sit around the VM. Each of
those accounts is a way in that no firewall rule covers.

<a id="why-not"></a>

## Why Tailscale, and not something else

The rule I started from was **no inbound port at all**, so any way in has to work
from connections the VM starts itself.

| Option | What it gives | Why I did not pick it |
|---|---|---|
| Open port 22 to the internet, keys only | Simplest | It is an open port. Scans and probes arrive all day, and a bug in sshd is reachable |
| Open port 22 to my IP only | Small exposure | My home address changes, and a rule I forget to update locks me out. It is still an open port |
| OCI Bastion service | Managed by Oracle, no software on my side | Oracle-only, and sessions are time-limited. It is built for reaching private subnets, which is not my layout |
| Plain WireGuard | No third party, very small | The VM must listen on a UDP port, so it is an open port. I also manage keys, peers and NAT traversal myself |
| Cloudflare Access for SSH | One vendor for the public page and for SSH | SSH would depend on the same account that publishes the tunnel. If that account is compromised, both are |
| **Tailscale** | Outbound only, identity-checked, works behind NAT, relays when a direct path fails | The coordination service is a third party, and my Tailscale account becomes a way in |

I picked Tailscale because it is the only option here that gives me private SSH
with the VM listening on nothing. The cost is the last row: a third party
coordinates the connection, and my Tailscale account is something I must protect
(see the threat model above). Keys-only SSH helps, because reaching port 22 over
Tailscale still needs the SSH key. I keep Cloudflare for the public page only, so
one compromised account does not give access to both paths.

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
so check which region is your home region before you create the VM. Oracle may reclaim a VM idle for 7 days.
Set a budget alert at 1% so any spending is visible.

The idea is the same on AWS: nothing inbound at the cloud firewall, every
connection starts from the VM, and the way in is an identity-checked overlay
(Tailscale, or SSM Session Manager on AWS) instead of an open port.

<a id="fact-check"></a>

## Fact-check & resources

Checked against the vendors' documentation on 19 Dec 2026. Where the docs do not
cover a claim, the next section says so.

- Security lists and NSGs are added together: the rules that apply to a VNIC are
  "the union" of its subnet's security lists and its NSGs, and a packet is allowed
  if any rule allows it. Rules are stateful by default. The ICMP type 3 code 4
  rule is called critical when stateless rules are used. The default security list
  has no ping rule — [Oracle: Security Rules](https://docs.oracle.com/en-us/iaas/Content/Network/Concepts/securityrules.htm)
- Always Free compute is in the home region. `VM.Standard.A1.Flex` is 1,500 OCPU
  hours and 9,000 GB hours a month, which is 2 OCPUs and 12 GB. An instance is
  idle, and may be reclaimed, if over 7 days CPU (95th percentile) and network are
  under 20%, and memory too on A1 — [Oracle: Always Free Resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)
- OCI Bastion gives restricted, time-limited access to targets without public
  endpoints, is tied to one VCN, and its managed SSH sessions need the Oracle
  Cloud Agent Bastion plugin — [Oracle: Bastion Overview](https://docs.oracle.com/en-us/iaas/Content/Bastion/Concepts/bastionoverview.htm)
- Tagged devices have key expiry disabled by default — [Tailscale: Tagged Nodes No Longer Require Key Renewal](https://tailscale.com/blog/tagged-key-expiry)
- The default node key expiry for new tailnets is 180 days — [Tailscale: Key expiry](https://tailscale.com/docs/features/access-control/key-expiry)
- Windows unattended mode keeps Tailscale running after the user logs out or the
  device restarts — [Tailscale: Run unattended](https://tailscale.com/docs/how-to/run-unattended)
- `cloudflared` needs outbound access to Cloudflare on port 7844 (UDP for QUIC,
  TCP for HTTP/2) and no inbound rule — [Cloudflare: Tunnel with firewall](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/tunnel-with-firewall/)
- A tunnel's ingress rules must end with a catch-all rule, such as
  `http_status:404` — [Cloudflare: Configuration file](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/configuration-file/)
- For `sshd_config`, the first obtained value of a keyword is used —
  [OpenBSD: sshd_config(5)](https://man.openbsd.org/sshd_config)
- Docker routes published-port traffic in the `nat` table, before the `INPUT`
  chain that ufw uses, so it ignores those firewall rules — [Docker: Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
- A published port with no address, such as `-p 8080:80`, is available on all host
  addresses. On a user-defined bridge network (the kind Compose creates),
  containers resolve each other by name — [Docker: Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)

**Not covered by the docs I checked, so these come from my own VM:**

- That Ubuntu reads `sshd_config.d` drop-ins at the top of `sshd_config`, so a
  file named `10-...` wins over `50-cloud-init.conf`. The docs say the first value
  wins. I confirmed the resulting values with `sshd -T` on the real VM.
- The `ts-input` chain Tailscale puts at the top of `INPUT` on Linux. I saw it on
  the VM. Tailscale's GitHub issues discuss it, but I found no page in its docs.
- That path rules in a remotely managed tunnel match as regular expressions, and
  how `/status/../dashboard` and `%2e%2e` reach the app. I tested this against my
  own tunnel. The results depend on the app, so test your own.
- The Docker embedded DNS address `127.0.0.11`. Docs describe name resolution on
  user-defined networks, and the address comes from a container's resolver setup.

One point to check on your side: the Always Free limits and the idle thresholds
change. Oracle's Always Free page said 2 OCPUs and 12 GB when I checked, and some
older write-ups still say 4 OCPUs and 24 GB.

*No account IDs, OCIDs, public IPs, tunnel IDs, tokens or auth keys appear in this
post. Names in angle brackets are placeholders.*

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

**Registro de decisión**

- **Objetivo:** un servidor al que nadie en internet pueda conectarse, que aun así sirva una página pública.
- **Restricciones:** una VM en el plan Always Free de Oracle, sin servicios de pago, y entro desde una laptop con la conexión de mi proveedor de internet.
- **Decisión:** ningún puerto de entrada. SSH solo con llaves alcanzado por Tailscale, y un túnel de Cloudflare que publica solo las rutas públicas de una app.
- **Riesgo principal que acepto:** las cuentas alrededor de la VM (Tailscale, Cloudflare, Oracle) y cualquier bug en la app pública siguen siendo entradas. Ninguna regla de firewall las cubre.

**Contenido**

- [Qué probé y qué no](#probado)
- [El esquema](#esquema)
- [AWS a OCI: dónde difieren](#aws-oci-es)
- [Paso 1: quitar la lógica de contraseña](#solo-llaves)
- [Paso 2: cerrar el firewall de la nube](#firewall-es)
- [Paso 3: Tailscale como única entrada](#tailscale-es)
- [Paso 4: túnel de Cloudflare para la parte pública](#tunel)
- [Probar desde afuera](#probar)
- [Contra qué protege esto, y contra qué no](#amenazas)
- [Por qué Tailscale, y no otra cosa](#por-que-no)
- [Trampas](#trampas)
- [Verificación de datos y recursos](#verificacion)

<a id="probado"></a>

## Qué probé y qué no

| Parte | Probado en la VM real |
|---|---|
| Security list vacía más reglas en un NSG | sí |
| Tailscale desde el repositorio apt firmado, SSH solo por Tailscale | sí |
| Archivo drop-in de SSH, actualizaciones automáticas, Docker en `127.0.0.1` | sí |
| Túnel de Cloudflare en Docker Compose con reglas por ruta | sí |
| Abrir el puerto 22 para mi `/32`, instalar Tailscale, borrar la regla (Paso 3) | sí |
| cloud-init uniendo Tailscale en el primer arranque, para que el 22 nunca se abra | **no** (fuera del flujo principal) |
| Nodo con etiqueta y la política de acceso de Tailscale | **no** (fuera del flujo principal) |

El flujo principal es el que ejecuté: puerto 22 abierto primero para mi propia
dirección, cerrado cuando Tailscale funciona. Las ideas sin probar están
marcadas como tales. Pruébalas en una VM desechable antes de depender de ellas.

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

![Estado final: sin entrada, Tailscale para mí, túnel de Cloudflare para visitantes](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/final-state.png?v=1)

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
| Entrada | `0.0.0.0/0` | ICMP tipo 3 código 4 | Path MTU discovery. La documentación de Oracle llama crítica a esta regla cuando se usan reglas stateless, y la security list por defecto la incluye. La mantengo como precaución con reglas stateful |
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

El puerto 22 está cerrado desde el Paso 2, y lo necesito unos minutos para
instalar Tailscale. Entonces lo abro solo para mi propia dirección y después lo
quito. Así construí la VM real.

![Ciclo de vida del puerto 22: abierto solo para mi IP, instalar Tailscale, borrar la regla, verificar](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/port-22-lifecycle.png?v=1)

**1. Abrir el puerto 22 solo para mí.** Agrega una regla de entrada al NSG: TCP 22
desde `<your-ip>/32`, nunca `0.0.0.0/0`. El iptables de la imagen ya permite el
22, así que esta regla basta.

**2. Instalar Tailscale por SSH.** Uso el repositorio apt firmado de Tailscale,
no un script enviado a un shell. Aplica en la misma sesión el drop-in de solo
llaves del Paso 1.

```bash
curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.noarmor.gpg | sudo tee /usr/share/keyrings/tailscale-archive-keyring.gpg >/dev/null
curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.tailscale-keyring.list | sudo tee /etc/apt/sources.list.d/tailscale.list
sudo apt-get update && sudo apt-get install -y tailscale
sudo tailscale up --hostname=<server-name>      # imprime una URL de login, ábrela en el navegador
```

Cambia `noble` si tu versión de Ubuntu es otra. Tailscale agrega su propia cadena
`ts-input` al inicio de `INPUT`, que acepta el tráfico en `tailscale0`, así que
SSH por Tailscale pasa antes que las otras reglas de la imagen. No ejecutes
`netfilter-persistent save` después: escribiría la cadena de Tailscale en
`/etc/iptables/rules.v4`.

**3. Comprobar el nuevo camino antes de tocar la regla.** Desde la laptop, con Tailscale:

```bash
ssh -i ~/.ssh/<key> ubuntu@<vm-tailscale-ip> hostname
```

Si falla, la regla del NSG sigue ahí y puedes arreglarlo.

**4. Borrar la regla del NSG.** El puerto 22 vuelve a estar cerrado.

**5. Verificar que está cerrado:**

```bash
ssh -i ~/.ssh/<key> ubuntu@<vm-tailscale-ip> hostname                              # funciona
timeout 6 bash -c 'echo > /dev/tcp/<vm-public-ip>/22' && echo OPEN || echo closed  # closed
ssh -o BatchMode=yes -o ConnectTimeout=8 ubuntu@<vm-public-ip> true                # timeout
```

En la VM, `ss -ltn` debe mostrar `:22` y tu servicio solo en `127.0.0.1`, y
`sudo iptables -S INPUT | head -3` debe empezar con `-A INPUT -j ts-input`.

Si Tailscale se rompe después, repite el punto 1 igual, arregla y borra la regla
otra vez. El otro respaldo es la console connection, que necesita la contraseña
de un usuario local configurada mientras aún tienes acceso.

En `~/.ssh/config`, usa la IP de Tailscale como `HostName`, no el nombre
MagicDNS, para que funcione aunque el DNS de Tailscale no lo haga.

Si además usas Tailscale en una máquina Windows, activa el modo desatendido
(`tailscale set --unattended`). Sin él, Tailscale queda desconectado tras un
reinicio hasta que alguien inicia sesión, y la máquina es inalcanzable después de
un corte de luz.

**Qué pasa cuando me conecto.** Este es el camino de un comando `ssh` con el
puerto cerrado. La laptop y la VM mantienen una conexión saliente al servidor de
control de Tailscale, y así la laptop conoce la llave y los endpoints de la VM.
Los paquetes SSH viajan dentro de WireGuard, directos o por un relay de
Tailscale. En la VM, `ts-input` los acepta en `tailscale0` antes que las demás
reglas de la imagen, y `sshd` ofrece solo `publickey`.

![Secuencia: SSH sobre Tailscale, de la laptop a sshd, sin regla de entrada en Oracle](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/ssh-over-tailscale-es.png?v=1)

**No está en mi build y no lo probé:** unir Tailscale desde un script cloud-init
en el primer arranque, para que el puerto 22 nunca se abra, y un nodo con
etiqueta (tag) y una política de acceso que deja a mis dispositivos llegar al
servidor pero no al servidor llegar a mis dispositivos. Los nodos con etiqueta
también tienen la expiración de llave desactivada por defecto, lo que evita
quedarse fuera cuando la llave del nodo expira a los ~180 días. Los dejo como
posibles siguientes pasos. Pruébalos en una VM desechable antes de depender de ellos.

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

![Reglas de ruta del túnel: las rutas que coinciden pasan por el túnel, el resto recibe 404 en Cloudflare](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel/tunnel-path-rules.png?v=1)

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

<a id="amenazas"></a>

## Contra qué protege esto, y contra qué no

"Sin puertos abiertos" es una afirmación sobre la red. No dice nada de las otras
formas de entrar.

| Amenaza | ¿Cubierta? | Por qué |
|---|---|---|
| Escaneos y sondeos de los puertos de la VM desde internet | Sí | Ninguna regla de entrada permite TCP o UDP. Oracle descarta los paquetes y el escaneo da timeout |
| Adivinar la contraseña de SSH | Sí | Solo llaves. `sshd -T` muestra las contraseñas apagadas, y el puerto 22 no es alcanzable desde internet |
| Alguien llega a las páginas de admin por el túnel | En su mayoría | Las reglas de ruta devuelven 404 en Cloudflare. El caso `../` llega a la app, así que la app debe responder de forma segura |
| Un bug en la parte pública de la app | **No** | El túnel expone esas rutas a propósito. Mantén la app actualizada y publica la menor cantidad de rutas posible |
| Laptop robada con la llave SSH y Tailscale iniciado | **No** | La llave y el camino de red están en esa máquina. Protege la llave con una frase de contraseña y, si se pierde, quita el dispositivo en la consola de Tailscale |
| Cuenta de Tailscale comprometida | Parcial | Un atacante puede agregar un dispositivo y llegar al puerto 22, pero aún necesita una llave SSH. El acceso de red solo no basta |
| Cuenta de Cloudflare comprometida, o un `TUNNEL_TOKEN` filtrado | **No** | Pueden cambiar las rutas para publicar más. Guarda el token en un archivo modo 600 fuera de git y rótalo si se filtra |
| La propia VM comprometida a través de la app | **No** | La salida está abierta, así que la VM puede llamar hacia afuera. La política del nodo con etiqueta (sin probar) al menos le impediría iniciar conexiones a mis dispositivos |
| Alguien entra a la cuenta o a la consola de Oracle | **No** | Eso se salta todas las reglas anteriores. Usa MFA y un usuario IAM aparte para el uso rutinario de la CLI |
| La VM desaparece (reclamación por inactividad, un cambio malo) | **No** | Es disponibilidad. Mantén una verificación externa y nada en la VM que no se pueda recrear |

Lo que me da el diseño: llegar al puerto 22 exige una conexión Tailscale y una
llave SSH, y el lado público se limita a una lista de rutas. Lo que no me da es
protección contra un bug en la app que el túnel publica, ni contra las cuentas
(Tailscale, Cloudflare, Oracle) que rodean la VM. Cada una de esas cuentas es una
entrada que ninguna regla de firewall cubre.

<a id="por-que-no"></a>

## Por qué Tailscale, y no otra cosa

La regla de partida fue **ningún puerto de entrada**, así que cualquier camino de
acceso tiene que funcionar con conexiones que la propia VM inicia.

| Opción | Qué da | Por qué no la elegí |
|---|---|---|
| Abrir el puerto 22 a internet, solo llaves | Lo más simple | Es un puerto abierto. Llegan escaneos y sondeos todo el día, y un bug en sshd es alcanzable |
| Abrir el puerto 22 solo a mi IP | Poca exposición | Mi dirección de casa cambia, y una regla que olvido actualizar me deja fuera. Sigue siendo un puerto abierto |
| Servicio OCI Bastion | Lo administra Oracle, sin software de mi lado | Solo Oracle, y las sesiones tienen tiempo límite. Está hecho para llegar a subredes privadas, que no es mi esquema |
| WireGuard simple | Sin terceros, muy pequeño | La VM debe escuchar en un puerto UDP, o sea un puerto abierto. Además administro yo las llaves, los pares y el NAT |
| Cloudflare Access para SSH | Un solo proveedor para la página pública y para SSH | SSH dependería de la misma cuenta que publica el túnel. Si esa cuenta se compromete, caen ambos |
| **Tailscale** | Solo saliente, con identidad, funciona detrás de NAT, usa relays si falla el camino directo | El servicio de coordinación es un tercero, y mi cuenta de Tailscale pasa a ser una entrada |

Elegí Tailscale porque es la única opción de esta lista que me da SSH privado con
la VM sin escuchar en nada. El costo es la última fila: un tercero coordina la
conexión, y mi cuenta de Tailscale es algo que debo proteger (ver el modelo de
amenazas arriba). SSH solo con llaves ayuda, porque llegar al puerto 22 por
Tailscale aún exige la llave SSH. Dejo Cloudflare solo para la página pública,
así una cuenta comprometida no da acceso a ambos caminos.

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
**región principal** (home region), así que revisa cuál es antes de crear la VM. Oracle puede
reclamar una VM inactiva por 7 días. Crea una alerta de presupuesto al 1% para
ver cualquier gasto.

La idea es la misma en AWS: nada de entrada en el firewall de la nube, toda
conexión la inicia la VM, y la entrada es una red superpuesta con identidad
(Tailscale, o SSM Session Manager en AWS) en vez de un puerto abierto.

<a id="verificacion"></a>

## Verificación de datos y recursos

Verificado contra la documentación de los proveedores el 19 de diciembre de 2026.
Donde la documentación no cubre una afirmación, la siguiente sección lo dice.

- Las security lists y los NSG se suman: las reglas que aplican a una VNIC son
  "la unión" de las security lists de su subred y sus NSG, y un paquete se permite
  si cualquier regla lo permite. Las reglas son stateful por defecto. La regla
  ICMP tipo 3 código 4 se llama crítica cuando se usan reglas stateless. La
  security list por defecto no tiene regla de ping — [Oracle: Security Rules](https://docs.oracle.com/en-us/iaas/Content/Network/Concepts/securityrules.htm)
- El cómputo Always Free está en la región principal. `VM.Standard.A1.Flex` son
  1.500 horas de OCPU y 9.000 horas de GB al mes, o sea 2 OCPU y 12 GB. Una
  instancia está inactiva, y puede ser reclamada, si en 7 días la CPU (percentil
  95) y la red están bajo 20%, y la memoria también en A1 — [Oracle: Always Free Resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)
- OCI Bastion da acceso restringido y limitado en el tiempo a destinos sin
  endpoints públicos, está ligado a una sola VCN, y sus sesiones SSH administradas
  necesitan el plugin Bastion del Oracle Cloud Agent — [Oracle: Bastion Overview](https://docs.oracle.com/en-us/iaas/Content/Bastion/Concepts/bastionoverview.htm)
- Los dispositivos con etiqueta tienen la expiración de llave desactivada por
  defecto — [Tailscale: Tagged Nodes No Longer Require Key Renewal](https://tailscale.com/blog/tagged-key-expiry)
- La expiración por defecto de la llave de nodo en tailnets nuevas es de 180 días —
  [Tailscale: Key expiry](https://tailscale.com/docs/features/access-control/key-expiry)
- El modo desatendido de Windows mantiene Tailscale en marcha cuando el usuario
  cierra sesión o el equipo se reinicia — [Tailscale: Run unattended](https://tailscale.com/docs/how-to/run-unattended)
- `cloudflared` necesita acceso saliente a Cloudflare por el puerto 7844 (UDP para
  QUIC, TCP para HTTP/2) y ninguna regla de entrada — [Cloudflare: Tunnel with firewall](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/tunnel-with-firewall/)
- Las reglas ingress de un túnel deben terminar con una regla comodín, como
  `http_status:404` — [Cloudflare: Configuration file](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/configuration-file/)
- En `sshd_config`, se usa el primer valor obtenido de una palabra clave —
  [OpenBSD: sshd_config(5)](https://man.openbsd.org/sshd_config)
- Docker enruta el tráfico de puertos publicados en la tabla `nat`, antes de la
  cadena `INPUT` que usa ufw, así que ignora esas reglas — [Docker: Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
- Un puerto publicado sin dirección, como `-p 8080:80`, queda disponible en todas
  las direcciones del host. En una red bridge definida por el usuario (la que crea
  Compose), los contenedores se resuelven por nombre — [Docker: Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)

**No cubierto por la documentación que revisé, así que viene de mi propia VM:**

- Que Ubuntu lee los drop-ins de `sshd_config.d` al inicio de `sshd_config`, así
  que un archivo llamado `10-...` gana sobre `50-cloud-init.conf`. La
  documentación dice que gana el primer valor. Confirmé los valores resultantes con
  `sshd -T` en la VM real.
- La cadena `ts-input` que Tailscale pone al inicio de `INPUT` en Linux. La vi en
  la VM. Los issues de GitHub de Tailscale hablan de ella, pero no encontré una
  página en su documentación.
- Que las reglas de ruta de un túnel administrado remotamente coinciden como
  expresiones regulares, y cómo `/status/../dashboard` y `%2e%2e` llegan a la app.
  Lo probé contra mi propio túnel. Los resultados dependen de la app, así que
  prueba la tuya.
- La dirección del DNS embebido de Docker, `127.0.0.11`. La documentación describe
  la resolución de nombres en redes definidas por el usuario, y la dirección sale
  de la configuración del resolver de un contenedor.

Un punto a revisar por tu cuenta: los límites de Always Free y los umbrales de
inactividad cambian. La página de Always Free de Oracle decía 2 OCPU y 12 GB
cuando la revisé, y algunos artículos más viejos aún dicen 4 OCPU y 24 GB.

*Ningún ID de cuenta, OCID, IP pública, ID de túnel, token ni auth key aparece en
este post. Los nombres entre corchetes angulares son marcadores.*

</div>
