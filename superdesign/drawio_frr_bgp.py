"""Diagram: FRR on pfSense, one BGP session per tunnel, and which tunnel of the Site-to-Site connection owns each neighbor IP.
Usage: python3 superdesign/drawio_frr_bgp.py
"""
from drawio_aws import *

TXT = {
    "en": dict(
        title="<b>FRR on pfSense: one BGP session per tunnel</b><br>Imaginary values. BGP runs over the inside link (169.254.x.x), not over the public IPs. "
              "<font color='#0073BB'><b>Blue dashed = configured in FRR.</b></font><br>Each neighbor IP lives in one tunnel of the Site-to-Site connection.",
        pf="pfSense · AS 65000",
        frr="<b>FRR package</b> (System &gt; Package Manager), then Services &gt; FRR<br><br><b>Global:</b> enable · router ID · master password<br>"
            "<b>BGP:</b> local AS <b>65000</b><br><b>Neighbor 1:</b> <b>169.254.10.1</b> (tunnel 1) · remote AS 64512 · hold time 30<br>"
            "<b>Neighbor 2:</b> <b>169.254.20.1</b> (tunnel 2) · remote AS 64512 · hold time 30<br>"
            "<b>Networks:</b> <b>192.168.10.0/24</b><br>&nbsp;&nbsp;(the prefix must exist on pfSense: connected interface or static route)<br>"
            "<b>Advanced:</b> turn ON <b>No eBGP requires policy</b>",
        aws="AWS · VGW AS 64512", conn="Site-to-Site VPN · vpn-0123456789abcdef0",
        t1="<b>Tunnel 1</b> · outside IP 198.51.100.21<br>Inside network 169.254.10.0/30<br><b>169.254.10.1 = AWS, BGP neighbor 1</b><br>169.254.10.2 = pfSense (VTI AWS_T1)",
        t2="<b>Tunnel 2</b> · outside IP 198.51.100.77<br>Inside network 169.254.20.0/30<br><b>169.254.20.1 = AWS, BGP neighbor 2</b><br>169.254.20.2 = pfSense (VTI AWS_T2)",
        vgw="<b>VGW</b><br>AS 64512<br>both tunnels end here",
        awsnote="<b>What AWS does</b><br>• Sends the VPC CIDR 10.20.0.0/22 on both sessions<br>• Accepts up to <b>100 routes per tunnel</b> (send summaries)<br>"
                "• Puts 192.168.10.0/24 into every route table with propagation on<br>• Shows \"N BGP ROUTES\" per tunnel once it receives them",
        s1="BGP session 1 · neighbor 169.254.10.1", s2="BGP session 2 · neighbor 169.254.20.1", e3="both tunnels",
        snt="<b>pfSense announces</b> 192.168.10.0/24<br>FRR shows PfxSnt ≥ 1", rcv="<b>pfSense receives</b> 10.20.0.0/22<br>FRR shows PfxRcd ≥ 1",
        chk="<b>How to check</b><br><b>pfSense</b> Status &gt; FRR &gt; BGP: neighbor <b>Established</b>, PfxRcd ≥ 1, PfxSnt ≥ 1. "
            "<b>AWS</b>: tunnel <b>UP</b>, status \"N BGP ROUTES\", AcceptedRouteCount ≥ 1 "
            "(aws ec2 describe-vpn-connections ... VgwTelemetry). Established but 0 routes = nothing announced, or PfxRcd shows (Policy).",
        bad="<b>What pfSense must not announce:</b> <b>0.0.0.0/0</b> (the whole office would send its internet traffic to AWS) and the <b>VPC CIDR 10.20.0.0/22</b>. "
            "The VPC CIDR goes the other way: AWS announces it to you (\"pfSense receives\"), and the VPC already holds it as a local route. "
            "Announce only the office prefixes."),
    "es": dict(
        title="<b>FRR en pfSense: una sesión BGP por túnel</b><br>Valores imaginarios. BGP corre por el enlace interno (169.254.x.x), no por las IPs públicas. "
              "<font color='#0073BB'><b>Azul punteado = se configura en FRR.</b></font><br>Cada IP de vecino vive en un túnel de la conexión Site-to-Site.",
        pf="pfSense · AS 65000",
        frr="<b>Paquete FRR</b> (System &gt; Package Manager), luego Services &gt; FRR<br><br><b>Global:</b> enable · router ID · master password<br>"
            "<b>BGP:</b> local AS <b>65000</b><br><b>Neighbor 1:</b> <b>169.254.10.1</b> (túnel 1) · remote AS 64512 · hold time 30<br>"
            "<b>Neighbor 2:</b> <b>169.254.20.1</b> (túnel 2) · remote AS 64512 · hold time 30<br>"
            "<b>Networks:</b> <b>192.168.10.0/24</b><br>&nbsp;&nbsp;(el prefijo debe existir en pfSense: interfaz conectada o ruta estática)<br>"
            "<b>Advanced:</b> activar <b>No eBGP requires policy</b>",
        aws="AWS · VGW AS 64512", conn="VPN Site-to-Site · vpn-0123456789abcdef0",
        t1="<b>Túnel 1</b> · IP externa 198.51.100.21<br>Red interna 169.254.10.0/30<br><b>169.254.10.1 = AWS, vecino BGP 1</b><br>169.254.10.2 = pfSense (VTI AWS_T1)",
        t2="<b>Túnel 2</b> · IP externa 198.51.100.77<br>Red interna 169.254.20.0/30<br><b>169.254.20.1 = AWS, vecino BGP 2</b><br>169.254.20.2 = pfSense (VTI AWS_T2)",
        vgw="<b>VGW</b><br>AS 64512<br>los dos túneles terminan acá",
        awsnote="<b>Qué hace AWS</b><br>• Envía el CIDR de la VPC 10.20.0.0/22 en las dos sesiones<br>• Acepta hasta <b>100 rutas por túnel</b> (enviá resúmenes)<br>"
                "• Pone 192.168.10.0/24 en cada tabla de rutas con propagación<br>• Muestra \"N BGP ROUTES\" por túnel cuando las recibe",
        s1="Sesión BGP 1 · vecino 169.254.10.1", s2="Sesión BGP 2 · vecino 169.254.20.1", e3="los dos túneles",
        snt="<b>pfSense anuncia</b> 192.168.10.0/24<br>FRR muestra PfxSnt ≥ 1", rcv="<b>pfSense recibe</b> 10.20.0.0/22<br>FRR muestra PfxRcd ≥ 1",
        chk="<b>Cómo verificar</b><br><b>pfSense</b> Status &gt; FRR &gt; BGP: vecino <b>Established</b>, PfxRcd ≥ 1, PfxSnt ≥ 1. "
            "<b>AWS</b>: túnel <b>UP</b>, estado \"N BGP ROUTES\", AcceptedRouteCount ≥ 1 "
            "(aws ec2 describe-vpn-connections ... VgwTelemetry). Established pero 0 rutas = no se anuncia nada, o PfxRcd muestra (Policy).",
        bad="<b>Lo que pfSense no debe anunciar:</b> <b>0.0.0.0/0</b> (toda la oficina mandaría su tráfico de internet a AWS) y el <b>CIDR de la VPC 10.20.0.0/22</b>. "
            "El CIDR de la VPC va en el otro sentido: AWS te lo anuncia a vos (\"pfSense recibe\"), y la VPC ya lo tiene como ruta local. "
            "Anunciá solo los prefijos de la oficina."),
}


