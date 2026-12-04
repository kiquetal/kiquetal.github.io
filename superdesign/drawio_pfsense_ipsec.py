"""Diagram: pfSense IPsec, Phase 1 + Phase 2 + VTI for each of the 2 tunnels.
Usage: python3 superdesign/drawio_pfsense_ipsec.py
"""
from drawio_aws import *

TXT = {
    "en": dict(
        title="<b>pfSense: IPsec Phase 1, Phase 2 and the VTI, once per tunnel</b><br>Imaginary values. Menu names are for pfSense 2.7+. "
              "pfSense must start the tunnel (Start immediately). The other tunnel is a copy with its own values and key.",
        pf="pfSense 203.0.113.10 (customer gateway)",
        p1a="<b>Phase 1 · Tunnel 1</b> (VPN &gt; IPsec &gt; Tunnels)<br>IKEv2 · IPv4 · interface WAN<br>Remote gateway: <b>198.51.100.21</b><br>"
            "Mutual PSK (secret vpn/demo/tunnel1)<br>My identifier: IP 203.0.113.10 · Peer: Peer IP address<br>AES-256 · SHA-512 · <b>DH 16</b><br>"
            "Lifetime 28800 · NAT-T Auto<br>DPD 10 s, 3 retries<br>Child SA start action: <b>Start immediately</b>",
        p2a="<b>Phase 2 · Tunnel 1</b><br>Mode: <b>Routed (VTI)</b><br>Local <b>169.254.10.2</b> · Remote <b>169.254.10.1</b><br>"
            "ESP · AES-256 · SHA-256<br><b>PFS key group 16</b> · lifetime 3600<br><b>No local/remote network</b> (selectors 0.0.0.0/0)",
        vtia="<b>VTI AWS_T1</b> (ipsecN)<br>IPv4 type: None · MTU 1436<br>Address shows 169.254.10.2",
        p1b="<b>Phase 1 · Tunnel 2</b><br>IKEv2 · IPv4 · interface WAN<br>Remote gateway: <b>198.51.100.77</b><br>"
            "Mutual PSK (secret vpn/demo/tunnel2)<br>My identifier: IP 203.0.113.10 · Peer: Peer IP address<br>AES-256 · SHA-512 · <b>DH 16</b><br>"
            "Lifetime 28800 · NAT-T Auto<br>DPD 10 s, 3 retries<br>Child SA start action: <b>Start immediately</b>",
        p2b="<b>Phase 2 · Tunnel 2</b><br>Mode: <b>Routed (VTI)</b><br>Local <b>169.254.20.2</b> · Remote <b>169.254.20.1</b><br>"
            "ESP · AES-256 · SHA-256<br><b>PFS key group 16</b> · lifetime 3600<br><b>No local/remote network</b> (selectors 0.0.0.0/0)",
        vtib="<b>VTI AWS_T2</b> (ipsecN)<br>IPv4 type: None · MTU 1436<br>Address shows 169.254.20.2",
        aws="AWS Cloud (imaginary)", ep1="<b>Tunnel 1 endpoint</b><br>198.51.100.21", ep2="<b>Tunnel 2 endpoint</b><br>198.51.100.77",
        glob="<b>Both tunnels, once:</b> VPN &gt; IPsec &gt; Advanced: MSS clamping <b>1379</b> (large transfers stall without it). "
             "Check the inside link first: ping the AWS inside IP from AWS_T1 / AWS_T2 (169.254.10.1 / 169.254.20.1).",
        warn="<b>Two classic failures</b><br>• <b>TS_UNACCEPTABLE</b>: Phase 2 has a local/remote network (policy style). AWS proposes 0.0.0.0/0.<br>"
             "• Up, then drops at the first rekey (AWS log \"PFS: None\"): <b>PFS key group is off</b>. Set 16.",
        e1="IKEv2 · UDP 500/4500", e2="IKEv2 · UDP 500/4500"),
    "es": dict(
        title="<b>pfSense: IPsec Fase 1, Fase 2 y la VTI, una vez por túnel</b><br>Valores imaginarios. Nombres de menú de pfSense 2.7+. "
              "pfSense debe iniciar el túnel (Start immediately). El otro túnel es una copia con sus propios valores y clave.",
        pf="pfSense 203.0.113.10 (customer gateway)",
        p1a="<b>Fase 1 · Túnel 1</b> (VPN &gt; IPsec &gt; Tunnels)<br>IKEv2 · IPv4 · interfaz WAN<br>Remote gateway: <b>198.51.100.21</b><br>"
            "Mutual PSK (secret vpn/demo/tunnel1)<br>My identifier: IP 203.0.113.10 · Peer: Peer IP address<br>AES-256 · SHA-512 · <b>DH 16</b><br>"
            "Lifetime 28800 · NAT-T Auto<br>DPD 10 s, 3 reintentos<br>Child SA start action: <b>Start immediately</b>",
        p2a="<b>Fase 2 · Túnel 1</b><br>Modo: <b>Routed (VTI)</b><br>Local <b>169.254.10.2</b> · Remoto <b>169.254.10.1</b><br>"
            "ESP · AES-256 · SHA-256<br><b>PFS key group 16</b> · lifetime 3600<br><b>Sin red local/remota</b> (selectores 0.0.0.0/0)",
        vtia="<b>VTI AWS_T1</b> (ipsecN)<br>Tipo IPv4: None · MTU 1436<br>La dirección muestra 169.254.10.2",
        p1b="<b>Fase 1 · Túnel 2</b><br>IKEv2 · IPv4 · interfaz WAN<br>Remote gateway: <b>198.51.100.77</b><br>"
            "Mutual PSK (secret vpn/demo/tunnel2)<br>My identifier: IP 203.0.113.10 · Peer: Peer IP address<br>AES-256 · SHA-512 · <b>DH 16</b><br>"
            "Lifetime 28800 · NAT-T Auto<br>DPD 10 s, 3 reintentos<br>Child SA start action: <b>Start immediately</b>",
        p2b="<b>Fase 2 · Túnel 2</b><br>Modo: <b>Routed (VTI)</b><br>Local <b>169.254.20.2</b> · Remoto <b>169.254.20.1</b><br>"
            "ESP · AES-256 · SHA-256<br><b>PFS key group 16</b> · lifetime 3600<br><b>Sin red local/remota</b> (selectores 0.0.0.0/0)",
        vtib="<b>VTI AWS_T2</b> (ipsecN)<br>Tipo IPv4: None · MTU 1436<br>La dirección muestra 169.254.20.2",
        aws="AWS Cloud (imaginaria)", ep1="<b>Endpoint túnel 1</b><br>198.51.100.21", ep2="<b>Endpoint túnel 2</b><br>198.51.100.77",
        glob="<b>Ambos túneles, una vez:</b> VPN &gt; IPsec &gt; Advanced: MSS clamping <b>1379</b> (sin esto las transferencias grandes se traban). "
             "Probá primero el enlace interno: ping a la IP interna de AWS desde AWS_T1 / AWS_T2 (169.254.10.1 / 169.254.20.1).",
        warn="<b>Dos fallas clásicas</b><br>• <b>TS_UNACCEPTABLE</b>: la Fase 2 tiene red local/remota (estilo policy). AWS propone 0.0.0.0/0.<br>"
             "• Sube y se cae en el primer rekey (log de AWS \"PFS: None\"): <b>PFS key group apagado</b>. Poné 16.",
        e1="IKEv2 · UDP 500/4500", e2="IKEv2 · UDP 500/4500"),
}


