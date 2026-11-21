---
title:
  en: 'AWS Site-to-Site VPN with pfSense and BGP: Step by Step, and Why the Tunnel Says 0.0.0.0/0'
  es: 'AWS Site-to-Site VPN con pfSense y BGP: Paso a Paso, y Por Qué el Túnel Dice 0.0.0.0/0'
excerpt:
  en: 'Building a hybrid network between an office behind pfSense and an AWS VPC. The tunnel came up, then dropped, then came up with zero routes. This post walks the whole path with an imaginary VPC: the VGW, route propagation, the VTI, FRR and BGP, the link-local inside IPs, and why Phase 2 must use 0.0.0.0/0 even though you never route the internet through it.'
  es: 'Construyendo una red híbrida entre una oficina detrás de pfSense y una VPC de AWS. El túnel subió, se cayó, y volvió a subir con cero rutas. Este post recorre todo el camino con una VPC imaginaria: el VGW, la propagación de rutas, la VTI, FRR y BGP, las IPs internas link-local, y por qué la Fase 2 debe usar 0.0.0.0/0 aunque nunca enrutes internet por ahí.'
date: 2026-11-21
tags: ['aws', 'vpn', 'site-to-site', 'pfsense', 'bgp', 'frr', 'networking', 'hybrid-cloud', 'troubleshooting']
draft: true
---

<div class="lang-en">

<!--
DRAFT NOTES (delete before publishing)
- Source repo: <private-aws-repo> (docs: pfsense.md, pfsense-bgp.md, vpn-stage2.md, routing.md, ecs-validation-users-path.md)
- All values below are IMAGINARY on purpose. Do NOT paste the real account ID, public IPs, VPN id, ASNs of the real setup, or domain names.
- Images: architecture = draw.io in the AWS repo style (superdesign/hybrid_architecture_drawio.py -> MCP load/save -> superdesign/export_drawio.sh);
  concept images = vintage HTML (superdesign/gen_hybrid_vpn.py --png). Each has EN + ES.
-->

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

<!-- TODO before publishing:
- Images done (EN+ES PNGs in public/blog/<slug>/, rebuilt with superdesign/gen_hybrid_vpn.py --png); ES images are used when the ES section is written
- Confirm the pfSense menu names against the version used in the post (written for 2.7+)
- Decide whether to add tunnel 2 / redundancy and a "what this costs" note
- Re-read for any real identifier that slipped in
- Set draft: false and add `updated:` when publishing
-->

</div>

<div class="lang-es hidden">

<!-- TODO: Spanish translation. Translate after the English text is final. -->

</div>
