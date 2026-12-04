"""Diagram: VGW route propagation, which route tables learn the office prefix.
Usage: python3 superdesign/drawio_vgw_propagation.py
"""
from drawio_aws import *

TXT = {
    "en": dict(
        title="<b>VGW route propagation: which route tables learn the office prefix</b><br>Imaginary values. The VPN attaches to the VPC, not to a subnet. "
              "<font color='#0073BB'><b>Blue dashed = what you enable.</b></font>",
        vpn="<b>Site-to-Site VPN</b><br>BGP learned<br>192.168.10.0/24", cloud="VPC vpc-demo 10.20.0.0/22 (us-east-1)",
        vgw="<b>VGW</b><br>vgw-0abc123<br>attached to the VPC",
        rtp="<b>privateRouteTable</b><br>10.20.0.0/22 → local<br>0.0.0.0/0 → nat-gateway<br>pl-s3 → S3 gateway endpoint<br>"
            "<font color='#2E7D32'><b>192.168.10.0/24 → vgw-0abc123</b><br>(propagated by BGP)</font>",
        rtu="<b>publicRouteTable</b><br>10.20.0.0/22 → local<br>0.0.0.0/0 → igw<br><font color='#DD344C'>no VGW route: no path to the office</font>",
        priv="private subnets · 10.20.2.0/24 (1a) · 10.20.3.0/24 (1b)", pub="public subnets · 10.20.0.0/24 (1a)",
        ecs="<b>ECS / EC2 / RDS</b><br>can answer the office", nat="<b>NAT + public ALB</b><br>cannot reach the office",
        e0="BGP routes", e1="propagation ON", e2="propagation OFF",
        note="<b>Rules to remember</b><br>• Propagation is per route table. Enable it only where on-prem traffic must go (here: the private table).<br>"
             "• Routes appear only after BGP learns them (tunnel UP, routes accepted). With no connection yet, enabling it early is harmless.<br>"
             "• Longest prefix wins: 192.168.10.0/24 beats 0.0.0.0/0, so office traffic does not go to the NAT gateway.<br>"
             "• A route is a path, not a permission: security groups must still allow 192.168.10.0/24 (next diagram)."),
    "es": dict(
        title="<b>Propagación de rutas del VGW: qué tablas de rutas aprenden el prefijo de la oficina</b><br>Valores imaginarios. La VPN se adjunta a la VPC, no a una subred. "
              "<font color='#0073BB'><b>Azul punteado = lo que activás.</b></font>",
        vpn="<b>Site-to-Site VPN</b><br>BGP aprendió<br>192.168.10.0/24", cloud="VPC vpc-demo 10.20.0.0/22 (us-east-1)",
        vgw="<b>VGW</b><br>vgw-0abc123<br>adjunto a la VPC",
        rtp="<b>privateRouteTable</b><br>10.20.0.0/22 → local<br>0.0.0.0/0 → nat-gateway<br>pl-s3 → endpoint S3 gateway<br>"
            "<font color='#2E7D32'><b>192.168.10.0/24 → vgw-0abc123</b><br>(propagada por BGP)</font>",
        rtu="<b>publicRouteTable</b><br>10.20.0.0/22 → local<br>0.0.0.0/0 → igw<br><font color='#DD344C'>sin ruta al VGW: no hay camino a la oficina</font>",
        priv="subredes privadas · 10.20.2.0/24 (1a) · 10.20.3.0/24 (1b)", pub="subredes públicas · 10.20.0.0/24 (1a)",
        ecs="<b>ECS / EC2 / RDS</b><br>pueden responder a la oficina", nat="<b>NAT + ALB público</b><br>no llegan a la oficina",
        e0="rutas BGP", e1="propagación ON", e2="propagación OFF",
        note="<b>Reglas para recordar</b><br>• La propagación es por tabla de rutas. Activala solo donde el tráfico on-prem debe ir (acá: la tabla privada).<br>"
             "• Las rutas aparecen recién cuando BGP las aprende (túnel UP, rutas aceptadas). Sin conexión todavía, activarla antes no molesta.<br>"
             "• Gana el prefijo más largo: 192.168.10.0/24 le gana a 0.0.0.0/0, así que el tráfico de la oficina no va al NAT gateway.<br>"
             "• Una ruta es un camino, no un permiso: los security groups igual deben permitir 192.168.10.0/24 (próximo diagrama)."),
}


def build(d, t):
    d.cell("title", t["title"], 20, 10, 1060, 45, TEXT)
    d.cell("vpn", t["vpn"], 40, 290, S, S, VPN + BOTTOM)
    d.cell("cloud", t["cloud"], 170, 80, 910, 500, VPC)
    d.cell("vgw", t["vgw"], 210, 290, S, S, VGW + BOTTOM)
    d.cell("rtp", t["rtp"], 370, 120, 300, 170, GREENBOX)
    d.cell("rtu", t["rtu"], 370, 380, 300, 150, GREYBOX)
    d.cell("rtpconf", "", 364, 114, 312, 182, TOCONF)
    d.cell("priv", t["priv"], 740, 110, 320, 200, PRIV)
    d.cell("ecs", t["ecs"], 880, 180, S, S, ECS + BOTTOM)
    d.cell("pub", t["pub"], 740, 370, 320, 190, PUB)
    d.cell("nat", t["nat"], 880, 430, S, S, NATGW + BOTTOM)
    d.edge("e0", "vpn", "vgw", t["e0"], PURPLE, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;startArrow=classic;")
    d.edge("e1", "vgw", "rtp", t["e1"], GREEN, False, "exitX=1;exitY=0.25;entryX=0;entryY=0.5;", points=[(300, 303), (300, 205)])
    d.edge("e2", "vgw", "rtu", t["e2"], RED, True, "exitX=1;exitY=0.75;entryX=0;entryY=0.5;", points=[(300, 329), (300, 455)])
    d.edge("a1", "rtp", "priv", "", GREY, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
    d.edge("a2", "rtu", "pub", "", GREY, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
    d.cell("note", t["note"], 20, 600, 1060, 95, NOTE)


if __name__ == "__main__":
    run("vgw-propagation", TXT, build, 1100, 720)
