#!/usr/bin/env python3
"""Generate the 4 infographics (EN + ES) for the post
2026-11-21-site-to-site-vpn-pfsense-hybrid-routes.

Same idea as the docs/*_drawio.py generators in <private-aws-repo>: the picture is rebuilt from this
source, so a wording or value change is one edit + one run. All addresses are imaginary on purpose.

Style: .kiro/steering/vintage-design.md (dusty blue + ivory, serif, kiquetal ribbon INSIDE .infographic).
Status key (borrowed from the AWS repo diagrams): green solid = works, orange dashed = proposed / conditional,
red dashed = blocked / fails. Colours are muted to sit in the vintage palette.

Usage:  python3 superdesign/gen_hybrid_vpn.py          # writes HTML to superdesign/design_iterations/
        python3 superdesign/gen_hybrid_vpn.py --png    # also exports PNGs to public/blog/<slug>/
"""
import os
import subprocess
import sys
from html import escape as esc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLUG = "2026-11-21-site-to-site-vpn-pfsense-hybrid-routes"
HTML_DIR = os.path.join(ROOT, "superdesign", "design_iterations")
PNG_DIR = os.path.join(ROOT, "public", "blog", SLUG)

IVORY, FADED, SLATE, TEAL, NAVY = "#F0EDE5", "#C8D5DC", "#7A9BAE", "#4A6B7C", "#2C3E4A"
OK, WARN, BAD = "#5E7F5A", "#B9772F", "#A4463F"

CSS = f"""
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ background:{FADED}; font-family:'Crimson Text','Lora',serif; padding:24px; }}
.infographic {{ position:relative; width:1000px; background:linear-gradient(135deg,{IVORY} 0%,#E3E8E8 100%);
  border:6px solid {SLATE}; border-radius:4px; padding:32px 32px 64px; box-shadow:0 8px 24px rgba(44,62,74,.3); color:{NAVY}; }}
.infographic::before {{ content:''; position:absolute; inset:0; pointer-events:none;
  background:repeating-linear-gradient(0deg,rgba(74,107,124,.03) 0,transparent 1px,transparent 2px,rgba(74,107,124,.03) 3px); }}
h1 {{ font-family:'Playfair Display',serif; font-size:34px; text-align:center; color:{NAVY}; letter-spacing:.08em; margin-bottom:6px; }}
.sub {{ text-align:center; color:{TEAL}; font-style:italic; font-size:16px; letter-spacing:.08em; margin-bottom:6px; }}
.orn {{ text-align:center; color:{SLATE}; font-size:16px; letter-spacing:.5em; margin:10px 0 16px; }}
.card {{ background:rgba(200,213,220,.6); border:3px solid {SLATE}; border-radius:3px; padding:16px 18px; }}
.card h2 {{ font-family:'Playfair Display',serif; font-size:21px; letter-spacing:.05em; margin-bottom:8px; }}
.mono {{ font-family:'Courier New',monospace; font-size:13px; color:{NAVY}; }}
.small {{ font-size:15px; line-height:1.45; }}
.legend {{ display:flex; gap:22px; justify-content:center; font-size:14px; color:{TEAL}; margin-top:12px; }}
.legend i {{ display:inline-block; width:26px; border-top:3px solid; vertical-align:middle; margin-right:6px; }}
.steps {{ margin-top:14px; display:grid; grid-template-columns:1fr 1fr; gap:6px 24px; font-size:15px; line-height:1.35; }}
.steps b.n {{ display:inline-block; width:22px; height:22px; border-radius:50%; background:{TEAL}; color:{IVORY};
  text-align:center; line-height:22px; font-size:13px; margin-right:8px; font-family:'Courier New',monospace; }}
svg text {{ font-family:'Crimson Text','Lora',serif; fill:{NAVY}; }}
svg .mono {{ font-family:'Courier New',monospace; font-size:12px; }}
.kiquetal-ribbon {{ position:absolute; bottom:0; left:0; right:0; background:linear-gradient(135deg,#1a1a1a 0%,#2d2d2d 100%);
  color:#f5f5f5; text-align:center; padding:8px; font-family:'Courier New',monospace; font-size:11px; letter-spacing:.15em;
  border-top:1px solid #444; opacity:.85; z-index:9999; }}
.kiquetal-ribbon::before {{ content:'✦'; margin-right:8px; color:#888; }}
.kiquetal-ribbon::after {{ content:'✦'; margin-left:8px; color:#888; }}
"""

