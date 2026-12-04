"""Diagram: the allow path, pfSense firewall/NAT/DNS and AWS security groups.
Usage: python3 superdesign/drawio_allow_path.py
"""
from drawio_aws import *

TXT = {
    "en": dict(
        title="<b>Routes are not permission: the places that can still block the office</b><br>Imaginary values. "
              "<font color='#0073BB'><b>Blue dashed = you must allow it.</b></font> Check in this order.",
        office="Office (on-prem)", pc="<b>Office PC</b><br>192.168.10.20",
        rules="<b>pfSense, 5 places</b><br>1. Rules &gt; <b>LAN</b>: allow 192.168.10.0/24 → 10.20.0.0/22 (443, DNS 53)<br>"
              "2. Rules &gt; <b>IPsec</b> and <b>AWS_T1 / AWS_T2</b>: allow TCP 179 + ICMP from 169.254.10.1 and 169.254.20.1; allow LAN ⇄ 10.20.0.0/22<br>"
              "3. Rules &gt; <b>WAN</b>: UDP 500 and 4500 (added automatically)<br>4. NAT &gt; Outbound: <b>no NAT</b> for 10.20.0.0/22 (keep the real source IP)<br>"
              "5. DNS for a private hosted zone: Domain Override → the <b>Resolver inbound endpoint</b> IPs, outgoing interface = <b>LAN</b> (see the DNS diagram)",
        aws="AWS · VPC 10.20.0.0/22", sgp="security groups (the only filter: the NACL is allow-all)",
        alb="<b>Internal ALB</b><br>:443", rds="<b>RDS</b><br>:5432",
        sgn="<b>alb-sg:</b> TCP 443 from <b>192.168.10.0/24</b><br><b>rds-sg:</b> TCP 5432 from <b>192.168.10.0/24</b><br><b>resolver-endpoint-sg:</b> UDP + TCP 53 from <b>192.168.10.0/24</b><br>No security group allows it by default.",
        e1="1", e2="2 VTI · IPsec · VGW, no NAT",
        mon="<b>Monitor and test</b><br>CloudWatch alarm on AWS/VPN TunnelState &lt; 1 for both tunnel IPs (missing data = down). Test from an office PC: nslookup the private name against an endpoint IP first, then without it (pfSense override), then curl. "
            "<b>Timeout</b> = it never arrived or the reply did not return (pfSense rule, NAT, route, security group). <b>404 / reset</b> = it arrived (application rules)."),
    "es": dict(
        title="<b>Una ruta no es un permiso: los lugares que todavía pueden bloquear a la oficina</b><br>Valores imaginarios. "
              "<font color='#0073BB'><b>Azul punteado = lo tenés que permitir.</b></font> Revisá en este orden.",
        office="Oficina (on-prem)", pc="<b>PC de la oficina</b><br>192.168.10.20",
        rules="<b>pfSense, 5 lugares</b><br>1. Rules &gt; <b>LAN</b>: permitir 192.168.10.0/24 → 10.20.0.0/22 (443, DNS 53)<br>"
              "2. Rules &gt; <b>IPsec</b> y <b>AWS_T1 / AWS_T2</b>: permitir TCP 179 + ICMP desde 169.254.10.1 y 169.254.20.1; permitir LAN ⇄ 10.20.0.0/22<br>"
              "3. Rules &gt; <b>WAN</b>: UDP 500 y 4500 (se agregan solas)<br>4. NAT &gt; Outbound: <b>sin NAT</b> para 10.20.0.0/22 (conservar la IP de origen real)<br>"
              "5. DNS de una private hosted zone: Domain Override → las IPs del <b>Resolver inbound endpoint</b>, interfaz de salida = <b>LAN</b> (ver el diagrama de DNS)",
        aws="AWS · VPC 10.20.0.0/22", sgp="security groups (el único filtro: la NACL permite todo)",
        alb="<b>ALB interno</b><br>:443", rds="<b>RDS</b><br>:5432",
        sgn="<b>alb-sg:</b> TCP 443 desde <b>192.168.10.0/24</b><br><b>rds-sg:</b> TCP 5432 desde <b>192.168.10.0/24</b><br><b>resolver-endpoint-sg:</b> UDP + TCP 53 desde <b>192.168.10.0/24</b><br>Ningún security group lo permite por defecto.",
        e1="1", e2="2 VTI · IPsec · VGW, sin NAT",
        mon="<b>Monitoreo y prueba</b><br>Alarma CloudWatch en AWS/VPN TunnelState &lt; 1 para las dos IPs de túnel (sin datos = caído). Probá desde un PC de la oficina: nslookup del nombre privado contra una IP del endpoint, luego sin ella (override de pfSense), y luego curl. "
            "<b>Timeout</b> = no llegó o la respuesta no volvió (regla pfSense, NAT, ruta, security group). <b>404 / reset</b> = llegó (reglas de la aplicación)."),
}


def build(d, t):
    d.cell("title", t["title"], 20, 10, 1160, 45, TEXT)
    d.cell("office", t["office"], 20, 80, 560, 370, CORP)
    d.cell("pc", t["pc"], 50, 120, S, S, USERS + RIGHT)
    d.cell("rules", t["rules"], 40, 230, 520, 180, GREYBOX)
    d.cell("rulesconf", "", 34, 224, 532, 192, TOCONF)
    d.cell("aws", t["aws"], 700, 80, 480, 370, CLOUD)
    d.cell("sgp", t["sgp"], 720, 125, 440, 305, PRIV)
    d.cell("alb", t["alb"], 760, 170, S, S, ALB + BOTTOM)
    d.cell("rds", t["rds"], 1040, 170, S, S, RDS + BOTTOM)
    d.cell("sgn", t["sgn"], 735, 310, 410, 95, BOX + "fillColor=#FFFFFF;strokeColor=#0073BB;")
    d.cell("sgconf", "", 729, 304, 422, 107, TOCONF)
    d.edge("f1", "pc", "rules", t["e1"], GREY, False, "exitX=0.5;exitY=1;entryX=0.1;entryY=0;")
    d.edge("f2", "rules", "alb", t["e2"], PURPLE, False, "exitX=1;exitY=0.15;entryX=0;entryY=0.5;", points=[(630, 257), (630, 196)])
    d.edge("f3", "alb", "rds", ":5432", ORANGE, False, "exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
    d.cell("mon", t["mon"], 20, 470, 1160, 85, NOTE)


if __name__ == "__main__":
    run("allow-path", TXT, build, 1200, 580)
