---
title:
  en: 'AWS Site-to-Site VPN with pfSense and BGP: Step by Step, and Why the Tunnel Says 0.0.0.0/0'
  es: 'AWS Site-to-Site VPN con pfSense y BGP: Paso a Paso, y Por Qué el Túnel Dice 0.0.0.0/0'
excerpt:
  en: 'Building a hybrid network between an office behind pfSense and an AWS VPC. The tunnel came up, then dropped, then came up with zero routes. This post walks the whole path with an imaginary VPC: the VGW, route propagation, the VTI, FRR and BGP, the link-local inside IPs, and why Phase 2 must use 0.0.0.0/0 even though you never route the internet through it.'
  es: 'Construyendo una red híbrida entre una oficina detrás de pfSense y una VPC de AWS. El túnel subió, se cayó, y volvió a subir con cero rutas. Este post recorre todo el camino con una VPC imaginaria: el VGW, la propagación de rutas, la VTI, FRR y BGP, las IPs internas link-local, y por qué la Fase 2 debe usar 0.0.0.0/0 aunque nunca enrutes internet por ahí.'
date: 2026-11-21
tags: ['aws', 'vpn', 'site-to-site', 'pfsense', 'bgp', 'frr', 'networking', 'hybrid-cloud', 'troubleshooting']
draft: false
updated: 2026-12-04
---

<div class="lang-en">

I connected an office network behind a pfSense firewall to an AWS VPC with a
Site-to-Site VPN and BGP. It took longer than the AWS side suggested. The
tunnel came up, dropped on the first rekey, came up again, and then showed
**0 BGP routes**. This post is the path I would have wanted on day one, with
the trouble included.

To keep it reusable, everything below uses an **imaginary VPC and imaginary
addresses**. Only the structure is real.

**Contents**