FONTS = ('<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700&amp;'
         'family=Crimson+Text:wght@400;600&amp;display=swap" rel="stylesheet">')


def page(title, body, extra_css=""):
    return (f'<!DOCTYPE html><html><head><meta charset="UTF-8"><title>{esc(title)}</title>{FONTS}'
            f'<style>{CSS}{extra_css}</style></head><body><div class="infographic">{body}'
            f'<div class="kiquetal-ribbon">co-designed by kiquetal</div></div></body></html>')


def head(t, s):
    return f'<h1>{esc(t)}</h1><div class="sub">{esc(s)}</div><div class="orn">✦ ❦ ✦</div>'


# ---------- svg helpers ----------
def box(x, y, w, h, fill="rgba(200,213,220,.55)", stroke=SLATE, sw=2, dash=None, r=3):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>'


def txt(x, y, s, size=15, weight=400, anchor="start", color=None, cls=""):
    c = f' style="fill:{color}"' if color else ""
    k = f' class="{cls}"' if cls else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}"{c}{k}>'
            f'{esc(s)}</text>')


def line(x1, y1, x2, y2, color=TEAL, sw=3, dash=None, arrow=False):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    m = ' marker-end="url(#ar)"' if arrow else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}"{d}{m}/>'


def num(x, y, n):
    return (f'<circle cx="{x}" cy="{y}" r="12" fill="{TEAL}"/>'
            f'<text x="{x}" y="{y + 5}" font-size="13" text-anchor="middle" style="fill:{IVORY};font-family:Courier New,monospace">{n}</text>')


DEFS = (f'<defs><marker id="ar" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto">'
        f'<path d="M0,0 L12,6 L0,12 z" fill="{TEAL}"/></marker></defs>')

# ====================================================================================================
# 1. big picture
# ====================================================================================================
T1 = {
    "en": dict(title="Hybrid Network: Office to VPC", sub="Site-to-Site VPN with pfSense, FRR and BGP (imaginary values)",
               office="Office (on-prem)", lan="LAN 192.168.10.0/24", pcs="PCs, servers", pf="pfSense", pf1="FRR · BGP AS 65000",
               pf2="public 203.0.113.10", vti="VTI AWS_T1 / AWS_T2", t1="IPsec tunnel 1 · BGP", t2="IPsec tunnel 2 · BGP",
               vpc="VPC 10.20.0.0/22 · us-east-1", vgw="VGW", vgw1="AS 64512", rt="Private route table",
               r1="10.20.0.0/22  → local", r2="0.0.0.0/0  → NAT gateway", r3="192.168.10.0/24 → vgw", r3n="(propagated by BGP)",
               prop="route propagation", sub_t="Private subnets", sub1="ALB, ECS, EC2, RDS", sub2="SG must allow 192.168.10.0/24",
               s1="Office PC sends to a 10.20.x.x address; pfSense has that prefix via BGP on the VTI.",
               s2="IPsec (ESP, AES-256) carries the packet through one of the two tunnels.",
               s3="The VGW decrypts it; the VPC delivers it by the local route to the private subnet.",
               s4="Reply goes back by the propagated route 192.168.10.0/24 → vgw. No NAT on the way.",
               s5="Security group and pfSense firewall still decide if it is allowed.",
               ok="works (path exists)", warn="needs your rule", bad="never public: public subnets have no propagation"),
    "es": dict(title="Red Híbrida: Oficina a VPC", sub="Site-to-Site VPN con pfSense, FRR y BGP (valores imaginarios)",
               office="Oficina (on-prem)", lan="LAN 192.168.10.0/24", pcs="PCs, servidores", pf="pfSense", pf1="FRR · BGP AS 65000",
               pf2="pública 203.0.113.10", vti="VTI AWS_T1 / AWS_T2", t1="Túnel IPsec 1 · BGP", t2="Túnel IPsec 2 · BGP",
               vpc="VPC 10.20.0.0/22 · us-east-1", vgw="VGW", vgw1="AS 64512", rt="Tabla de rutas privada",
               r1="10.20.0.0/22  → local", r2="0.0.0.0/0  → NAT gateway", r3="192.168.10.0/24 → vgw", r3n="(propagada por BGP)",
               prop="propagación de rutas", sub_t="Subredes privadas", sub1="ALB, ECS, EC2, RDS", sub2="El SG debe permitir 192.168.10.0/24",
               s1="Un PC de la oficina envía a una IP 10.20.x.x; pfSense tiene ese prefijo por BGP en la VTI.",
               s2="IPsec (ESP, AES-256) lleva el paquete por uno de los dos túneles.",
               s3="El VGW lo descifra; la VPC lo entrega por la ruta local a la subred privada.",
               s4="La respuesta vuelve por la ruta propagada 192.168.10.0/24 → vgw. Sin NAT en el camino.",
               s5="El security group y el firewall de pfSense siguen decidiendo si se permite.",
               ok="funciona (el camino existe)", warn="necesita tu regla", bad="nunca pública: las subredes públicas no tienen propagación"),
}


