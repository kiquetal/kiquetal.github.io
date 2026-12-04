"""Generate superdesign/drawio/hybrid-architecture-{en,es}.drawio for the post
2026-11-21-site-to-site-vpn-pfsense-hybrid-routes.

Same process and style as <private-aws-repo>/docs/*_drawio.py (aws4 groups and icons, numbered flows, solid = works,
blue dashed = you must configure it). All values are IMAGINARY. Then: load/save with the draw.io MCP, export the PNG with
rlespinasse/drawio-export (see superdesign/export_drawio.sh).

Usage: python3 superdesign/hybrid_architecture_drawio.py
"""
import base64
import os
import urllib.parse
import zlib
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "superdesign", "drawio")

GRP = ("sketch=0;outlineConnect=0;gradientColor=none;html=1;whiteSpace=wrap;fontSize=12;fontStyle=0;container=1;"
       "pointerEvents=0;collapsible=0;recursiveResize=0;shape=mxgraph.aws4.group;verticalAlign=top;align=left;spacingLeft=30;dashed=0;")
CLOUD = GRP + "grIcon=mxgraph.aws4.group_aws_cloud_alt;strokeColor=#232F3E;fillColor=none;fontColor=#232F3E;fontStyle=1;"
REGION = GRP + "grIcon=mxgraph.aws4.group_region;strokeColor=#00A4A6;fillColor=none;fontColor=#147EBA;dashed=1;"
VPC = GRP + "grIcon=mxgraph.aws4.group_vpc2;strokeColor=#8C4FFF;fillColor=none;fontColor=#AAB7B8;fontStyle=1;"
PRIV = GRP + "grIcon=mxgraph.aws4.group_security_group;grStroke=0;strokeColor=#00A4A6;fillColor=#E6F6F7;fontColor=#147EBA;"
PUB = GRP + "grIcon=mxgraph.aws4.group_security_group;grStroke=0;strokeColor=#7AA116;fillColor=#F2F6E8;fontColor=#248814;"
CORP = GRP + "grIcon=mxgraph.aws4.group_corporate_data_center;strokeColor=#7D8998;fillColor=none;fontColor=#5A6C86;fontStyle=1;"
ICON = "sketch=0;outlineConnect=0;fontColor=#232F3E;gradientColor=none;dashed=0;html=1;fontSize=11;aspect=fixed;labelBackgroundColor=none;"
BOTTOM = "labelPosition=center;verticalLabelPosition=bottom;align=center;verticalAlign=top;"
RIGHT = "labelPosition=right;verticalLabelPosition=middle;align=left;verticalAlign=middle;spacingLeft=6;"
RES = ICON + "strokeColor=#ffffff;shape=mxgraph.aws4.resourceIcon;"
USERS = ICON + "fillColor=#232F3E;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.users;" + RIGHT
VGW = ICON + "fillColor=#8C4FFF;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.vpn_gateway;" + BOTTOM
VPN = ICON + "fillColor=#8C4FFF;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.vpn_connection;" + BOTTOM
ALB = ICON + "fillColor=#8C4FFF;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.application_load_balancer;" + BOTTOM
ECS = RES + "fillColor=#ED7100;resIcon=mxgraph.aws4.ecs;" + BOTTOM
RDS = RES + "fillColor=#C925D1;resIcon=mxgraph.aws4.rds;" + BOTTOM
BOX = "rounded=1;arcSize=3;whiteSpace=wrap;html=1;fontSize=11;align=left;verticalAlign=top;spacingLeft=8;spacingTop=4;"
TOCONF = "rounded=1;arcSize=3;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#0073BB;strokeWidth=2;dashed=1;"
NOTE = ("shape=note;size=14;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacingLeft=8;spacingTop=4;fontSize=11;"
        "fillColor=#FFF2CC;strokeColor=#D6B656;")
S = 52
PURPLE, BLUE, GREY, ORANGE, GREEN, RED = "#8C4FFF", "#0073BB", "#545B64", "#ED7100", "#2E7D32", "#DD344C"

