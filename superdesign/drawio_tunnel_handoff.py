"""Diagram: the 2 tunnels of one Site-to-Site VPN and the values to hand over to the network admin.
Usage: python3 superdesign/drawio_tunnel_handoff.py   (then draw.io MCP load/save + superdesign/export_drawio.sh)
"""
from drawio_aws import *

TXT = {
    "en": dict(
        title="<b>One Site-to-Site VPN = 2 tunnels. These are the values you pass to the network admin</b><br>Imaginary values. "
              "<font color='#0073BB'><b>Blue dashed = what the admin must configure.</b></font> Pass the values for BOTH tunnels.",
        cloud="AWS Cloud - account 111122223333 (imaginary)", vgw="<b>VGW</b><br>ASN 64512",
        vpn="<b>VPN connection</b><br>vpn-0123456789abcdef0<br>dynamic (BGP)", sec="<b>Secrets Manager</b><br>vpn/demo/tunnel1<br>vpn/demo/tunnel2",
        cw="<b>CloudWatch alarms</b><br>TunnelState &lt; 1<br>one per tunnel IP",
        t1="<b>Tunnel 1</b><br>AWS outside IP: <b>198.51.100.21</b><br>Inside network: 169.254.10.0/30<br>AWS (BGP neighbor): 169.254.10.1<br>"
           "pfSense: <b>169.254.10.2</b><br>BGP AS: AWS 64512 · pfSense 65000<br>Pre-shared key: secret <b>vpn/demo/tunnel1</b><br>pfSense interface: AWS_T1",
        t2="<b>Tunnel 2</b><br>AWS outside IP: <b>198.51.100.77</b><br>Inside network: 169.254.20.0/30<br>AWS (BGP neighbor): 169.254.20.1<br>"
           "pfSense: <b>169.254.20.2</b><br>BGP AS: AWS 64512 · pfSense 65000<br>Pre-shared key: secret <b>vpn/demo/tunnel2</b><br>pfSense interface: AWS_T2",
        why="<b>Why two tunnels?</b> One VPN connection always creates 2 tunnels, on 2 different AWS endpoints. AWS can replace an endpoint "
            "during maintenance, so one tunnel can drop at any time. Configure both, or there is no redundancy.",
        office="Network admin (on-prem)", admin="<b>Network admin</b><br>reads the secrets (IAM)",
        hand="<b>What you hand over (for BOTH tunnels)</b><br>1. The 2 AWS outside IPs = the remote gateways<br>"
             "2. The 2 inside /30 networks, and which address is AWS and which is pfSense<br>3. The ASNs: AWS 64512, pfSense 65000<br>"
             "4. The pre-shared keys: they read them from Secrets Manager.<br>&nbsp;&nbsp;&nbsp;<b>Never by chat, email or git</b><br>"
             "5. The AWS CIDR to route: 10.20.0.0/22 (the office must not overlap it)<br>6. The algorithm values (Phase 1 and 2). Do not use the generic<br>"
             "&nbsp;&nbsp;&nbsp;AWS config file, it lists older defaults<br>7. Reminder: <b>pfSense must start the tunnel</b>, AWS only waits",
        pf="<b>pfSense</b> 203.0.113.10 builds AWS_T1 and AWS_T2 (next diagrams)",
        e1="1 values", e2="2 reads keys (IAM)"),
    "es": dict(
        title="<b>Una Site-to-Site VPN = 2 túneles. Estos son los valores que le pasás al admin de red</b><br>Valores imaginarios. "
              "<font color='#0073BB'><b>Azul punteado = lo que el admin debe configurar.</b></font> Pasá los valores de AMBOS túneles.",
        cloud="AWS Cloud - cuenta 111122223333 (imaginaria)", vgw="<b>VGW</b><br>ASN 64512",
        vpn="<b>Conexión VPN</b><br>vpn-0123456789abcdef0<br>dinámica (BGP)", sec="<b>Secrets Manager</b><br>vpn/demo/tunnel1<br>vpn/demo/tunnel2",
        cw="<b>Alarmas CloudWatch</b><br>TunnelState &lt; 1<br>una por IP de túnel",
        t1="<b>Túnel 1</b><br>IP externa de AWS: <b>198.51.100.21</b><br>Red interna: 169.254.10.0/30<br>AWS (vecino BGP): 169.254.10.1<br>"
           "pfSense: <b>169.254.10.2</b><br>AS BGP: AWS 64512 · pfSense 65000<br>Clave precompartida: secret <b>vpn/demo/tunnel1</b><br>Interfaz pfSense: AWS_T1",
        t2="<b>Túnel 2</b><br>IP externa de AWS: <b>198.51.100.77</b><br>Red interna: 169.254.20.0/30<br>AWS (vecino BGP): 169.254.20.1<br>"
           "pfSense: <b>169.254.20.2</b><br>AS BGP: AWS 64512 · pfSense 65000<br>Clave precompartida: secret <b>vpn/demo/tunnel2</b><br>Interfaz pfSense: AWS_T2",
        why="<b>¿Por qué dos túneles?</b> Una conexión VPN siempre crea 2 túneles, en 2 endpoints distintos de AWS. AWS puede reemplazar un endpoint "
            "en mantenimiento, así que un túnel se puede caer en cualquier momento. Configurá los dos, o no hay redundancia.",
        office="Admin de red (on-prem)", admin="<b>Admin de red</b><br>lee los secrets (IAM)",
        hand="<b>Qué le entregás (de AMBOS túneles)</b><br>1. Las 2 IPs externas de AWS = los remote gateways<br>"
             "2. Las 2 redes internas /30, y qué dirección es AWS y cuál pfSense<br>3. Los ASN: AWS 64512, pfSense 65000<br>"
             "4. Las claves precompartidas: las leen de Secrets Manager.<br>&nbsp;&nbsp;&nbsp;<b>Nunca por chat, email o git</b><br>"
             "5. El CIDR de AWS a enrutar: 10.20.0.0/22 (la oficina no debe solaparse)<br>6. Los valores de algoritmos (Fase 1 y 2). No uses el archivo<br>"
             "&nbsp;&nbsp;&nbsp;genérico de AWS, trae valores viejos<br>7. Recordatorio: <b>pfSense debe iniciar el túnel</b>, AWS solo espera",
        pf="<b>pfSense</b> 203.0.113.10 arma AWS_T1 y AWS_T2 (próximos diagramas)",
        e1="1 valores", e2="2 lee claves (IAM)"),
}