def img1(L):
    t = T1[L]
    s = [f'<svg viewBox="0 0 936 400" width="936" height="400">{DEFS}']
    # office
    s += [box(0, 70, 170, 250), txt(85, 100, t["office"], 17, 600, "middle"),
          txt(85, 135, t["lan"], 13, 400, "middle", cls="mono"), txt(85, 175, "▭ ▭ ▭", 24, 400, "middle", TEAL),
          txt(85, 200, t["pcs"], 14, 400, "middle", TEAL)]
    # pfsense
    s += [box(215, 70, 180, 250, fill="rgba(122,155,174,.35)", stroke=TEAL), txt(305, 100, t["pf"], 19, 700, "middle"),
          txt(305, 130, t["pf1"], 13, 400, "middle", cls="mono"), txt(305, 150, t["pf2"], 13, 400, "middle", cls="mono"),
          txt(305, 290, t["vti"], 13, 400, "middle", cls="mono")]
    s.append(line(170, 195, 215, 195, TEAL, 3, arrow=True))
    s.append(num(192, 180, 1))
    # tunnels
    s += [line(395, 160, 560, 160, OK, 4), line(395, 240, 560, 240, OK, 4),
          txt(478, 150, t["t1"], 13, 600, "middle", OK), txt(478, 230, t["t2"], 13, 600, "middle", OK),
          num(478, 180, 2), num(478, 260, 2)]
    # vpc container
    s += [box(540, 10, 396, 380, fill="rgba(240,237,229,.5)", stroke=TEAL, sw=3, dash="8 4"),
          txt(556, 34, t["vpc"], 14, 600, color=TEAL)]
    # vgw
    s += [box(560, 140, 100, 120, fill="rgba(122,155,174,.45)", stroke=TEAL), txt(610, 190, t["vgw"], 22, 700, "middle"),
          txt(610, 214, t["vgw1"], 13, 400, "middle", cls="mono"), num(610, 244, 3)]
    # route table
    s += [box(710, 50, 216, 150), txt(720, 74, t["rt"], 15, 600),
          txt(720, 102, t["r1"], 12, 400, cls="mono"), txt(720, 124, t["r2"], 12, 400, cls="mono"),
          f'<rect x="716" y="136" width="204" height="24" fill="rgba(94,127,90,.22)" stroke="{OK}" stroke-width="1.5"/>',
          txt(720, 153, t["r3"], 12, 600, cls="mono"), txt(720, 182, t["r3n"], 12, 400, color=OK), num(906, 70, 4)]
    s += [line(660, 185, 710, 130, OK, 3, arrow=True), txt(655, 130, t["prop"], 12, 400, "end", OK)]
    # private subnets
    s += [box(710, 240, 216, 130), txt(720, 264, t["sub_t"], 15, 600), txt(720, 290, t["sub1"], 13, 400, color=TEAL),
          txt(720, 340, t["sub2"], 12, 400, color=WARN), num(906, 260, 5),
          line(660, 215, 710, 290, TEAL, 3, arrow=True)]
    s += [box(556, 300, 130, 70, fill="rgba(164,70,63,.07)", stroke=BAD, dash="5 4"),
          txt(621, 322, "Public subnets", 13, 600, "middle", BAD) if L == "en" else txt(621, 322, "Subredes públicas", 13, 600, "middle", BAD),
          txt(621, 342, "no VGW routes" if L == "en" else "sin rutas VGW", 12, 400, "middle", BAD)]
    s.append("</svg>")
    steps = "".join(f'<div><b class="n">{i}</b>{esc(t["s" + str(i)])}</div>' for i in range(1, 6))
    legend = (f'<div class="legend"><span><i style="color:{OK}"></i>{esc(t["ok"])}</span>'
              f'<span><i style="color:{WARN};border-top-style:dashed"></i>{esc(t["warn"])}</span>'
              f'<span><i style="color:{BAD};border-top-style:dashed"></i>{esc(t["bad"])}</span></div>')
    return page(t["title"], head(t["title"], t["sub"]) + "".join(s) + f'<div class="steps">{steps}</div>' + legend)