def build(d, t):
    d.cell("title", t["title"], 20, 10, 1160, 60, TEXT)
    d.cell("pf", t["pf"], 20, 80, 540, 440, CORP)
    d.cell("frr", t["frr"], 40, 125, 500, 220, GREYBOX)
    d.cell("frrconf", "", 34, 119, 512, 232, TOCONF)
    d.cell("snt", t["snt"], 40, 380, 250, 60, GREENBOX)
    d.cell("rcv", t["rcv"], 300, 380, 240, 60, GREENBOX)
    d.cell("aws", t["aws"], 780, 80, 400, 440, CLOUD)
    d.cell("conn", t["conn"], 800, 115, 360, 195, "rounded=1;arcSize=3;whiteSpace=wrap;html=1;fontSize=11;fontStyle=1;align=left;verticalAlign=top;"
           "spacingLeft=8;spacingTop=4;fillColor=none;strokeColor=#8C4FFF;strokeWidth=2;dashed=1;fontColor=#8C4FFF;")
    d.cell("t1", t["t1"], 815, 145, 330, 75, PURPLEBOX)
    d.cell("t2", t["t2"], 815, 228, 330, 75, PURPLEBOX)
    d.cell("vgw", t["vgw"], 945, 330, S, S, VGW + BOTTOM)
    d.cell("awsnote", t["awsnote"], 800, 405, 360, 105, GREENBOX)
    d.edge("b1", "frr", "t1", t["s1"], PURPLE, False, "exitX=1;exitY=0.2;entryX=0;entryY=0.5;startArrow=classic;", points=[(660, 169), (660, 182)])
    d.edge("b2", "frr", "t2", t["s2"], PURPLE, False, "exitX=1;exitY=0.45;entryX=0;entryY=0.5;startArrow=classic;", points=[(680, 224), (680, 265)])
    d.edge("b3", "conn", "vgw", t["e3"], PURPLE, False, "exitX=0.5;exitY=1;entryX=0.5;entryY=0;")
    d.cell("chk", t["chk"], 20, 540, 1160, 75, NOTE)
    d.cell("bad", t["bad"], 20, 630, 1160, 62, REDBOX)


if __name__ == "__main__":
    run("frr-bgp", TXT, build, 1200, 710)
