"""Diagram: resolving a private hosted zone from the office needs a Route 53 Resolver INBOUND endpoint.
Usage: python3 superdesign/drawio_dns_inbound.py
"""
from drawio_aws import *

TXT = {
    "en": dict(
        title="<b>DNS from the office to a private hosted zone: the Route 53 Resolver inbound endpoint</b><br>Imaginary values. A private zone is invisible to on-prem DNS. "
              "<font color='#0073BB'><b>Blue dashed = what you create or set.</b></font> Numbers = the order of one lookup.",
        office="Office (on-prem)", pc="<b>Office PC</b><br>asks app.internal.example.com",
        pf="<b>pfSense DNS Resolver</b> (Services &gt; DNS Resolver)<br><br><b>Domain Overrides:</b><br>&nbsp;&nbsp;domain <b>internal.example.com</b><br>"
           "&nbsp;&nbsp;server <b>10.20.2.10</b> and <b>10.20.3.10</b> (the endpoint IPs)<br><br>"
           "<b>Outgoing Network Interfaces: LAN</b><br>&nbsp;&nbsp;(the VTI address 169.254.x has no route back)<br><br>Any other name: normal DNS",
        aws="AWS · VPC 10.20.0.0/22", ep="<b>Resolver inbound endpoint</b><br>10.20.2.10 (1a)<br>10.20.3.10 (1b)",
        sg="<b>Endpoint security group</b><br>UDP + TCP 53 from <b>192.168.10.0/24</b><br>(no rule = the query times out)",
        zone="<b>Private hosted zone</b><br>internal.example.com<br>associated to the VPC", alb="<b>Internal ALB</b><br>app → alias",
        e1="1 query", e2="2 UDP/TCP 53 over the VPN", e3="3 answer from the private zone", e4="alias",
        why="<b>Why the endpoint?</b> The VPC resolver (VPC base + 2, 10.20.0.2) only answers queries that come from inside the VPC, and a private hosted zone "
            "exists only for the VPCs associated to it. The inbound endpoint gives your office DNS an IP inside the VPC to ask. It needs at least 2 IPs "
            "(2 AZs) and is billed per hour (check the current price). Routing: the office must reach those IPs over the tunnel (10.20.0.0/22 is already learned by BGP).",
        when="<b>When you do not need it</b><br>• Using only the AWS name of an internal load balancer (internal-xxxx.us-east-1.elb.amazonaws.com): it resolves to private IPs from any DNS. "
             "The IPs change, so always use the name.<br>• The other direction (AWS resolving office names) is a different piece: an <b>outbound</b> endpoint plus a forwarding rule."),
    "es": dict(
        title="<b>DNS de la oficina hacia una private hosted zone: el inbound endpoint de Route 53 Resolver</b><br>Valores imaginarios. Una zona privada es invisible para el DNS on-prem. "
              "<font color='#0073BB'><b>Azul punteado = lo que creás o configurás.</b></font> Números = el orden de una consulta.",
        office="Oficina (on-prem)", pc="<b>PC de la oficina</b><br>consulta app.internal.example.com",
        pf="<b>pfSense DNS Resolver</b> (Services &gt; DNS Resolver)<br><br><b>Domain Overrides:</b><br>&nbsp;&nbsp;dominio <b>internal.example.com</b><br>"
           "&nbsp;&nbsp;servidor <b>10.20.2.10</b> y <b>10.20.3.10</b> (las IPs del endpoint)<br><br>"
           "<b>Outgoing Network Interfaces: LAN</b><br>&nbsp;&nbsp;(la dirección VTI 169.254.x no tiene ruta de vuelta)<br><br>Cualquier otro nombre: DNS normal",
        aws="AWS · VPC 10.20.0.0/22", ep="<b>Resolver inbound endpoint</b><br>10.20.2.10 (1a)<br>10.20.3.10 (1b)",
        sg="<b>Security group del endpoint</b><br>UDP + TCP 53 desde <b>192.168.10.0/24</b><br>(sin regla = la consulta da timeout)",
        zone="<b>Private hosted zone</b><br>internal.example.com<br>asociada a la VPC", alb="<b>ALB interno</b><br>app → alias",
        e1="1 consulta", e2="2 UDP/TCP 53 por la VPN", e3="3 respuesta de la zona privada", e4="alias",
        why="<b>¿Por qué el endpoint?</b> El resolver de la VPC (base de la VPC + 2, 10.20.0.2) solo responde consultas que vienen de adentro de la VPC, y una private hosted zone "
            "existe solo para las VPCs asociadas. El inbound endpoint le da al DNS de tu oficina una IP dentro de la VPC para preguntar. Necesita al menos 2 IPs "
            "(2 AZ) y se factura por hora (revisá el precio actual). Ruteo: la oficina debe llegar a esas IPs por el túnel (10.20.0.0/22 ya lo aprende BGP).",
        when="<b>Cuándo no lo necesitás</b><br>• Si solo usás el nombre de AWS de un balanceador interno (internal-xxxx.us-east-1.elb.amazonaws.com): resuelve a IPs privadas desde cualquier DNS. "
             "Las IPs cambian, así que usá siempre el nombre.<br>• La otra dirección (AWS resolviendo nombres de la oficina) es otra pieza: un endpoint <b>outbound</b> más una regla de reenvío."),
}


def build(d, t):
    d.cell("title", t["title"], 20, 10, 1160, 60, TEXT)
    d.cell("office", t["office"], 20, 90, 500, 380, CORP)
    d.cell("pc", t["pc"], 50, 140, S, S, USERS + RIGHT)
    d.cell("pf", t["pf"], 40, 230, 460, 215, GREYBOX)
    d.cell("pfconf", "", 34, 224, 472, 227, TOCONF)
    d.cell("aws", t["aws"], 640, 90, 540, 380, CLOUD)
    d.cell("ep", t["ep"], 690, 160, S, S, R53RES + BOTTOM)
    d.cell("epconf", "", 640 + 28, 150, 130, 118, TOCONF)
    d.cell("sg", t["sg"], 670, 300, 250, 75, BOX + "fillColor=#FFFFFF;strokeColor=#0073BB;")
    d.cell("sgconf", "", 664, 294, 262, 87, TOCONF)
    d.cell("zone", t["zone"], 990, 160, S, S, ZONE + BOTTOM)
    d.cell("alb", t["alb"], 990, 330, S, S, ALB + BOTTOM)
    d.edge("f1", "pc", "pf", t["e1"], GREY, False, "exitX=0.5;exitY=1;entryX=0.1;entryY=0;")
    d.edge("f2", "pf", "ep", t["e2"], PURPLE, False, "exitX=1;exitY=0.2;entryX=0;entryY=0.5;", points=[(580, 273), (580, 186)])
    d.edge("f3", "ep", "zone", t["e3"], GREEN, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
    d.edge("f4", "zone", "alb", t["e4"], GREY, False, "exitX=0.5;exitY=1;entryX=0.5;entryY=0;")
    d.cell("why", t["why"], 20, 490, 1160, 85, NOTE)
    d.cell("when", t["when"], 20, 590, 1160, 75, NOTE)


if __name__ == "__main__":
    run("dns-inbound", TXT, build, 1200, 690)