# ====================================================================================================
# 2. three layers of addresses
# ====================================================================================================
T2 = {
    "en": dict(title="One VPN, Three Layers of Addresses", sub="Each set of IPs answers a different question",
               pf="pfSense", aws="AWS endpoint", l1="Outside IPs · the IPsec tunnel", l2="Inside IPs · the BGP link (169.254.10.0/30)",
               l3="Your CIDRs · real traffic",
               cols=("Layer", "Addresses (imaginary)", "Used by", "Question it answers"),
               rows=[("1  Outside", "203.0.113.10 ⇄ 198.51.100.21", "IKE (UDP 500/4500), ESP", "How do the two gateways find each other over the internet?"),
                     ("2  Inside", "169.254.10.2 ⇄ 169.254.10.1", "BGP (TCP 179), tunnel health", "How do the two routers talk inside the tunnel?"),
                     ("3  Your CIDRs", "192.168.10.0/24 ⇄ 10.20.0.0/22", "Applications", "Which networks are reachable through the tunnel?")],
               note1="/30 = 4 addresses: .0 network and .3 broadcast are not usable. Only .1 (AWS) and .2 (pfSense).",
               note2="Inside IPs live only in the tunnel. A service that sends from the VTI uses 169.254.x as source, and AWS has no route back: send DNS from the LAN interface."),
    "es": dict(title="Una VPN, Tres Capas de Direcciones", sub="Cada conjunto de IPs responde una pregunta distinta",
               pf="pfSense", aws="Endpoint AWS", l1="IPs externas · el túnel IPsec", l2="IPs internas · el enlace BGP (169.254.10.0/30)",
               l3="Tus CIDRs · tráfico real",
               cols=("Capa", "Direcciones (imaginarias)", "Las usa", "Pregunta que responde"),
               rows=[("1  Externas", "203.0.113.10 ⇄ 198.51.100.21", "IKE (UDP 500/4500), ESP", "¿Cómo se encuentran los dos gateways por internet?"),
                     ("2  Internas", "169.254.10.2 ⇄ 169.254.10.1", "BGP (TCP 179), salud del túnel", "¿Cómo hablan los dos routers dentro del túnel?"),
                     ("3  Tus CIDRs", "192.168.10.0/24 ⇄ 10.20.0.0/22", "Aplicaciones", "¿Qué redes se alcanzan a través del túnel?")],
               note1="/30 = 4 direcciones: .0 (red) y .3 (broadcast) no se usan. Solo .1 (AWS) y .2 (pfSense).",
               note2="Las IPs internas viven solo en el túnel. Un servicio que sale por la VTI usa 169.254.x de origen y AWS no tiene ruta de vuelta: enviá el DNS por la interfaz LAN."),
}