TXT = {
    "en": dict(
        title="<b>Hybrid network: office behind pfSense to an AWS VPC over a Site-to-Site VPN (BGP)</b><br>Imaginary values. Solid = works. "
              "<font color='#0073BB'><b>Blue dashed frame = you must configure it.</b></font> Numbers = the order of one request.",
        office="Office (on-prem)", users="<b>Office users</b><br>LAN 192.168.10.0/24",
        pf="<b>pfSense</b> 203.0.113.10 (customer gateway, ASN 65000)<br><br>Phase 1: IKEv2, AES-256, SHA-512, DH 16, start immediately<br>"
           "Phase 2: <b>Routed (VTI)</b>, no local/remote network,<br>selectors 0.0.0.0/0, <b>PFS 16</b><br><br>"
           "VTI AWS_T1 169.254.10.2 (MTU 1436, MSS 1379)<br>VTI AWS_T2 169.254.20.2<br><br>"
           "<font color='#0073BB'><b>FRR BGP</b>: announces 192.168.10.0/24<br>never 0.0.0.0/0 · no NAT to 10.20.0.0/22</font>",
        vpn="<b>Site-to-Site VPN</b><br>2 IPsec tunnels (ESP), BGP<br>198.51.100.21 / .77", cloud="AWS Cloud - account 111122223333 (imaginary)",
        vpc="vpc-demo 10.20.0.0/22 - DNS support + hostnames on", vgw="<b>VGW</b><br>ASN 64512<br>attached to the VPC",
        rt="<b>Private route table</b> (all private subnets)<br>10.20.0.0/22 → local<br>0.0.0.0/0 → NAT gateway<br>"
           "<font color='#2E7D32'><b>192.168.10.0/24 → vgw</b><br>(propagated by BGP)</font>",
        priv="private subnets 10.20.2.0/24 + 10.20.3.0/24 (2 AZs)", alb="<b>Internal ALB</b><br>:443",
        ecs="<b>ECS service</b><br>:8080", rds="<b>RDS</b><br>:5432",
        sg="<font color='#0073BB'><b>Security groups:</b> allow 192.168.10.0/24<br>(none does by default)</font>",
        pub="public subnets 10.20.0.0/24: NAT + IGW, <b>no VGW propagation</b>: no route to the office",
        f1="1", f2="2", f3="3", f4="4 route propagation", f5="5 10.20.x.x",
        steps="<b>One request, step by step</b><br>1. A PC sends to 10.20.x.x. pfSense has that prefix from BGP, pointing at the VTI (not the WAN default route).<br>"
              "2. IPsec encrypts it into one of the two tunnels. The tunnel itself does not filter (selectors 0.0.0.0/0); routing decides what enters.<br>"
              "3. The VGW decrypts it. 4. The VGW has propagated 192.168.10.0/24 into the route table, so the reply returns the same way.<br>"
              "5. The local route delivers the packet to the private subnet. The security group still has to allow 192.168.10.0/24."),
    "es": dict(
        title="<b>Red híbrida: oficina detrás de pfSense hacia una VPC de AWS por Site-to-Site VPN (BGP)</b><br>Valores imaginarios. Sólido = funciona. "
              "<font color='#0073BB'><b>Marco azul punteado = lo tenés que configurar.</b></font> Números = el orden de un pedido.",
        office="Oficina (on-prem)", users="<b>Usuarios de la oficina</b><br>LAN 192.168.10.0/24",
        pf="<b>pfSense</b> 203.0.113.10 (customer gateway, ASN 65000)<br><br>Fase 1: IKEv2, AES-256, SHA-512, DH 16, iniciar ya<br>"
           "Fase 2: <b>Routed (VTI)</b>, sin red local/remota,<br>selectores 0.0.0.0/0, <b>PFS 16</b><br><br>"
           "VTI AWS_T1 169.254.10.2 (MTU 1436, MSS 1379)<br>VTI AWS_T2 169.254.20.2<br><br>"
           "<font color='#0073BB'><b>FRR BGP</b>: anuncia 192.168.10.0/24<br>nunca 0.0.0.0/0 · sin NAT a 10.20.0.0/22</font>",
        vpn="<b>Site-to-Site VPN</b><br>2 túneles IPsec (ESP), BGP<br>198.51.100.21 / .77", cloud="AWS Cloud - cuenta 111122223333 (imaginaria)",
        vpc="vpc-demo 10.20.0.0/22 - DNS support + hostnames activos", vgw="<b>VGW</b><br>ASN 64512<br>adjunto a la VPC",
        rt="<b>Tabla de rutas privada</b> (todas las subredes privadas)<br>10.20.0.0/22 → local<br>0.0.0.0/0 → NAT gateway<br>"
           "<font color='#2E7D32'><b>192.168.10.0/24 → vgw</b><br>(propagada por BGP)</font>",
        priv="subredes privadas 10.20.2.0/24 + 10.20.3.0/24 (2 AZ)", alb="<b>ALB interno</b><br>:443",
        ecs="<b>Servicio ECS</b><br>:8080", rds="<b>RDS</b><br>:5432",
        sg="<font color='#0073BB'><b>Security groups:</b> permitir 192.168.10.0/24<br>(ninguno lo hace por defecto)</font>",
        pub="subredes públicas 10.20.0.0/24: NAT + IGW, <b>sin propagación del VGW</b>: sin ruta a la oficina",
        f1="1", f2="2", f3="3", f4="4 propagación de rutas", f5="5 10.20.x.x",
        steps="<b>Un pedido, paso a paso</b><br>1. Un PC envía a 10.20.x.x. pfSense tiene ese prefijo por BGP, apuntando a la VTI (no a la ruta por defecto de la WAN).<br>"
              "2. IPsec lo cifra en uno de los dos túneles. El túnel no filtra (selectores 0.0.0.0/0); el ruteo decide qué entra.<br>"
              "3. El VGW lo descifra. 4. El VGW propagó 192.168.10.0/24 a la tabla de rutas, así que la respuesta vuelve por el mismo camino.<br>"
              "5. La ruta local entrega el paquete a la subred privada. El security group igual tiene que permitir 192.168.10.0/24."),
}


