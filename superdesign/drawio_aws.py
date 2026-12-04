"""Shared helpers for the AWS-style draw.io generators (same style as <private-aws-repo>/docs/*_drawio.py).

Each diagram script defines TXT = {"en": {...}, "es": {...}} and a build(d, t) function, then calls run(name, build, w, h).
Output: superdesign/drawio/<name>-<lang>.drawio (compressed, loadable by the draw.io MCP).
Then: load + save with the draw.io MCP, and superdesign/export_drawio.sh <name>-<lang> <blog-slug> for the PNG.
All values in the diagrams are IMAGINARY.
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
USERS = ICON + "fillColor=#232F3E;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.users;"
USER = ICON + "fillColor=#232F3E;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.user;"
VGW = ICON + "fillColor=#8C4FFF;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.vpn_gateway;"
VPN = ICON + "fillColor=#8C4FFF;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.vpn_connection;"
CGW = ICON + "fillColor=#8C4FFF;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.customer_gateway;"
RTICON = ICON + "fillColor=#8C4FFF;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.route_table;"
ALB = ICON + "fillColor=#8C4FFF;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.application_load_balancer;"
NATGW = ICON + "fillColor=#8C4FFF;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.nat_gateway;"
R53RES = ICON + "fillColor=#8C4FFF;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.route_53_resolver;"
ZONE = ICON + "fillColor=#8C4FFF;strokeColor=none;pointerEvents=1;shape=mxgraph.aws4.hosted_zone;"
ECS = RES + "fillColor=#ED7100;resIcon=mxgraph.aws4.ecs;"
RDS = RES + "fillColor=#C925D1;resIcon=mxgraph.aws4.rds;"
SECRETS = RES + "fillColor=#DD344C;resIcon=mxgraph.aws4.secrets_manager;"
CWATCH = RES + "fillColor=#E7157B;resIcon=mxgraph.aws4.cloudwatch_2;"
BOX = "rounded=1;arcSize=3;whiteSpace=wrap;html=1;fontSize=11;align=left;verticalAlign=top;spacingLeft=8;spacingTop=4;"
GREYBOX = BOX + "fillColor=#F5F5F5;strokeColor=#666666;"
PURPLEBOX = BOX + "fillColor=#F3EEFF;strokeColor=#8C4FFF;strokeWidth=2;"
GREENBOX = BOX + "fillColor=#EAF4E8;strokeColor=#2E7D32;strokeWidth=2;"
REDBOX = BOX + "fillColor=#FDECEC;strokeColor=#DD344C;strokeWidth=2;dashed=1;"
TOCONF = "rounded=1;arcSize=3;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#0073BB;strokeWidth=2;dashed=1;"
NOTE = ("shape=note;size=14;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacingLeft=8;spacingTop=4;fontSize=11;"
        "fillColor=#FFF2CC;strokeColor=#D6B656;")
TEXT = "text;html=1;align=left;verticalAlign=top;fontSize=14;strokeColor=none;fillColor=none;"
S = 52
PURPLE, BLUE, GREY, ORANGE, GREEN, RED = "#8C4FFF", "#0073BB", "#545B64", "#ED7100", "#2E7D32", "#DD344C"


class D:
    def __init__(self):
        self.cells = []

    @staticmethod
    def esc(v):
        return escape(v, {'"': "&quot;"})

    def cell(self, id_, label, x, y, w, h, style):
        self.cells.append(f'<mxCell id="{id_}" value="{self.esc(label)}" style="{style}" vertex="1" parent="1">'
                          f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')

    def edge(self, id_, src, dst, label, color, dashed=False, extra="", points=None):
        pts = "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in (points or []))
        geo = (f'<mxGeometry relative="1" as="geometry"><Array as="points">{pts}</Array></mxGeometry>' if pts
               else '<mxGeometry relative="1" as="geometry"/>')
        style = (f"edgeStyle=orthogonalEdgeStyle;rounded=1;endArrow=classic;html=1;fontSize=11;strokeWidth=2;strokeColor={color};"
                 f"fontColor={color};labelBackgroundColor=#ffffff;{'dashed=1;' if dashed else ''}{extra}")
        self.cells.append(f'<mxCell id="{id_}" value="{self.esc(label)}" style="{style}" edge="1" parent="1" source="{src}" target="{dst}">{geo}</mxCell>')

    def xml(self, name, w, h):
        inner = (f'<mxGraphModel dx="1500" dy="800" grid="1" gridSize="10" page="1" pageWidth="{w}" pageHeight="{h}">'
                 '<root><mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(self.cells) + "</root></mxGraphModel>")
        # compressed form, as in <private-aws-repo>/docs/route_tables_flow_drawio.py (the draw.io MCP loads this)
        c = zlib.compressobj(9, zlib.DEFLATED, -15)
        data = c.compress(urllib.parse.quote(inner, safe="~()*!.'").encode()) + c.flush()
        return f'<mxfile><diagram name="{name}" id="{name[:8]}">{base64.b64encode(data).decode()}</diagram></mxfile>'


def run(name, txt, build, w, h):
    os.makedirs(OUT_DIR, exist_ok=True)
    for lang in ("en", "es"):
        d = D()
        build(d, txt[lang])
        p = os.path.join(OUT_DIR, f"{name}-{lang}.drawio")
        open(p, "w", encoding="utf-8").write(d.xml(name, w, h))
        print(f"{len(d.cells)} cells -> {p}")