def img2(L):
    t = T2[L]
    s = [f'<svg viewBox="0 0 936 250" width="936" height="250">{DEFS}']
    s += [box(0, 60, 110, 130, fill="rgba(122,155,174,.4)", stroke=TEAL), txt(55, 115, t["pf"], 17, 700, "middle"),
          box(826, 60, 110, 130, fill="rgba(122,155,174,.4)", stroke=TEAL), txt(881, 108, t["aws"].split()[0], 16, 700, "middle"),
          txt(881, 128, " ".join(t["aws"].split()[1:]), 16, 700, "middle")]
    # outer pipe
    s += [box(130, 25, 676, 200, fill="rgba(122,155,174,.18)", stroke=SLATE, sw=3), txt(146, 48, t["l1"], 15, 600, color=TEAL),
          txt(146, 213, "203.0.113.10", 12, 400, cls="mono"), txt(790, 213, "198.51.100.21", 12, 400, "end", cls="mono")]
    # mid pipe
    s += [box(190, 65, 556, 120, fill="rgba(200,213,220,.7)", stroke=TEAL, sw=2, dash="6 3"), txt(206, 88, t["l2"], 14, 600, color=TEAL),
          txt(206, 177, "169.254.10.2", 12, 400, cls="mono"), txt(730, 177, "169.254.10.1", 12, 400, "end", cls="mono")]
    # inner traffic
    s += [line(260, 130, 676, 130, OK, 4, arrow=True), line(676, 150, 260, 150, OK, 4, arrow=True),
          txt(468, 120, "192.168.10.0/24  ⇄  10.20.0.0/22", 14, 600, "middle", OK, "mono"),
          txt(468, 170, t["l3"], 13, 600, "middle", OK)]
    s += [line(110, 125, 130, 125, TEAL, 3), line(806, 125, 826, 125, TEAL, 3), "</svg>"]
    th = "".join(f"<th>{esc(c)}</th>" for c in t["cols"])
    tr = "".join("<tr>" + "".join(f'<td class="{"mono" if i == 1 else ""}">{esc(c)}</td>' for i, c in enumerate(r)) + "</tr>" for r in t["rows"])
    css = (f"table{{width:100%;border-collapse:collapse;margin-top:14px;font-size:15px}}th{{background:{TEAL};color:{IVORY};text-align:left;padding:8px 10px;"
           f"letter-spacing:.05em;font-weight:600}}td{{padding:9px 10px;border-bottom:1px solid {SLATE};vertical-align:top}}"
           f"tr:nth-child(even) td{{background:rgba(200,213,220,.45)}}.nt{{margin-top:14px;display:grid;grid-template-columns:1fr 1fr;gap:14px}}")
    notes = f'<div class="nt"><div class="card small">{esc(t["note1"])}</div><div class="card small">{esc(t["note2"])}</div></div>'
    return page(t["title"], head(t["title"], t["sub"]) + "".join(s) + f"<table><tr>{th}</tr>{tr}</table>" + notes, css)


# ====================================================================================================
# 3. why 0.0.0.0/0
# ====================================================================================================
T3 = {
    "en": dict(title="Why Phase 2 Says 0.0.0.0/0", sub="Traffic selectors are not routes",
               a="Policy-style · fails", b="Route-based VTI · works", pfs="pfSense proposes", awsp="AWS proposes",
               local="local", remote="remote", fail="Selectors differ  →  TS_UNACCEPTABLE", okm="Selectors match  →  Phase 2 installed",
               fix="Fix: Phase 2 mode Routed (VTI), no local or remote network.",
               gates="So what decides which packets really use the tunnel?",
               g=[("Routing", "Only prefixes in the routing table point at the VTI. BGP installs 10.20.0.0/22 there; everything else keeps the WAN default route."),
                  ("Firewall + SG", "pfSense rules on IPsec / VTI tabs and AWS security groups still filter every flow."),
                  ("What you announce", "Announce only real office prefixes. Never announce 0.0.0.0/0 over BGP, or the whole office sends internet traffic to AWS.")],
               warn="The selector 0.0.0.0/0 means \"the tunnel does not filter\". It is not a default route."),
    "es": dict(title="Por Qué la Fase 2 Dice 0.0.0.0/0", sub="Los selectores de tráfico no son rutas",
               a="Estilo policy · falla", b="VTI basada en rutas · funciona", pfs="pfSense propone", awsp="AWS propone",
               local="local", remote="remoto", fail="Selectores distintos  →  TS_UNACCEPTABLE", okm="Selectores coinciden  →  Fase 2 instalada",
               fix="Solución: Fase 2 en modo Routed (VTI), sin red local ni remota.",
               gates="Entonces, ¿qué decide qué paquetes usan realmente el túnel?",
               g=[("Ruteo", "Solo los prefijos de la tabla de rutas apuntan a la VTI. BGP instala 10.20.0.0/22 ahí; todo lo demás sigue por la ruta por defecto de la WAN."),
                  ("Firewall + SG", "Las reglas de pfSense (pestañas IPsec / VTI) y los security groups de AWS siguen filtrando cada flujo."),
                  ("Lo que anunciás", "Anunciá solo prefijos reales de la oficina. Nunca anuncies 0.0.0.0/0 por BGP, o toda la oficina manda su tráfico de internet a AWS.")],
               warn="El selector 0.0.0.0/0 significa \"el túnel no filtra\". No es una ruta por defecto."),
}