def build(lang):
    t = TXT[lang]
    cells = []

    def esc(v):
        return escape(v, {'"': "&quot;"})

    def cell(id_, label, x, y, w, h, style):
        cells.append(f'<mxCell id="{id_}" value="{esc(label)}" style="{style}" vertex="1" parent="1">'
                     f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')

    def edge(id_, src, dst, label, color, dashed=False, extra="", points=None):
        pts = "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in (points or []))
        geo = (f'<mxGeometry relative="1" as="geometry"><Array as="points">{pts}</Array></mxGeometry>' if pts
               else '<mxGeometry relative="1" as="geometry"/>')
        style = (f"edgeStyle=orthogonalEdgeStyle;rounded=1;endArrow=classic;html=1;fontSize=11;strokeWidth=2;strokeColor={color};"
                 f"fontColor={color};labelBackgroundColor=#ffffff;{'dashed=1;' if dashed else ''}{extra}")
        cells.append(f'<mxCell id="{id_}" value="{esc(label)}" style="{style}" edge="1" parent="1" source="{src}" target="{dst}">{geo}</mxCell>')

    cell("title", t["title"], 20, 10, 1300, 45, "text;html=1;align=left;verticalAlign=top;fontSize=14;strokeColor=none;fillColor=none;")
    # office
    cell("office", t["office"], 20, 80, 330, 520, CORP)
    cell("users", t["users"], 50, 130, S, S, USERS)
    cell("pf", t["pf"], 40, 230, 290, 300, BOX + "fillColor=#F5F5F5;strokeColor=#666666;")
    cell("pfconf", "", 34, 224, 302, 312, TOCONF)
    cell("vpn", t["vpn"], 430, 440, S, S, VPN)
    # AWS
    cell("cloud", t["cloud"], 520, 80, 800, 520, CLOUD)
    cell("region", "us-east-1", 535, 115, 770, 470, REGION)
    cell("vpc", t["vpc"], 550, 150, 740, 420, VPC)
    cell("vgw", t["vgw"], 600, 440, S, S, VGW)
    cell("rt", t["rt"], 575, 170, 200, 130, BOX + "fillColor=#F3EEFF;strokeColor=#8C4FFF;strokeWidth=2;")
    cell("priv", t["priv"], 800, 190, 480, 230, PRIV)
    cell("alb", t["alb"], 840, 250, S, S, ALB)
    cell("ecs", t["ecs"], 1020, 250, S, S, ECS)
    cell("rds", t["rds"], 1180, 250, S, S, RDS)
    cell("sg", t["sg"], 830, 360, 440, 40, "text;html=1;align=left;verticalAlign=middle;fontSize=11;strokeColor=none;fillColor=none;")
    cell("sgconf", "", 824, 352, 452, 54, TOCONF)
    cell("pub", t["pub"], 800, 450, 480, 70, PUB)
    cell("steps", t["steps"], 20, 620, 1300, 110, NOTE)
    # flows
    edge("f1", "users", "pf", t["f1"], GREY, False, "exitX=0.5;exitY=1;entryX=0.12;entryY=0;")
    edge("f2", "pf", "vpn", t["f2"], PURPLE, False, "exitX=1;exitY=0.787;entryX=0;entryY=0.5;startArrow=classic;")
    edge("f3", "vpn", "vgw", t["f3"], PURPLE, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;startArrow=classic;")
    edge("f4", "vgw", "rt", t["f4"], GREEN, False, "exitX=0.5;exitY=0;entryX=0.5;entryY=1;")
    edge("f5", "vgw", "alb", t["f5"], BLUE, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", points=[(790, 466), (790, 276)])
    edge("f6", "alb", "ecs", ":8080", ORANGE, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
    edge("f7", "ecs", "rds", ":5432", ORANGE, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
    inner = ('<mxGraphModel dx="1500" dy="800" grid="1" gridSize="10" page="1" pageWidth="1360" pageHeight="760">'
             '<root><mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(cells) + "</root></mxGraphModel>")
    # compressed form, as in <private-aws-repo>/docs/route_tables_flow_drawio.py (the draw.io MCP loads this)
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    data = c.compress(urllib.parse.quote(inner, safe="~()*!.'").encode()) + c.flush()
    return f'<mxfile><diagram name="hybrid-architecture" id="hyb">{base64.b64encode(data).decode()}</diagram></mxfile>'


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    for lang in ("en", "es"):
        p = os.path.join(OUT_DIR, f"hybrid-architecture-{lang}.drawio")
        open(p, "w", encoding="utf-8").write(build(lang))
        print("wrote", p)