- [The big picture](#big-picture)
- [The imaginary environment](#environment)
- [Step 1: the AWS side](#aws-side)
- [Step 2: the three layers of addresses](#three-layers)
- [Step 3: pfSense Phase 1 and Phase 2](#pfsense-ipsec)
- [Why Phase 2 says 0.0.0.0/0](#why-zero)
- [Step 4: the VTI and the inside IPs](#vti)
- [Step 5: FRR and BGP](#frr)
- [Step 6: hybrid routes in the VPC](#hybrid-routes)
- [Names: reaching a private hosted zone](#dns)
- [The trouble, in order](#trouble)
- [Checklist](#checklist)

<a id="big-picture"></a>

## The big picture

```
 OFFICE (on-prem)                                   AWS us-east-1
 LAN 192.168.10.0/24                                VPC 10.20.0.0/22
        |                                                  |
   +----+------+      IPsec tunnel 1 (BGP)          +------+-------+
   |  pfSense  |=====================================|     VGW      |
   |  FRR/BGP  |      IPsec tunnel 2 (BGP)          | (AS 64512)   |
   | AS 65000  |=====================================|              |
   +-----------+                                     +------+-------+
   public 203.0.113.10                                      |
                                                     route propagation
                                                            |
                                                  +---------+---------+
                                                  | private route     |
                                                  | table:            |
                                                  | 10.20.0.0/22 local|
                                                  | 192.168.10.0/24   |
                                                  |   -> vgw (BGP)    |
                                                  +-------------------+
```

![Architecture of the hybrid network, in AWS diagram style. The office users on LAN 192.168.10.0/24 reach pfSense (customer gateway, ASN 65000, routed VTI with 0.0.0.0/0 selectors, PFS 16, FRR announcing 192.168.10.0/24). Two IPsec tunnels with BGP reach the VGW (ASN 64512) in VPC 10.20.0.0/22. The VGW propagates 192.168.10.0/24 into the private route table. Traffic to 10.20.x.x reaches the internal ALB, ECS and RDS in the private subnets, where security groups must allow the office CIDR. The public subnets have no VGW propagation.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/hybrid-architecture-en.png)

Two ideas carry the whole post:

1. The VPN is **two things stacked**: an IPsec tunnel (encryption) and a
   routing protocol on top of it (BGP, which says who owns which network).
2. AWS **does not attach the VPN to a subnet**. It attaches to the VPC through
   a Virtual Private Gateway (VGW), and subnets learn on-prem routes through
   **route propagation** on their route table.

<a id="environment"></a>

## The imaginary environment

| Item | Value |
|---|---|
| VPC CIDR | `10.20.0.0/22` |
| Private subnets | `10.20.2.0/25`, `10.20.2.128/25`, `10.20.3.0/25`, `10.20.3.128/25` |
| Office LAN | `192.168.10.0/24` (must not overlap the VPC) |
| pfSense public IP | `203.0.113.10` (documentation range) |
| AWS tunnel 1 outside IP | `198.51.100.21` |
| Inside network, tunnel 1 | `169.254.10.0/30` (AWS `.1`, pfSense `.2`) |
| ASNs | pfSense `65000`, AWS `64512` |

<a id="aws-side"></a>

## Step 1: the AWS side

Four resources, in this order:

1. **Virtual Private Gateway** with Amazon-side ASN `64512`, attached to the VPC.
2. **Route propagation** enabled on the **private** route table. Do this early.
   With no VPN connection yet it changes nothing, and it means routes show up
   the moment BGP learns them.
3. **Customer Gateway**: the *public IP* of the pfSense box and its ASN `65000`.
   It takes an IPv4 address only. AWS never resolves a DNS name here.
4. **VPN connection** (type `ipsec.1`, dynamic routing). AWS creates **two
   tunnels** in different AZ endpoints and generates a pre-shared key for each.

A rule I kept: propagate only into the route tables that need on-prem. In my
setup the public subnets have no propagation, so only private subnets can talk
to the office.

```hcl
resource "aws_vpn_gateway" "this" {
  amazon_side_asn = 64512
}

resource "aws_vpn_gateway_attachment" "this" {
  vpc_id         = var.vpc_id
  vpn_gateway_id = aws_vpn_gateway.this.id
}

resource "aws_vpn_gateway_route_propagation" "private" {
  vpn_gateway_id = aws_vpn_gateway.this.id
  route_table_id = var.private_route_table_id
}

resource "aws_customer_gateway" "office" {
  bgp_asn    = 65000
  ip_address = "203.0.113.10"
  type       = "ipsec.1"
}

resource "aws_vpn_connection" "this" {
  vpn_gateway_id      = aws_vpn_gateway.this.id
  customer_gateway_id = aws_customer_gateway.office.id
  type                = "ipsec.1"
  static_routes_only  = false # BGP
}
```

One VPN connection always creates **two tunnels**, each on a different AWS endpoint. That is why the network admin needs the values for **both**: the two AWS outside IPs (the remote gateways), the two inside `/30` networks with the AWS and pfSense address of each, the two ASNs, and the two pre-shared keys. AWS can replace an endpoint during maintenance, so with only one tunnel configured you lose the link when that happens.

![Values to hand to the network admin. One Site-to-Site VPN connection creates two tunnels. Tunnel 1 has AWS outside IP 198.51.100.21, inside network 169.254.10.0/30 with AWS 169.254.10.1 and pfSense 169.254.10.2, and its key in secret vpn/demo/tunnel1. Tunnel 2 has 198.51.100.77, 169.254.20.0/30, and secret vpn/demo/tunnel2. The admin reads the keys from Secrets Manager through IAM, never by chat or git, and builds AWS_T1 and AWS_T2 on pfSense.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/tunnel-handoff-en.png)

Keep the pre-shared keys out of chat and git. I copy them into Secrets Manager
so the network team reads them from there.

<a id="three-layers"></a>

## Step 2: the three layers of addresses

This is the part that confused me most. A single VPN carries **three different
sets of IPs**, and each answers a different question.

| Layer | Addresses (imaginary) | Who uses them | Question it answers |
|---|---|---|---|
| **Outside IPs** | `203.0.113.10` <-> `198.51.100.21` | IPsec (IKE, ESP) | How do the two gateways find each other over the internet? |
| **Inside IPs** | `169.254.10.2` <-> `169.254.10.1` | BGP session, tunnel health | How do the two routers talk *inside* the tunnel? |
| **Your CIDRs** | `192.168.10.0/24` <-> `10.20.0.0/22` | Real application traffic | Which networks are reachable through the tunnel? |

![Three nested layers of addresses in one VPN. Outside IPs 203.0.113.10 and 198.51.100.21 carry the IPsec tunnel. Inside link-local IPs 169.254.10.2 and 169.254.10.1 carry the BGP session. Inside that, the real traffic flows between 192.168.10.0/24 and 10.20.0.0/22.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/three-layers-en.png)

The **inside IPs** are a `/30` out of the link-local range `169.254.0.0/16`.
AWS picks one `/30` per tunnel. Both ends get one usable address, and the BGP
session runs between them. Three details matter:

- A `/30` has four addresses. The first (`.0`) is the network and the last
  (`.3`) is the broadcast, so only `.1` and `.2` are usable. In my real setup
  I almost configured the network address by mistake.
- These IPs exist **only inside the tunnel**. They are not in your LAN and not
  in your VPC. Nothing else should route to them.
- That has a side effect. A service on the pfSense box that sends traffic out
  of the tunnel interface uses the `169.254` address as its source, and AWS has
  no route back to it. I hit this with DNS forwarding: the resolver must be
  told to send queries from the **LAN** interface instead of the VTI.

<a id="pfsense-ipsec"></a>

## Step 3: pfSense Phase 1 and Phase 2

Do not use the generic config file AWS offers for download. It lists older
defaults. Set the values yourself.

**Phase 1 (VPN > IPsec > Tunnels)**

| Setting | Value |
|---|---|
| Key exchange | IKEv2 |
| Remote gateway | `198.51.100.21` (AWS outside IP) |
| Authentication | Mutual PSK, identifier = pfSense public IP |
| Encryption / hash / DH | AES-256 / SHA-512 / group 16 |
| Lifetime | 28800 s |
| NAT-T | Auto |
| DPD | on (10 s, 3 retries) |
| Child SA start action | **Start immediately** |

pfSense must initiate. AWS only waits.

**Phase 2**

| Setting | Value |
|---|---|
| Mode | **Routed (VTI)** |
| Local / remote (tunnel network) | `169.254.10.2` / `169.254.10.1` |
| Protocol / encryption / hash | ESP / AES-256 / SHA-256 |
| **PFS key group** | **16 (4096 bit)** |
| Lifetime | 3600 s |
| Local / remote *network* | **none** (see next section) |

![pfSense IPsec settings once per tunnel. Phase 1 uses IKEv2 with AES-256, SHA-512, DH group 16, the AWS outside IP as remote gateway and Start immediately. Phase 2 is Routed (VTI) with the two inside IPs, ESP AES-256 SHA-256, PFS group 16 and no local or remote network. Each tunnel has its own VTI, AWS_T1 and AWS_T2, with MTU 1436 and MSS clamping 1379. Two classic failures: TS_UNACCEPTABLE from policy-style networks, and a drop at the first rekey when PFS is off.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/pfsense-ipsec-en.png)

<a id="why-zero"></a>

## Why Phase 2 says 0.0.0.0/0

If you look at the AWS side of the tunnel, or at the logs when something is
wrong, you will see **traffic selectors** of `0.0.0.0/0` on both sides. This is
the part that looks dangerous and is not.

**What a traffic selector is.** In IPsec Phase 2, each side declares which
source and destination ranges the tunnel may carry. A packet that does not match
the selector is not encrypted and not sent.

**Two ways to build a VPN:**

| | Policy-based | Route-based |
|---|---|---|
| Selectors | Specific: `192.168.10.0/24 <-> 10.20.0.0/22` | Any: `0.0.0.0/0 <-> 0.0.0.0/0` |
| What decides if a packet enters the tunnel | The selector (a firewall-style match) | The **routing table** |
| Interface | None | A virtual one (VTI, `ipsecN`) |
| Adding a new network | Edit the selectors on **both** ends and renegotiate | Announce it in BGP, nothing else |
| Works with BGP | No | Yes |
| AWS Site-to-Site VPN | Not supported as a model | **This is what AWS builds** |

![Two Phase 2 outcomes compared. If pfSense proposes specific networks while AWS proposes 0.0.0.0/0 on both sides, negotiation fails with TS_UNACCEPTABLE. With a routed VTI and no networks, both sides propose 0.0.0.0/0 and Phase 2 installs. Routing, firewall and security groups, and the prefixes you announce decide what really uses the tunnel. The selector is not a default route.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/selectors-en.png)

AWS builds route-based tunnels. Its side proposes selectors of `0.0.0.0/0` on
both ends. If pfSense proposes anything narrower, for example your office
`/24` as local network, the two sides disagree and Phase 2 fails with:

```
TS_UNACCEPTABLE
```

That is the exact error I saw. The fix is on the pfSense side: use **Routed
(VTI)** mode with **no local or remote network**. pfSense then also uses
`0.0.0.0/0` selectors and the two sides agree.

**Why this is safe.** `0.0.0.0/0` in a selector does not mean "send everything
through the tunnel". It means "the tunnel itself does not filter". Three other
layers decide what really flows:

1. **Routing.** Only prefixes in the routing table point at the VTI. BGP
   installs `10.20.0.0/22` there. Everything else keeps using the normal WAN
   default route.
2. **Firewall rules** on pfSense (rules on the IPsec and VTI tabs) and
   **security groups** on AWS.
3. **What you announce.** Which leads to the next rule.

> **Do not confuse the selector with a default route.** The selector is
> `0.0.0.0/0` by design. But you must **not announce `0.0.0.0/0`** over BGP, or
> your whole office would send its internet traffic to AWS. Announce only your
> real office prefixes.

**Who announces what.** Each side announces only its own networks. pfSense
announces the office prefix (`192.168.10.0/24`). AWS announces the VPC CIDR
(`10.20.0.0/22`) to pfSense, and that is how pfSense learns where to send VPC
traffic. So pfSense must not announce the VPC CIDR back: it is not an office
network, and the VPC already holds it as a local route. Also keep in mind where
the learned route ends up on the AWS side: only in the route tables with
propagation on (the private one here), so only those subnets can answer the
office.

The same idea explains why you also never put the VPC CIDR as an outbound NAT
target on the tunnel interface. The traffic must keep its real source address.

<a id="vti"></a>

## Step 4: the VTI and the inside IPs

A VTI (virtual tunnel interface) turns the tunnel into a normal network
interface that the routing table and the firewall can see.

1. **Interfaces > Assignments:** add the `ipsecN` interface, enable it, name it
   `AWS_T1`, IPv4 type *None*, MTU `1436`.
2. **VPN > IPsec > Advanced:** MSS clamping `1379`. IPsec adds overhead, and
   without clamping large TCP transfers stall while small pings work.
3. **Check the inside link first.** From `AWS_T1`, ping `169.254.10.1`. If this
   does not answer, do not touch BGP yet. The IPsec layer is not healthy.
4. **Firewall:** on the IPsec and `AWS_T1` tabs allow TCP 179 (BGP) and ICMP
   from `169.254.10.1`, and allow `192.168.10.0/24 <-> 10.20.0.0/22`. Confirm
   UDP 500 and 4500 on the WAN. **No outbound NAT** for `10.20.0.0/22`.

<a id="frr"></a>

## Step 5: FRR and BGP

pfSense does not speak BGP out of the box. Install the **FRR** package.

1. **Services > FRR > Global:** enable, set a router ID and the master password.
2. **BGP:** local AS `65000`. Neighbor `169.254.10.1`, remote AS `64512`, hold
   time 30.
3. **Networks:** add each on-prem prefix to announce, here `192.168.10.0/24`.

![FRR on pfSense, one BGP session per tunnel. Neighbor 1 is 169.254.10.1, the AWS inside IP of tunnel 1, and neighbor 2 is 169.254.20.1, the AWS inside IP of tunnel 2. Both tunnels belong to one Site-to-Site VPN connection and end on the VGW, AS 64512. pfSense, AS 65000, announces 192.168.10.0/24 and receives 10.20.0.0/22. Never announce 0.0.0.0/0.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/frr-bgp-en.png)

Then verify, in this order:

| Where | What to see |
|---|---|
| pfSense: Status > IPsec | Phase 1 *Established*, Phase 2 *Installed* |
| pfSense: ping from `AWS_T1` to `169.254.10.1` | Replies |
| pfSense: Status > FRR > BGP | Neighbor *Established*, `PfxRcd` >= 1, `PfxSnt` >= 1 |
| AWS console / CLI | Tunnel **UP**, status message "N BGP ROUTES", accepted route count >= 1 |

```bash
aws ec2 describe-vpn-connections --vpn-connection-ids vpn-0123456789abcdef0 \
  --query 'VpnConnections[0].VgwTelemetry[].[OutsideIpAddress,Status,StatusMessage,AcceptedRouteCount]' \
  --output table
```

<a id="hybrid-routes"></a>

## Step 6: hybrid routes in the VPC

Once BGP learns a prefix, the VGW **propagates** it into every route table with
propagation enabled. You do not add a static route.

![VGW route propagation. The BGP-learned prefix 192.168.10.0/24 is propagated into the private route table, so private subnets can answer the office. The public route table has propagation off, so public subnets and the NAT gateway have no route to the office.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/vgw-propagation-en.png)

```
Private route table (rtb-private)
  10.20.0.0/22      local
  0.0.0.0/0         nat-gateway
  pl-s3             vpce-s3
  192.168.10.0/24   vgw-0abc123   <- propagated by BGP
```

Notice that `0.0.0.0/0` appears here **too**, but as the VPC's own default
route to the NAT gateway. It is a different `0.0.0.0/0` from the tunnel
selector, and it is the reason the office route must be more specific. Route
tables pick the **longest prefix**, so `192.168.10.0/24` wins over `0.0.0.0/0`
for office-bound traffic.

Two more things that bite later:

- **Security groups.** Routing only makes a path. A security group still has to
  allow the on-prem CIDR, for example TCP 443 from `192.168.10.0/24` on an
  internal load balancer. Nothing allows it by default.
- **Announce the real prefix, not a single host.** At one point AWS only learned
  one office address as a `/32`, so only that one PC could test. Until the whole
  LAN prefix was announced, every other PC timed out.

![The places that can still block the office after the routes work. On pfSense: the LAN rule, the IPsec and VTI rules for TCP 179 and ICMP, UDP 500 and 4500 on the WAN, no outbound NAT for the VPC CIDR, and the DNS resolver outgoing interface set to LAN. On AWS: security groups must allow 192.168.10.0/24, because none does by default.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/allow-path-en.png)

AWS accepts at most **100 routes per tunnel** from the customer side, so send
summaries, not every small subnet.

<a id="dns"></a>

## Names: reaching a private hosted zone needs an inbound endpoint

A route gets packets to the VPC, but it does not make names resolve. If your
services use names from a **private hosted zone**, the office DNS cannot see
that zone: the VPC resolver only answers queries that come from inside the VPC.
The piece that fixes this is a **Route 53 Resolver inbound endpoint**: two IPs
inside the VPC (one per AZ) that your office DNS can ask. On pfSense, add a
**Domain Override** for the zone that points to those two IPs, and set the DNS
Resolver outgoing interface to **LAN**, because the VTI address (`169.254.x.x`)
has no route back.

![DNS from the office to a private hosted zone. The office PC asks pfSense for app.internal.example.com. A Domain Override sends that domain to the two IPs of a Route 53 Resolver inbound endpoint (10.20.2.10 and 10.20.3.10) over the VPN, using UDP and TCP port 53, with the resolver outgoing interface set to LAN. The endpoint security group must allow 192.168.10.0/24. The endpoint answers from the private hosted zone, which here holds an alias to the internal load balancer.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/dns-inbound-en.png)

Two details that save time:

- The endpoint has its own security group. It must allow UDP and TCP 53 from
  the office CIDR, or every lookup times out.
- You do **not** need the endpoint if you only use the AWS name of an internal
  load balancer (`internal-xxxx.us-east-1.elb.amazonaws.com`). That name
  resolves to private IPs from any DNS. The IPs change, so always use the name.
  The opposite direction (AWS resolving office names) is a different piece: an
  outbound endpoint plus a forwarding rule.

<a id="trouble"></a>

## The trouble, in order

| # | Symptom | Cause | Fix |
|---|---|---|---|
| 1 | IPsec Phase 2 fails with `TS_UNACCEPTABLE` | pfSense proposed a specific local/remote network (policy-style). AWS expects `0.0.0.0/0` | Phase 2 mode **Routed (VTI)**, no local/remote network |
| 2 | Tunnel came up, then dropped at the first rekey. AWS log: "DH Group(s): None, PFS: None", then "No Proposal Match Found by AWS" | Phase 2 **PFS key group** was off, so the rekey proposal had no PFS and AWS rejected it | Set PFS to group 16 (4096 bit), apply, reconnect |
| 3 | Tunnel UP, BGP established, but AWS shows **0 BGP ROUTES** | pfSense announced nothing. No networks were configured in FRR | Add the on-prem CIDRs under FRR > BGP > Networks. The prefix must exist on pfSense as a connected or static route |
| 4 | `PfxRcd` shows `(Policy)` | FRR's eBGP policy requirement blocks routes until a route policy exists | Enable **No eBGP requires policy** in FRR > BGP > Advanced, then `clear ip bgp <neighbor> soft` |
| 5 | Routes exchanged, but connections time out | Security group did not allow the on-prem CIDR, or pfSense NAT'ed the traffic | Allow the CIDR in the SG. No outbound NAT on `AWS_T1` |
| 6 | Only one office PC could reach AWS | AWS had learned the office as a single `/32` | Announce the full LAN prefix |
| 7 | DNS queries from pfSense to AWS went nowhere | The resolver sent them from the `169.254` VTI address, with no route back | Set DNS resolver outgoing interface to **LAN** |

![Debug ladder, bottom up. Layer 1 IPsec: TS_UNACCEPTABLE or drop at first rekey, fixed with routed VTI and PFS group 16. Layer 2 inside link: no ping to the AWS inside IP. Layer 3 BGP: established but zero routes, fixed by announcing networks in FRR. Layer 4 routes: only a /32 learned, fixed by announcing the full prefix. Layer 5 allow and names: security group, NAT and DNS source interface.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/troubleshooting-en.png)

The lesson: debug **bottom up**. IPsec first, then the inside ping, then BGP,
then routes, then firewall and security groups. Each layer depends on the
previous one, and the symptoms from different layers look alike ("it doesn't
work").

<a id="checklist"></a>

## Checklist

- [ ] Office CIDR does not overlap the VPC CIDR
- [ ] VGW attached, propagation on the route tables that need on-prem
- [ ] Customer gateway uses the **public IP** and the right ASN
- [ ] Phase 1: IKEv2, AES-256, SHA-512, DH 16, start immediately
- [ ] Phase 2: **Routed (VTI)**, no local/remote network, **PFS 16**
- [ ] VTI interface up, MTU 1436, MSS clamp 1379
- [ ] Ping the AWS inside IP from the VTI
- [ ] FRR neighbor on the AWS inside IP of each tunnel, only office networks announced (**not** `0.0.0.0/0`, **not** the VPC CIDR)
- [ ] Tunnel UP with accepted routes >= 1
- [ ] Security groups allow the on-prem CIDR; no NAT on the VTI
- [ ] Private hosted zone names: inbound endpoint + its security group + pfSense Domain Override
- [ ] CloudWatch alarm on `TunnelState < 1` for both tunnels

</div>

<div class="lang-es hidden">

Conecté la red de una oficina detrás de un firewall pfSense a una VPC de AWS
con una VPN Site-to-Site y BGP. Tomó más tiempo de lo que sugería el lado de
AWS. El túnel subió, se cayó en el primer rekey, volvió a subir y entonces
mostró **0 rutas BGP**. Este post es el camino que me hubiera gustado tener el
primer día, con los problemas incluidos.

Para que sea reutilizable, todo lo que sigue usa una **VPC imaginaria y
direcciones imaginarias**. Solo la estructura es real.

**Contenido**

- [El panorama general](#panorama-general)
- [El entorno imaginario](#entorno)
- [Paso 1: el lado de AWS](#lado-aws)
- [Paso 2: las tres capas de direcciones](#tres-capas)
- [Paso 3: Fase 1 y Fase 2 en pfSense](#pfsense-ipsec-es)
- [Por qué la Fase 2 dice 0.0.0.0/0](#por-que-cero)
- [Paso 4: la VTI y las IPs internas](#vti-es)
- [Paso 5: FRR y BGP](#frr-es)
- [Paso 6: rutas híbridas en la VPC](#rutas-hibridas)
- [Nombres: llegar a una zona hospedada privada](#dns-es)
- [Los problemas, en orden](#problemas)
- [Checklist](#checklist-es)

<a id="panorama-general"></a>

## El panorama general

```
 OFICINA (on-prem)                                  AWS us-east-1
 LAN 192.168.10.0/24                                VPC 10.20.0.0/22
        |                                                  |
   +----+------+      túnel IPsec 1 (BGP)           +------+-------+
   |  pfSense  |=====================================|     VGW      |
   |  FRR/BGP  |      túnel IPsec 2 (BGP)           | (AS 64512)   |
   | AS 65000  |=====================================|              |
   +-----------+                                     +------+-------+
   IP pública 203.0.113.10                                  |
                                                     propagación de rutas
                                                            |
                                                  +---------+---------+
                                                  | tabla de rutas    |
                                                  | privada:          |
                                                  | 10.20.0.0/22 local|
                                                  | 192.168.10.0/24   |
                                                  |   -> vgw (BGP)    |
                                                  +-------------------+
```

![Arquitectura de la red híbrida, en estilo de diagrama de AWS. Los usuarios de la oficina en la LAN 192.168.10.0/24 llegan a pfSense (customer gateway, ASN 65000, VTI enrutada con selectores 0.0.0.0/0, PFS 16, FRR anunciando 192.168.10.0/24). Dos túneles IPsec con BGP llegan al VGW (ASN 64512) en la VPC 10.20.0.0/22. El VGW propaga 192.168.10.0/24 a la tabla de rutas privada. El tráfico hacia 10.20.x.x llega al ALB interno, ECS y RDS en las subredes privadas, donde los security groups deben permitir el CIDR de la oficina. Las subredes públicas no tienen propagación del VGW.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/hybrid-architecture-es.png)

Dos ideas sostienen todo el post:

1. La VPN son **dos cosas apiladas**: un túnel IPsec (cifrado) y un protocolo
   de enrutamiento encima (BGP, que dice quién es dueño de qué red).
2. AWS **no conecta la VPN a una subred**. Se conecta a la VPC mediante un
   Virtual Private Gateway (VGW), y las subredes aprenden las rutas on-prem por
   la **propagación de rutas** en su tabla de rutas.

<a id="entorno"></a>

## El entorno imaginario

| Elemento | Valor |
|---|---|
| CIDR de la VPC | `10.20.0.0/22` |
| Subredes privadas | `10.20.2.0/25`, `10.20.2.128/25`, `10.20.3.0/25`, `10.20.3.128/25` |
| LAN de la oficina | `192.168.10.0/24` (no debe solaparse con la VPC) |
| IP pública de pfSense | `203.0.113.10` (rango de documentación) |
| IP externa del túnel 1 de AWS | `198.51.100.21` |
| Red interna, túnel 1 | `169.254.10.0/30` (AWS `.1`, pfSense `.2`) |
| ASNs | pfSense `65000`, AWS `64512` |

<a id="lado-aws"></a>

## Paso 1: el lado de AWS

Cuatro recursos, en este orden:

1. **Virtual Private Gateway** con ASN del lado de Amazon `64512`, conectado a
   la VPC.
2. **Propagación de rutas** habilitada en la tabla de rutas **privada**. Hazlo
   temprano. Sin una conexión VPN todavía no cambia nada, y así las rutas
   aparecen en cuanto BGP las aprende.
3. **Customer Gateway**: la *IP pública* del equipo pfSense y su ASN `65000`.
   Acepta solo una dirección IPv4. AWS nunca resuelve un nombre DNS aquí.
4. **Conexión VPN** (tipo `ipsec.1`, enrutamiento dinámico). AWS crea **dos
   túneles** en endpoints de distintas AZ y genera una clave precompartida para
   cada uno.

Una regla que mantuve: propagar solo en las tablas de rutas que necesitan
on-prem. En mi configuración las subredes públicas no tienen propagación, así
que solo las subredes privadas pueden hablar con la oficina.

```hcl
resource "aws_vpn_gateway" "this" {
  amazon_side_asn = 64512
}

resource "aws_vpn_gateway_attachment" "this" {
  vpc_id         = var.vpc_id
  vpn_gateway_id = aws_vpn_gateway.this.id
}

resource "aws_vpn_gateway_route_propagation" "private" {
  vpn_gateway_id = aws_vpn_gateway.this.id
  route_table_id = var.private_route_table_id
}

resource "aws_customer_gateway" "office" {
  bgp_asn    = 65000
  ip_address = "203.0.113.10"
  type       = "ipsec.1"
}

resource "aws_vpn_connection" "this" {
  vpn_gateway_id      = aws_vpn_gateway.this.id
  customer_gateway_id = aws_customer_gateway.office.id
  type                = "ipsec.1"
  static_routes_only  = false # BGP
}
```

Una conexión VPN siempre crea **dos túneles**, cada uno en un endpoint distinto de AWS. Por eso el administrador de red necesita los valores de **ambos**: las dos IPs externas de AWS (los gateways remotos), las dos redes internas `/30` con la dirección de AWS y de pfSense de cada una, los dos ASNs y las dos claves precompartidas. AWS puede reemplazar un endpoint durante mantenimiento, así que con un solo túnel configurado pierdes el enlace cuando eso ocurre.

![Valores para entregar al administrador de red. Una conexión VPN Site-to-Site crea dos túneles. El túnel 1 tiene IP externa de AWS 198.51.100.21, red interna 169.254.10.0/30 con AWS 169.254.10.1 y pfSense 169.254.10.2, y su clave en el secreto vpn/demo/tunnel1. El túnel 2 tiene 198.51.100.77, 169.254.20.0/30 y el secreto vpn/demo/tunnel2. El administrador lee las claves desde Secrets Manager mediante IAM, nunca por chat ni git, y construye AWS_T1 y AWS_T2 en pfSense.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/tunnel-handoff-es.png)

Mantén las claves precompartidas fuera del chat y de git. Yo las copio a
Secrets Manager para que el equipo de red las lea desde ahí.

<a id="tres-capas"></a>

## Paso 2: las tres capas de direcciones

Esta fue la parte que más me confundió. Una sola VPN lleva **tres conjuntos
distintos de IPs**, y cada uno responde una pregunta diferente.

| Capa | Direcciones (imaginarias) | Quién las usa | Pregunta que responde |
|---|---|---|---|
| **IPs externas** | `203.0.113.10` <-> `198.51.100.21` | IPsec (IKE, ESP) | ¿Cómo se encuentran los dos gateways por internet? |
| **IPs internas** | `169.254.10.2` <-> `169.254.10.1` | Sesión BGP, salud del túnel | ¿Cómo hablan los dos routers *dentro* del túnel? |
| **Tus CIDRs** | `192.168.10.0/24` <-> `10.20.0.0/22` | Tráfico real de aplicaciones | ¿Qué redes son alcanzables por el túnel? |

![Tres capas anidadas de direcciones en una VPN. Las IPs externas 203.0.113.10 y 198.51.100.21 llevan el túnel IPsec. Las IPs internas link-local 169.254.10.2 y 169.254.10.1 llevan la sesión BGP. Dentro de eso, el tráfico real fluye entre 192.168.10.0/24 y 10.20.0.0/22.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/three-layers-es.png)

Las **IPs internas** son un `/30` del rango link-local `169.254.0.0/16`. AWS
elige un `/30` por túnel. Cada extremo recibe una dirección utilizable, y la
sesión BGP corre entre ellas. Tres detalles importan:

- Un `/30` tiene cuatro direcciones. La primera (`.0`) es la red y la última
  (`.3`) es el broadcast, así que solo `.1` y `.2` son utilizables. En mi
  configuración real casi configuré la dirección de red por error.
- Estas IPs existen **solo dentro del túnel**. No están en tu LAN ni en tu VPC.
  Nada más debería enrutar hacia ellas.
- Eso tiene un efecto secundario. Un servicio en el equipo pfSense que envía
  tráfico por la interfaz del túnel usa la dirección `169.254` como origen, y
  AWS no tiene ruta de vuelta hacia ella. Me pasó con el reenvío de DNS: hay
  que indicarle al resolver que envíe las consultas desde la interfaz **LAN**
  en lugar de la VTI.

<a id="pfsense-ipsec-es"></a>

## Paso 3: Fase 1 y Fase 2 en pfSense

No uses el archivo de configuración genérico que AWS ofrece para descargar.
Lista valores por defecto más antiguos. Configura los valores tú mismo.

**Fase 1 (VPN > IPsec > Tunnels)**

| Ajuste | Valor |
|---|---|
| Intercambio de claves | IKEv2 |
| Gateway remoto | `198.51.100.21` (IP externa de AWS) |
| Autenticación | PSK mutua, identificador = IP pública de pfSense |
| Cifrado / hash / DH | AES-256 / SHA-512 / grupo 16 |
| Tiempo de vida | 28800 s |
| NAT-T | Auto |
| DPD | activado (10 s, 3 reintentos) |
| Acción de inicio del Child SA | **Start immediately** |

pfSense debe iniciar. AWS solo espera.

**Fase 2**

| Ajuste | Valor |
|---|---|
| Modo | **Routed (VTI)** |
| Local / remoto (red del túnel) | `169.254.10.2` / `169.254.10.1` |
| Protocolo / cifrado / hash | ESP / AES-256 / SHA-256 |
| **Grupo de claves PFS** | **16 (4096 bit)** |
| Tiempo de vida | 3600 s |
| *Red* local / remota | **ninguna** (ver la siguiente sección) |

![Ajustes IPsec de pfSense, una vez por túnel. La Fase 1 usa IKEv2 con AES-256, SHA-512, DH grupo 16, la IP externa de AWS como gateway remoto y Start immediately. La Fase 2 es Routed (VTI) con las dos IPs internas, ESP AES-256 SHA-256, PFS grupo 16 y sin red local ni remota. Cada túnel tiene su propia VTI, AWS_T1 y AWS_T2, con MTU 1436 y MSS clamping 1379. Dos fallas clásicas: TS_UNACCEPTABLE por redes al estilo de políticas, y una caída en el primer rekey cuando PFS está apagado.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/pfsense-ipsec-es.png)

<a id="por-que-cero"></a>

## Por qué la Fase 2 dice 0.0.0.0/0

Si miras el lado de AWS del túnel, o los logs cuando algo falla, verás
**selectores de tráfico** `0.0.0.0/0` en ambos lados. Esta es la parte que
parece peligrosa y no lo es.

**Qué es un selector de tráfico.** En la Fase 2 de IPsec, cada lado declara qué
rangos de origen y destino puede llevar el túnel. Un paquete que no coincide
con el selector no se cifra y no se envía.

**Dos formas de construir una VPN:**

| | Basada en políticas | Basada en rutas |
|---|---|---|
| Selectores | Específicos: `192.168.10.0/24 <-> 10.20.0.0/22` | Cualquiera: `0.0.0.0/0 <-> 0.0.0.0/0` |
| Qué decide si un paquete entra al túnel | El selector (una coincidencia al estilo firewall) | La **tabla de rutas** |
| Interfaz | Ninguna | Una virtual (VTI, `ipsecN`) |
| Agregar una red nueva | Editar los selectores en **ambos** extremos y renegociar | Anunciarla en BGP, nada más |
| Funciona con BGP | No | Sí |
| AWS Site-to-Site VPN | No soportado como modelo | **Es lo que AWS construye** |

![Dos resultados de la Fase 2 comparados. Si pfSense propone redes específicas mientras AWS propone 0.0.0.0/0 en ambos lados, la negociación falla con TS_UNACCEPTABLE. Con una VTI enrutada y sin redes, ambos lados proponen 0.0.0.0/0 y la Fase 2 se instala. El enrutamiento, el firewall y los security groups, y los prefijos que anuncias deciden qué usa realmente el túnel. El selector no es una ruta por defecto.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/selectors-es.png)

AWS construye túneles basados en rutas. Su lado propone selectores `0.0.0.0/0`
en ambos extremos. Si pfSense propone algo más estrecho, por ejemplo el `/24`
de tu oficina como red local, los dos lados no coinciden y la Fase 2 falla con:

```
TS_UNACCEPTABLE
```

Ese es el error exacto que vi. La solución está del lado de pfSense: usa el
modo **Routed (VTI)** sin **ninguna red local ni remota**. Entonces pfSense
también usa selectores `0.0.0.0/0` y los dos lados coinciden.

**Por qué es seguro.** `0.0.0.0/0` en un selector no significa "enviar todo por
el túnel". Significa "el túnel en sí no filtra". Otras tres capas deciden qué
fluye realmente:

1. **Enrutamiento.** Solo los prefijos de la tabla de rutas apuntan a la VTI.
   BGP instala `10.20.0.0/22` ahí. Todo lo demás sigue usando la ruta por
   defecto normal de la WAN.
2. **Reglas de firewall** en pfSense (reglas en las pestañas IPsec y VTI) y
   **security groups** en AWS.
3. **Lo que anuncias.** Lo que lleva a la siguiente regla.

> **No confundas el selector con una ruta por defecto.** El selector es
> `0.0.0.0/0` por diseño. Pero **no debes anunciar `0.0.0.0/0`** por BGP, o toda
> tu oficina enviaría su tráfico de internet a AWS. Anuncia solo los prefijos
> reales de tu oficina.

**Quién anuncia qué.** Cada lado anuncia solo sus propias redes. pfSense anuncia
el prefijo de la oficina (`192.168.10.0/24`). AWS anuncia el CIDR de la VPC
(`10.20.0.0/22`) a pfSense, y así pfSense aprende adónde enviar el tráfico de la
VPC. Por eso pfSense no debe anunciar de vuelta el CIDR de la VPC: no es una red
de la oficina, y la VPC ya lo tiene como ruta local. Ten presente también dónde
termina la ruta aprendida en el lado de AWS: solo en las tablas de rutas con
propagación activada (aquí la privada), así que solo esas subredes pueden
responder a la oficina.

La misma idea explica por qué tampoco debes poner el CIDR de la VPC como destino
de NAT saliente en la interfaz del túnel. El tráfico debe conservar su dirección
de origen real.

<a id="vti-es"></a>

## Paso 4: la VTI y las IPs internas

Una VTI (virtual tunnel interface) convierte el túnel en una interfaz de red
normal que la tabla de rutas y el firewall pueden ver.

1. **Interfaces > Assignments:** agrega la interfaz `ipsecN`, habilítala,
   llámala `AWS_T1`, tipo IPv4 *None*, MTU `1436`.
2. **VPN > IPsec > Advanced:** MSS clamping `1379`. IPsec agrega overhead, y sin
   clamping las transferencias TCP grandes se traban mientras los pings
   pequeños funcionan.
3. **Revisa primero el enlace interno.** Desde `AWS_T1`, haz ping a
   `169.254.10.1`. Si no responde, no toques BGP todavía. La capa IPsec no está
   sana.
4. **Firewall:** en las pestañas IPsec y `AWS_T1` permite TCP 179 (BGP) e ICMP
   desde `169.254.10.1`, y permite `192.168.10.0/24 <-> 10.20.0.0/22`. Confirma
   UDP 500 y 4500 en la WAN. **Sin NAT saliente** para `10.20.0.0/22`.

<a id="frr-es"></a>

## Paso 5: FRR y BGP

pfSense no habla BGP de fábrica. Instala el paquete **FRR**.

1. **Services > FRR > Global:** habilita, define un router ID y la contraseña
   maestra.
2. **BGP:** AS local `65000`. Vecino `169.254.10.1`, AS remoto `64512`, hold
   time 30.
3. **Networks:** agrega cada prefijo on-prem a anunciar, aquí
   `192.168.10.0/24`.

![FRR en pfSense, una sesión BGP por túnel. El vecino 1 es 169.254.10.1, la IP interna de AWS del túnel 1, y el vecino 2 es 169.254.20.1, la IP interna de AWS del túnel 2. Ambos túneles pertenecen a una conexión VPN Site-to-Site y terminan en el VGW, AS 64512. pfSense, AS 65000, anuncia 192.168.10.0/24 y recibe 10.20.0.0/22. Nunca anuncies 0.0.0.0/0.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/frr-bgp-es.png)

Luego verifica, en este orden:

| Dónde | Qué ver |
|---|---|
| pfSense: Status > IPsec | Fase 1 *Established*, Fase 2 *Installed* |
| pfSense: ping desde `AWS_T1` a `169.254.10.1` | Respuestas |
| pfSense: Status > FRR > BGP | Vecino *Established*, `PfxRcd` >= 1, `PfxSnt` >= 1 |
| Consola / CLI de AWS | Túnel **UP**, mensaje de estado "N BGP ROUTES", cantidad de rutas aceptadas >= 1 |

```bash
aws ec2 describe-vpn-connections --vpn-connection-ids vpn-0123456789abcdef0 \
  --query 'VpnConnections[0].VgwTelemetry[].[OutsideIpAddress,Status,StatusMessage,AcceptedRouteCount]' \
  --output table
```

<a id="rutas-hibridas"></a>

## Paso 6: rutas híbridas en la VPC

Cuando BGP aprende un prefijo, el VGW lo **propaga** a cada tabla de rutas con
propagación habilitada. No agregas una ruta estática.

![Propagación de rutas del VGW. El prefijo 192.168.10.0/24 aprendido por BGP se propaga a la tabla de rutas privada, así que las subredes privadas pueden responder a la oficina. La tabla de rutas pública tiene la propagación apagada, así que las subredes públicas y el NAT gateway no tienen ruta hacia la oficina.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/vgw-propagation-es.png)

```
Tabla de rutas privada (rtb-private)
  10.20.0.0/22      local
  0.0.0.0/0         nat-gateway
  pl-s3             vpce-s3
  192.168.10.0/24   vgw-0abc123   <- propagada por BGP
```

Fíjate en que `0.0.0.0/0` aparece aquí **también**, pero como la ruta por
defecto de la propia VPC hacia el NAT gateway. Es un `0.0.0.0/0` distinto del
selector del túnel, y es la razón por la que la ruta de la oficina debe ser más
específica. Las tablas de rutas eligen el **prefijo más largo**, así que
`192.168.10.0/24` gana sobre `0.0.0.0/0` para el tráfico hacia la oficina.

Dos cosas más que molestan después:

- **Security groups.** El enrutamiento solo crea un camino. Un security group
  todavía debe permitir el CIDR on-prem, por ejemplo TCP 443 desde
  `192.168.10.0/24` en un balanceador interno. Nada lo permite por defecto.
- **Anuncia el prefijo real, no un solo host.** En un momento AWS solo aprendió
  una dirección de la oficina como `/32`, así que solo esa PC podía probar.
  Hasta que se anunció el prefijo completo de la LAN, todas las demás PCs
  agotaban el tiempo de espera.

![Los lugares que todavía pueden bloquear a la oficina después de que las rutas funcionan. En pfSense: la regla de LAN, las reglas de IPsec y VTI para TCP 179 e ICMP, UDP 500 y 4500 en la WAN, sin NAT saliente para el CIDR de la VPC, y la interfaz de salida del DNS Resolver puesta en LAN. En AWS: los security groups deben permitir 192.168.10.0/24, porque ninguno lo hace por defecto.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/allow-path-es.png)

AWS acepta como máximo **100 rutas por túnel** del lado del cliente, así que
envía resúmenes, no cada subred pequeña.

<a id="dns-es"></a>

## Nombres: llegar a una zona hospedada privada requiere un inbound endpoint

Una ruta lleva los paquetes a la VPC, pero no hace que los nombres resuelvan.
Si tus servicios usan nombres de una **zona hospedada privada**, el DNS de la
oficina no puede ver esa zona: el resolver de la VPC solo responde consultas que
vienen desde dentro de la VPC. La pieza que lo resuelve es un **inbound
endpoint de Route 53 Resolver**: dos IPs dentro de la VPC (una por AZ) que el
DNS de tu oficina puede consultar. En pfSense, agrega un **Domain Override**
para la zona que apunte a esas dos IPs, y pon la interfaz de salida del DNS
Resolver en **LAN**, porque la dirección de la VTI (`169.254.x.x`) no tiene ruta
de vuelta.

![DNS desde la oficina hacia una zona hospedada privada. La PC de la oficina le pregunta a pfSense por app.internal.example.com. Un Domain Override envía ese dominio a las dos IPs de un inbound endpoint de Route 53 Resolver (10.20.2.10 y 10.20.3.10) por la VPN, usando UDP y TCP puerto 53, con la interfaz de salida del resolver en LAN. El security group del endpoint debe permitir 192.168.10.0/24. El endpoint responde desde la zona hospedada privada, que aquí contiene un alias al balanceador interno.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/dns-inbound-es.png)

Dos detalles que ahorran tiempo:

- El endpoint tiene su propio security group. Debe permitir UDP y TCP 53 desde
  el CIDR de la oficina, o cada consulta agota el tiempo de espera.
- **No** necesitas el endpoint si solo usas el nombre de AWS de un balanceador
  interno (`internal-xxxx.us-east-1.elb.amazonaws.com`). Ese nombre resuelve a
  IPs privadas desde cualquier DNS. Las IPs cambian, así que usa siempre el
  nombre. La dirección contraria (AWS resolviendo nombres de la oficina) es otra
  pieza: un outbound endpoint más una regla de reenvío.

<a id="problemas"></a>

## Los problemas, en orden

| # | Síntoma | Causa | Solución |
|---|---|---|---|
| 1 | La Fase 2 de IPsec falla con `TS_UNACCEPTABLE` | pfSense propuso una red local/remota específica (estilo políticas). AWS espera `0.0.0.0/0` | Fase 2 en modo **Routed (VTI)**, sin red local/remota |
| 2 | El túnel subió y se cayó en el primer rekey. Log de AWS: "DH Group(s): None, PFS: None", luego "No Proposal Match Found by AWS" | El **grupo de claves PFS** de la Fase 2 estaba apagado, así que la propuesta de rekey no tenía PFS y AWS la rechazó | Poner PFS en grupo 16 (4096 bit), aplicar, reconectar |
| 3 | Túnel UP, BGP establecido, pero AWS muestra **0 BGP ROUTES** | pfSense no anunciaba nada. No había redes configuradas en FRR | Agregar los CIDRs on-prem en FRR > BGP > Networks. El prefijo debe existir en pfSense como ruta conectada o estática |
| 4 | `PfxRcd` muestra `(Policy)` | El requisito de política de eBGP de FRR bloquea las rutas hasta que exista una route policy | Habilitar **No eBGP requires policy** en FRR > BGP > Advanced, luego `clear ip bgp <neighbor> soft` |
| 5 | Las rutas se intercambian, pero las conexiones agotan el tiempo | El security group no permitía el CIDR on-prem, o pfSense hizo NAT del tráfico | Permitir el CIDR en el SG. Sin NAT saliente en `AWS_T1` |
| 6 | Solo una PC de la oficina llegaba a AWS | AWS había aprendido la oficina como un solo `/32` | Anunciar el prefijo completo de la LAN |
| 7 | Las consultas DNS de pfSense hacia AWS no iban a ninguna parte | El resolver las enviaba desde la dirección `169.254` de la VTI, sin ruta de vuelta | Poner la interfaz de salida del DNS Resolver en **LAN** |

![Escalera de depuración, de abajo hacia arriba. Capa 1 IPsec: TS_UNACCEPTABLE o caída en el primer rekey, se arregla con VTI enrutada y PFS grupo 16. Capa 2 enlace interno: sin ping a la IP interna de AWS. Capa 3 BGP: establecido pero cero rutas, se arregla anunciando redes en FRR. Capa 4 rutas: solo se aprendió un /32, se arregla anunciando el prefijo completo. Capa 5 permitir y nombres: security group, NAT e interfaz de origen del DNS.](/blog/2026-11-21-site-to-site-vpn-pfsense-hybrid-routes/troubleshooting-es.png)

La lección: depura **de abajo hacia arriba**. Primero IPsec, luego el ping
interno, luego BGP, luego las rutas, luego firewall y security groups. Cada capa
depende de la anterior, y los síntomas de distintas capas se parecen ("no
funciona").

<a id="checklist-es"></a>

## Checklist

- [ ] El CIDR de la oficina no se solapa con el CIDR de la VPC
- [ ] VGW conectado, propagación activada en las tablas de rutas que necesitan on-prem
- [ ] El customer gateway usa la **IP pública** y el ASN correcto
- [ ] Fase 1: IKEv2, AES-256, SHA-512, DH 16, start immediately
- [ ] Fase 2: **Routed (VTI)**, sin red local/remota, **PFS 16**
- [ ] Interfaz VTI arriba, MTU 1436, MSS clamp 1379
- [ ] Ping a la IP interna de AWS desde la VTI
- [ ] Vecino FRR en la IP interna de AWS de cada túnel, solo se anuncian redes de la oficina (**no** `0.0.0.0/0`, **no** el CIDR de la VPC)
- [ ] Túnel UP con rutas aceptadas >= 1
- [ ] Los security groups permiten el CIDR on-prem; sin NAT en la VTI
- [ ] Nombres de zona hospedada privada: inbound endpoint + su security group + Domain Override en pfSense
- [ ] Alarma de CloudWatch en `TunnelState < 1` para ambos túneles

</div>