def build(d, t):
    d.cell("title", t["title"], 20, 10, 1160, 45, TEXT)
    d.cell("pf", t["pf"], 20, 80, 880, 560, CORP)
    # one row per tunnel; right to left = the flow: AWS <- Phase 1 <- Phase 2 <- VTI <- LAN
    for col, y in (("a", 125), ("b", 300)):
        d.cell("vti" + col, t["vti" + col], 40, y + 40, 200, 70, GREYBOX)
        d.cell("p2" + col, t["p2" + col], 260, y, 270, 150, PURPLEBOX)
        d.cell("p1" + col, t["p1" + col], 550, y, 330, 150, GREYBOX)
        d.cell("conf" + col, "", 544, y - 6, 342, 162, TOCONF)
        d.edge("v" + col, "p2" + col, "vti" + col, "", PURPLE, False, "exitX=0;exitY=0.5;entryX=1;entryY=0.5;")
    d.cell("glob", t["glob"], 40, 480, 840, 50, NOTE)
    d.cell("warn", t["warn"], 40, 545, 840, 80, REDBOX)
    d.cell("aws", t["aws"], 940, 80, 300, 560, CLOUD)
    d.cell("ep1", t["ep1"], 1065, 174, S, S, VPN + BOTTOM)
    d.cell("ep2", t["ep2"], 1065, 349, S, S, VPN + BOTTOM)
    d.edge("e1", "p1a", "ep1", t["e1"], PURPLE, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;startArrow=classic;")
    d.edge("e2", "p1b", "ep2", t["e2"], PURPLE, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;startArrow=classic;")


if __name__ == "__main__":
    run("pfsense-ipsec", TXT, build, 1260, 670)