def sel(label, local, remote, t):
    return (f'<div style="margin:8px 0"><b style="font-size:15px">{esc(label)}</b>'
            f'<div class="mono" style="margin-top:4px;background:rgba(44,62,74,.07);border-left:3px solid {SLATE};padding:6px 10px">'
            f'{esc(t["local"])}: {esc(local)}<br>{esc(t["remote"])}: {esc(remote)}</div></div>')


def img3(L):
    t = T3[L]
    left = (f'<div class="card" style="border-color:{BAD};border-style:dashed"><h2 style="color:{BAD}">✕ {esc(t["a"])}</h2>'
            + sel(t["pfs"], "192.168.10.0/24", "10.20.0.0/22", t) + sel(t["awsp"], "0.0.0.0/0", "0.0.0.0/0", t)
            + f'<div style="margin-top:10px;font-weight:600;color:{BAD}">{esc(t["fail"])}</div></div>')
    right = (f'<div class="card" style="border-color:{OK}"><h2 style="color:{OK}">✓ {esc(t["b"])}</h2>'
             + sel(t["pfs"], "0.0.0.0/0", "0.0.0.0/0", t) + sel(t["awsp"], "0.0.0.0/0", "0.0.0.0/0", t)
             + f'<div style="margin-top:10px;font-weight:600;color:{OK}">{esc(t["okm"])}</div>'
             + f'<div class="small" style="margin-top:6px">{esc(t["fix"])}</div></div>')
    gates = "".join(f'<div class="card" style="flex:1"><h2 style="font-size:18px"><span class="mono" style="color:{TEAL}">{i + 1}</span>  {esc(h)}</h2>'
                    f'<div class="small">{esc(b)}</div></div>' for i, (h, b) in enumerate(t["g"]))
    body = (head(t["title"], t["sub"]) + f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:18px">{left}{right}</div>'
            f'<div class="orn">❦</div><div style="text-align:center;font-family:Playfair Display,serif;font-size:20px;margin-bottom:12px">{esc(t["gates"])}</div>'
            f'<div style="display:flex;gap:14px">{gates}</div>'
            f'<div style="margin-top:16px;text-align:center;padding:10px;border:2px dashed {WARN};color:{WARN};font-weight:600;font-size:16px">'
            f'⚠ {esc(t["warn"])}</div>')
    return page(t["title"], body)