def build(d, t):
    d.cell("title", t["title"], 20, 10, 1120, 45, TEXT)
    d.cell("cloud", t["cloud"], 20, 80, 560, 520, CLOUD)
    d.cell("vgw", t["vgw"], 60, 150, S, S, VGW + BOTTOM)
    d.cell("vpn", t["vpn"], 210, 150, S, S, VPN + BOTTOM)
    d.cell("sec", t["sec"], 360, 150, S, S, SECRETS + BOTTOM)
    d.cell("cw", t["cw"], 480, 150, S, S, CWATCH + BOTTOM)
    d.cell("t1", t["t1"], 40, 270, 255, 170, GREENBOX)
    d.cell("t2", t["t2"], 310, 270, 255, 170, GREENBOX)
    d.cell("why", t["why"], 40, 465, 525, 115, NOTE)
    d.cell("office", t["office"], 640, 80, 500, 520, CORP)
    d.cell("admin", t["admin"], 680, 150, S, S, USER + RIGHT)
    d.cell("hand", t["hand"], 660, 250, 460, 235, BOX + "fillColor=#FFFFFF;strokeColor=#0073BB;")
    d.cell("handconf", "", 654, 244, 472, 247, TOCONF)
    d.cell("pf", t["pf"], 660, 510, 460, 50, GREYBOX)
    d.edge("e0", "vgw", "vpn", "", PURPLE, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;startArrow=classic;")
    d.edge("e1", "t2", "hand", t["e1"], GREEN, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
    d.edge("e2", "sec", "admin", t["e2"], BLUE, True, "exitX=0.5;exitY=0;entryX=0.5;entryY=0;", points=[(386, 128), (706, 128)])
    d.edge("e3", "hand", "pf", "", GREY, False, "exitX=0.5;exitY=1;entryX=0.5;entryY=0;")


if __name__ == "__main__":
    run("tunnel-handoff", TXT, build, 1160, 620)