# ====================================================================================================
# 4. troubleshooting ladder
# ====================================================================================================
T4 = {
    "en": dict(title="Debug the Hybrid Link Bottom-Up", sub="Each layer depends on the one below it",
               up="start at 1, at the bottom, and go up", cols=("Check", "Symptom", "Cause → fix"),
               rows=[("1 · IPsec", "Tunnel DOWN · TS_UNACCEPTABLE · drops at first rekey (\"PFS: None\")",
                      "Policy-style networks, or PFS off → Phase 2 Routed (VTI), no networks, PFS group 16"),
                     ("2 · Inside link", "No reply from 169.254.10.1",
                      "VTI missing, IPs swapped, ICMP blocked → fix the VTI; ping from AWS_T1"),
                     ("3 · BGP", "Established, but \"0 BGP ROUTES\" or PfxRcd (Policy)",
                      "Nothing announced / eBGP policy → add Networks in FRR; \"No eBGP requires policy\""),
                     ("4 · Routes", "Only one PC works; AWS sees a /32",
                      "Host route announced → announce the full LAN prefix; check propagation on the route table"),
                     ("5 · Allow + names", "Timeouts, or DNS goes nowhere",
                      "SG lacks the CIDR, NAT on the VTI, DNS sent from 169.254 → allow CIDR, no NAT, DNS out via LAN")]),
    "es": dict(title="Depurá el Enlace Híbrido de Abajo Hacia Arriba", sub="Cada capa depende de la de abajo",
               up="empezá en 1, abajo, y subí", cols=("Revisar", "Síntoma", "Causa → solución"),
               rows=[("1 · IPsec", "Túnel DOWN · TS_UNACCEPTABLE · cae en el primer rekey (\"PFS: None\")",
                      "Redes estilo policy, o PFS apagado → Fase 2 Routed (VTI), sin redes, PFS grupo 16"),
                     ("2 · Enlace interno", "Sin respuesta de 169.254.10.1",
                      "VTI faltante, IPs cruzadas, ICMP bloqueado → corregí la VTI; ping desde AWS_T1"),
                     ("3 · BGP", "Established, pero \"0 BGP ROUTES\" o PfxRcd (Policy)",
                      "No se anuncia nada / política eBGP → agregá Networks en FRR; \"No eBGP requires policy\""),
                     ("4 · Rutas", "Solo un PC funciona; AWS ve un /32",
                      "Se anunció una ruta de host → anunciá el prefijo completo de la LAN; revisá la propagación"),
                     ("5 · Permisos + nombres", "Timeouts, o el DNS no llega",
                      "El SG no tiene el CIDR, NAT en la VTI, DNS desde 169.254 → permití el CIDR, sin NAT, DNS por la LAN")]),
}


def img4(L):
    t = T4[L]
    hdr = (f'<div style="display:grid;grid-template-columns:190px 1fr 1.25fr;font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:{TEAL}">'
           + "".join(f'<div style="padding:4px 12px">{esc(c)}</div>' for c in t["cols"]) + "</div>")
    # layer 1 at the bottom: reverse order of the list
    stack = f'<div style="display:flex;flex-direction:column-reverse">{rows_list(t)}</div>'
    body = (head(t["title"], t["sub"]) + hdr + stack +
            f'<div style="margin-top:14px;text-align:center;color:{TEAL};font-size:17px;letter-spacing:.1em">▲ {esc(t["up"])} ▲</div>')
    return page(t["title"], body)


def rows_list(t):
    out = ""
    for i, (a, b, c) in enumerate(t["rows"]):
        out += (f'<div style="display:grid;grid-template-columns:190px 1fr 1.25fr;border:2px solid {SLATE};margin-top:8px;background:rgba(200,213,220,.55)">'
                f'<div style="background:rgba(74,107,124,{0.97 - i * 0.07:.2f});color:{IVORY};padding:12px;font-family:Playfair Display,serif;font-size:18px;display:flex;align-items:center">{esc(a)}</div>'
                f'<div style="padding:12px;font-size:15px;border-right:1px solid {SLATE};color:{BAD}">{esc(b)}</div>'
                f'<div style="padding:12px;font-size:15px">{esc(c)}</div></div>')
    return out


IMAGES = [("three-layers", img2, 1064, 760), ("selectors", img3, 1064, 820), ("troubleshooting", img4, 1064, 800)]

if __name__ == "__main__":
    want_png = "--png" in sys.argv
    os.makedirs(HTML_DIR, exist_ok=True)
    if want_png:
        os.makedirs(PNG_DIR, exist_ok=True)
    for name, fn, w, h in IMAGES:
        for lang in ("en", "es"):
            base = f"hybrid-vpn-{name}-{lang}"
            path = os.path.join(HTML_DIR, base + ".html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(fn(lang))
            print("wrote", path)
            if want_png:
                subprocess.run([sys.executable, os.path.join(ROOT, "superdesign", "screenshot.py"), path,
                                os.path.join(PNG_DIR, f"{name}-{lang}.png"), str(w), str(h)], check=True)
