---
title:
  en: 'Running a Small API on a Home Server: systemd Units, a Short Deploy Script and a Backup You Have Restored'
  es: 'Una API Pequeña en un Servidor Casero: Unidades systemd, un Script de Despliegue Corto y un Respaldo Que Ya Restauraste'
excerpt:
  en: 'My Quarkus API runs on a home server with no orchestrator. Three systemd services restart it, a short script deploys it, and a nightly timer backs up its database, with a heartbeat that alerts when a night is missed. This is the whole setup, and what it does not cover.'
  es: 'Mi API Quarkus corre en un servidor casero sin orquestador. Tres servicios systemd la reinician, un script corto la despliega y un timer nocturno respalda su base de datos, con un latido que avisa si falta una noche. Esta es la configuración completa y lo que no cubre.'
date: 2026-12-20
tags: ['systemd', 'quarkus', 'postgres', 'backup', 'homelab', 'deploy']
draft: true
---

<div class="lang-en">

I run a Quarkus API and its Postgres database on a home server. There is no
Kubernetes, no CI/CD runner on the server and no deploy tool. What I have is
systemd, one shell script and a backup timer. It is small enough to read in
five minutes, and it has survived reboots and a power cut.

This post shows all of it. The Windows and WSL layer underneath is in
[WSL2 as an always-on server](/blog/2026-12-20-wsl2-always-on-server), and the
Cloudflare tunnel and SSH are in
[the Oracle VM post](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel). Paths,
hostnames and IDs below are placeholders.

**Decision record**

- **Goal:** the API restarts by itself, a deploy takes one command, and I can get the data back after a disk or database failure.
- **Constraints:** one machine, one person, no paid tools, and the code repository is private.
- **Decision:** systemd for process supervision, a short script for deploys, and a nightly `pg_dump` on a systemd timer with an alert when a night is missed.
- **Main risk I accept:** a deploy restarts the API, so there are a few seconds of downtime, and there is no automatic rollback.

**Contents**

- [What I tested and what I did not](#tested)
- [The picture](#picture)
- [Part 1: systemd keeps it running](#systemd)
- [Part 2: the deploy script](#deploy)
- [Part 3: the nightly backup](#backup)
- [Part 4: know when a night is missed](#heartbeat)
- [Restore it before you need it](#restore)
- [What it would look like with everything in Docker](#docker)
- [What this protects against, and what it does not](#threats)
- [Traps](#traps)
- [Fact-check & resources](#fact-check)

![Four parts: keep it running, deploy, back up every night, know when a night is missed](/blog/2026-12-20-home-server-systemd-deploy-backup/home-server-systemd-deploy-backup-en.png)

<a id="tested"></a>

## What I tested and what I did not

| Part | Tested on the real machine |
|---|---|
| Services restart at boot and after a crash | yes (Windows restart, services back with nobody logged in) |
| Deploy script on a normal change | yes (it is how I deploy) |
| Nightly backup run, and the heartbeat reaching the monitor | yes |
| The empty-dump check and the 14-day cleanup firing | **no** (read from the script, I did not force either) |
| Backup heartbeat: DOWN when missed, UP after a good run | yes |
| Restore of a backup into an empty database | yes (18 Dec 2026, same row counts) |
| Deploy with a build that fails, to confirm the old API keeps running | **no** (follows from `set -e`, but I did not force a failure) |
| Rollback to the previous version | **no** (there is none) |
| The API, web and tunnel as containers | **no** (a sketch, not tested) |
| Restore from the off-machine copy on the laptop | **no** |

<a id="picture"></a>

## The picture

```text
laptop                      GitHub                 home server
git push ─────────────────► main
deploy-script ──ssh (Tailscale)────────────────────► deploy.sh
                            main ◄── git fetch ───── git merge --ff-only
                                                     mvnw package   (fails: stop, old API keeps running)
                                                     systemctl restart api
                                                     Flyway migrates at start → "API ready"

systemd on the server       api · web · tunnel        Restart=always, start at boot
Docker                      db · nats · tiles         restart: unless-stopped
systemd timer, 03:30        backup.sh                 pg_dump → gzip → keep 14 days → ping the monitor
laptop timer, every 6 h     pull-backups              off-machine copy, kept 30 days
```

<a id="systemd"></a>

## Part 1: systemd keeps it running

The API is a plain `java -jar`. One unit file keeps it alive:

```ini
[Unit]
Description=My API (Quarkus, prod profile)
After=docker.service network-online.target
Wants=docker.service network-online.target

[Service]
User=<user>
WorkingDirectory=/home/<user>/<repo>/api
EnvironmentFile=/etc/<app>/api.env
ExecStart=/usr/bin/java -Xmx1g -jar target/quarkus-app/quarkus-run.jar
# the database may still be starting after a boot: retry until it answers
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Three choices matter:

- **`Restart=always` with `RestartSec=5`.** After a boot, the API can start before Postgres accepts connections. It fails, waits 5 seconds and tries again. I did not write any wait logic.
- **`EnvironmentFile` outside the repository.** Secrets live in `/etc/<app>/api.env`, owned by root with group read (`chown root:<user>`, `chmod 640`). Nothing secret is in git. The repository only has an `api.env.example`.
- **Containers use Docker's own policy.** Postgres, NATS and the map-tile service run with `restart: unless-stopped` from a small compose override file. Docker, not systemd, restarts them.

The web server (a small Python script serving static files) and the Cloudflare
tunnel have the same shape: a unit with `Restart=always`. An `install.sh` script
copies the units, runs `daemon-reload` and enables them. The tunnel unit is
enabled only with an explicit `--tunnel` flag, so a first install does not take
over the public hostnames by accident.

<a id="deploy"></a>

## Part 2: the deploy script

On the server, the whole deploy is this:

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."

git fetch -q origin main
git merge -q --ff-only origin/main
echo "at $(git log --oneline -1)"

(cd api && ./mvnw -q -B package -DskipTests)   # stops here if the build fails

sudo systemctl restart api
for _ in $(seq 1 60); do
  curl -fsS -o /dev/null http://localhost:8090/q/health/ready && { echo "API ready"; exit 0; }
  sleep 1
done
echo "API not ready after 60 s: journalctl -u api -n 50" >&2
exit 1
```

From the laptop, a second short script runs it over SSH on the Tailscale
address, after a `git push`. It also prints a note if you have uncommitted
changes, because the server deploys what is on GitHub, not what is on your disk.

What each line does:

- **`--ff-only`** refuses to create a merge commit on the server. If the server
  has local changes or its history diverged, the deploy stops, and nothing is
  half merged.
- **`set -e` plus the build step before the restart.** The restart line comes after
  the build, so a failed build ends the script before the running API is touched.
- **The wait loop** turns "I restarted it" into "it answers on its readiness
  endpoint". Flyway migrates the database when the app starts
  (`quarkus.flyway.migrate-at-start=true`), so a bad migration shows up here as
  "not ready after 60 s", with the log command in the message.
- **The server pulls from a private repo with a read-only deploy key.** It can
  fetch and never push.

I skip the tests in this script (`-DskipTests`) because I run them on the laptop
before the push. That is a habit, not a guarantee.

<a id="backup"></a>

## Part 3: the nightly backup

A service and a timer. The service runs the script once, and the timer decides
when:

```ini
# backup.timer
[Timer]
OnCalendar=*-*-* 03:30:00
Persistent=true

[Install]
WantedBy=timers.target
```

`Persistent=true` stores the last run on disk. If the machine was off at 03:30,
systemd runs the backup when the timer is activated again, for example after a
reboot. On a home server that loses power, this is the setting that matters.

The script does four things:

```bash
FILE="$DIR/app-$(date +%Y%m%d-%H%M).sql.gz"
docker compose exec -T db pg_dump -U <user> -d <db> --no-owner | gzip -9 > "$FILE.tmp"

# an empty or tiny dump means something failed: keep the old backups and say so
if [ "$(stat -c %s "$FILE.tmp")" -lt 1000 ]; then
  rm -f "$FILE.tmp"; echo "backup FAILED (empty dump)" >&2
  ping down "empty dump"; exit 1
fi
mv "$FILE.tmp" "$FILE"; chmod 600 "$FILE"
find "$DIR" -name 'app-*.sql.gz' -mtime +14 -delete
```

- It writes to a `.tmp` file and renames it only when the dump looks real, so a
  half written file never counts as a backup.
- An empty dump fails loudly and leaves the older backups alone. Cleanup happens
  after a good dump, so a run of bad nights cannot delete your last good one.
- The directory is `chmod 700` and each file `600`. The files are compressed,
  **not encrypted**.
- Retention is `find -mtime +14 -delete`. Fourteen days, nothing smarter.

A second timer, on the laptop, copies the server's backups every 6 hours and
keeps them 30 days. It is a user-level timer with `Persistent=true`, so it also
catches up after the laptop wakes from sleep. That is the off-machine copy: if
the server's disk dies, the laptop still has the files.

<a id="heartbeat"></a>

## Part 4: know when a night is missed

A backup that silently stops is worse than none, because you think you have one.
The script reports to a monitor:

- On success it calls a push URL with `status=up` and the file name and size.
- An `ERR` trap and the empty-dump check call it with `status=down`.
- The monitor expects a heartbeat every 25 hours (90,000 s, retries 0). The backup
  runs at 03:30, so a missed night raises an alert on the next day.

The "no heartbeat at all" case matters most. If the timer never fires, the script
never runs, so it cannot report anything. Only the monitor noticing the silence
catches that. I checked both directions: the monitor went DOWN when no heartbeat
arrived, and UP after the first good run.

The push URL is a secret. It goes in an environment file on the server, not in git.

<a id="restore"></a>

## Restore it before you need it

```bash
gunzip -c FILE.sql.gz | docker compose exec -T db psql -U <user> -d <db>
```

This is meant for an **empty** database. On 18 Dec 2026 I restored a backup on
the server and compared the row counts before and after. They matched. Until you
do that once, you have files, not backups.

I have not restored from the laptop's copy yet. That is the next test.

<a id="docker"></a>

## What it would look like with everything in Docker

This is a sketch of the alternative, not what I run. Today the database, NATS and
the map-tile service are containers, and the API, the web server and the tunnel are
systemd services. Here is the same setup with all six as containers:

```text
today                                       all in Docker (sketch, not tested)

systemd                                     systemd
 ├─ docker.service ─► db, nats, tiles        └─ docker.service ─► one compose project
 ├─ api      (java -jar)                          ├─ db        healthcheck: pg_isready
 ├─ web      (python)                             ├─ nats
 ├─ tunnel   (cloudflared)                        ├─ tiles
 └─ backup.timer ─► backup.sh                     ├─ api       depends_on: db healthy
                                                  ├─ web
deploy: git merge → mvnw package                  └─ tunnel    depends_on: api, web
        → systemctl restart api
                                            deploy: git merge → docker compose build api
backup: timer + script on the host                  → docker compose up -d api
                                            backup: the same host timer, running
secrets: /etc/<app>/api.env                         docker compose exec db pg_dump
                                            secrets: env_file or Docker secrets
                                            ports: none published; the tunnel reaches
                                                   the api by its service name
```

```yaml
# sketch only: docker-compose.yml
services:
  api:
    build: ./api
    restart: unless-stopped
    env_file: /etc/<app>/api.env
    depends_on:
      db: { condition: service_healthy }
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://localhost:8090/q/health/ready"]
  tunnel:
    image: cloudflare/cloudflared
    restart: unless-stopped
    command: tunnel --config /etc/cloudflared/config.yml run
    depends_on: [api, web]
```

What changes and what stays:

| Topic | systemd for the app | Everything in Docker |
|---|---|---|
| Waiting for Postgres | `Restart=always` retries until it answers | `depends_on` with a healthcheck, so the API does not start early |
| Deploy | build on the host, restart the unit | build an image, `up -d api` recreates the container |
| Rollback | none, the old jar is overwritten | possible: keep the previous image tag and start it |
| Java on the host | needs a JDK on the server | none, the JDK is in the image |
| Logs | `journalctl -u api` | `docker compose logs api`, or the journal if you set the logging driver |
| Ports | the tunnel reaches `localhost:8090` | no published port, the tunnel uses the service name on the compose network |
| What starts it all | systemd units | `docker.service`, then Docker's restart policy |
| The backup timer | systemd on the host | still systemd on the host, it only calls `docker compose exec` |

Two things stay the same either way. systemd still starts Docker at boot, so the
boot ordering problem moves, it does not disappear. And the backup timer, the
heartbeat and the restore test do not depend on how the API runs.

If you do publish a port, bind it to `127.0.0.1`. Docker's published ports bypass
the host firewall's `INPUT` rules, so `127.0.0.1:8090:8090` is the protection and a
bare `8090:8090` is not.

I did not move the API into Docker. The case for it is a rollback by image tag and
no JDK on the host. The case against is one more layer between the process and
`journalctl`, and a build that now needs a registry or a local image cache.

<a id="threats"></a>

## What this protects against, and what it does not

| Risk | Covered? |
|---|---|
| The API crashes, or Postgres is late after a boot | Yes. `Restart=always` retries |
| The machine reboots or loses power | Yes. Units and timers start at boot, and a missed backup runs at boot |
| A deploy with a build error | Yes, by design. The script stops before the restart |
| A deploy that builds but crashes at start | **No.** The old jar is gone. `Restart=always` loops, and the wait loop reports "not ready" |
| A bad database migration | **No.** Flyway only moves forward. Restore from the backup taken before it |
| Losing the server's disk | Partly. The laptop's copy is up to 6 hours old and I have not restored from it |
| Someone reading the backup files | **No.** They are not encrypted. Only the permissions protect them |
| Losing both the server and the laptop | **No.** There is no copy outside my home |

<a id="traps"></a>

## Traps

| Symptom | Cause | Fix |
|---|---|---|
| The API fails right after a boot | Postgres was not ready yet | `Restart=always` and `RestartSec=5` |
| The deploy says "not ready after 60 s" | A failed migration, or an environment value missing | `journalctl -u api -n 50` |
| The deploy changes nothing | The change was never pushed. The server deploys `origin/main` | Push first. The script prints a note |
| A backup runs but is useless | The dump was empty | The size check fails the run and pings DOWN |
| A backup never runs, and nothing complains | The timer is not enabled, or the machine was off | `Persistent=true`, and the 25-hour heartbeat |

<a id="fact-check"></a>

## Fact-check & resources

Checked against the vendor documentation on 20 Dec 2026:

- `Persistent=` in a timer unit stores the last trigger time on disk and runs the service when the timer is activated, if a run was missed while it was inactive. It only has an effect with `OnCalendar=`. [systemd.timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)
- `Restart=` and `RestartSec=` (default 100 ms) in a service unit. [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

The rest of the post describes my own setup, not a vendor claim. I ran each part
on my machine, except the items marked as not tested above.

</div>

<div class="lang-es">

Corro una API Quarkus y su base de datos Postgres en un servidor casero. No hay
Kubernetes, ni un runner de CI/CD en el servidor, ni una herramienta de despliegue.
Tengo systemd, un script de shell y un timer de respaldo. Es lo bastante pequeño
para leerlo en cinco minutos y ha sobrevivido reinicios y un corte de luz.

Este post muestra todo. La capa de Windows y WSL que está debajo está en
[WSL2 como servidor siempre encendido](/blog/2026-12-20-wsl2-always-on-server), y el
túnel de Cloudflare y SSH están en
[el post de la VM de Oracle](/blog/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel).
Las rutas, nombres de host e IDs de abajo son marcadores.

**Registro de decisión**

- **Objetivo:** que la API se reinicie sola, que un despliegue sea un solo comando y que pueda recuperar los datos tras una falla de disco o de base de datos.
- **Restricciones:** una máquina, una persona, sin herramientas de pago y un repositorio de código privado.
- **Decisión:** systemd para supervisar procesos, un script corto para desplegar y un `pg_dump` nocturno en un timer de systemd con una alerta si falta una noche.
- **Riesgo principal que acepto:** un despliegue reinicia la API, así que hay unos segundos de caída, y no hay reversión automática.

**Contenido**

- [Qué probé y qué no](#probado)
- [El esquema](#esquema)
- [Parte 1: systemd la mantiene en marcha](#systemd-es)
- [Parte 2: el script de despliegue](#despliegue)
- [Parte 3: el respaldo nocturno](#respaldo)
- [Parte 4: saber cuándo falta una noche](#latido)
- [Restáuralo antes de necesitarlo](#restaurar)
- [Cómo se vería con todo en Docker](#docker-es)
- [Contra qué protege esto, y contra qué no](#amenazas)
- [Trampas](#trampas)
- [Verificación de datos y recursos](#verificacion)

![Cuatro partes: mantenerla en marcha, desplegar, respaldar cada noche, saber cuándo falta una noche](/blog/2026-12-20-home-server-systemd-deploy-backup/home-server-systemd-deploy-backup-es.png)

<a id="probado"></a>

## Qué probé y qué no

| Parte | Probado en la máquina real |
|---|---|
| Los servicios reinician al arrancar y tras una caída | sí (reinicio de Windows, servicios de vuelta sin nadie con sesión) |
| Script de despliegue con un cambio normal | sí (así despliego) |
| Corrida del respaldo nocturno y el latido llegando al monitor | sí |
| El chequeo de volcado vacío y la limpieza de 14 días en acción | **no** (leído del script, no forcé ninguno) |
| Latido del respaldo: DOWN si falta, UP tras una buena corrida | sí |
| Restauración de un respaldo en una base vacía | sí (18 dic 2026, mismos conteos de filas) |
| Despliegue con una compilación que falla, para confirmar que la API vieja sigue | **no** (se deduce de `set -e`, pero no forcé un fallo) |
| Reversión a la versión anterior | **no** (no existe) |
| La API, la web y el túnel como contenedores | **no** (un boceto, sin probar) |
| Restauración desde la copia fuera de la máquina, en la laptop | **no** |

<a id="esquema"></a>

## El esquema

```text
laptop                      GitHub                 servidor casero
git push ─────────────────► main
script-despliegue ──ssh (Tailscale)────────────────► deploy.sh
                            main ◄── git fetch ───── git merge --ff-only
                                                     mvnw package   (falla: se detiene, la API vieja sigue)
                                                     systemctl restart api
                                                     Flyway migra al arrancar → "API ready"

systemd en el servidor      api · web · túnel         Restart=always, arranca con el sistema
Docker                      db · nats · tiles         restart: unless-stopped
timer de systemd, 03:30     backup.sh                 pg_dump → gzip → conserva 14 días → avisa al monitor
timer en la laptop, 6 h     pull-backups              copia fuera de la máquina, 30 días
```

<a id="systemd-es"></a>

## Parte 1: systemd la mantiene en marcha

La API es un `java -jar` simple. Un archivo de unidad la mantiene viva:

```ini
[Unit]
Description=Mi API (Quarkus, perfil prod)
After=docker.service network-online.target
Wants=docker.service network-online.target

[Service]
User=<usuario>
WorkingDirectory=/home/<usuario>/<repo>/api
EnvironmentFile=/etc/<app>/api.env
ExecStart=/usr/bin/java -Xmx1g -jar target/quarkus-app/quarkus-run.jar
# la base de datos puede seguir arrancando tras un reinicio: reintenta hasta que responda
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Tres decisiones importan:

- **`Restart=always` con `RestartSec=5`.** Tras un arranque, la API puede iniciar antes de que Postgres acepte conexiones. Falla, espera 5 segundos y reintenta. No escribí ninguna lógica de espera.
- **`EnvironmentFile` fuera del repositorio.** Los secretos viven en `/etc/<app>/api.env`, de root con lectura para el grupo (`chown root:<usuario>`, `chmod 640`). Nada secreto está en git. El repositorio solo tiene un `api.env.example`.
- **Los contenedores usan la política propia de Docker.** Postgres, NATS y el servicio de tiles del mapa corren con `restart: unless-stopped` desde un pequeño archivo compose de sobrescritura. Los reinicia Docker, no systemd.

El servidor web (un script pequeño de Python que sirve archivos estáticos) y el
túnel de Cloudflare tienen la misma forma: una unidad con `Restart=always`. Un
script `install.sh` copia las unidades, ejecuta `daemon-reload` y las habilita. La
unidad del túnel se habilita solo con una bandera explícita `--tunnel`, para que una
primera instalación no se apodere por accidente de los nombres de host públicos.

<a id="despliegue"></a>

## Parte 2: el script de despliegue

En el servidor, todo el despliegue es esto:

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."

git fetch -q origin main
git merge -q --ff-only origin/main
echo "at $(git log --oneline -1)"

(cd api && ./mvnw -q -B package -DskipTests)   # se detiene aquí si la compilación falla

sudo systemctl restart api
for _ in $(seq 1 60); do
  curl -fsS -o /dev/null http://localhost:8090/q/health/ready && { echo "API ready"; exit 0; }
  sleep 1
done
echo "API not ready after 60 s: journalctl -u api -n 50" >&2
exit 1
```

Desde la laptop, un segundo script corto lo ejecuta por SSH en la dirección
de Tailscale, después de un `git push`. También imprime un aviso si tienes cambios
sin confirmar, porque el servidor despliega lo que está en GitHub, no lo que está en
tu disco.

Qué hace cada línea:

- **`--ff-only`** se niega a crear un commit de merge en el servidor. Si el servidor
  tiene cambios locales o su historia divergió, el despliegue se detiene y nada
  queda a medias.
- **`set -e` más la compilación antes del reinicio.** La línea de reinicio viene
  después de la compilación, así que una compilación fallida termina el script antes
  de tocar la API en marcha.
- **El bucle de espera** convierte "la reinicié" en "responde en su endpoint de
  disponibilidad". Flyway migra la base de datos cuando la app arranca
  (`quarkus.flyway.migrate-at-start=true`), así que una migración mala aparece aquí
  como "not ready after 60 s", con el comando del log en el mensaje.
- **El servidor descarga de un repositorio privado con una llave de despliegue de
  solo lectura.** Puede traer cambios y nunca enviarlos.

Omito las pruebas en este script (`-DskipTests`) porque las corro en la laptop antes
del push. Es un hábito, no una garantía.

<a id="respaldo"></a>

## Parte 3: el respaldo nocturno

Un servicio y un timer. El servicio ejecuta el script una vez y el timer decide
cuándo:

```ini
# backup.timer
[Timer]
OnCalendar=*-*-* 03:30:00
Persistent=true

[Install]
WantedBy=timers.target
```

`Persistent=true` guarda en disco la última ejecución. Si la máquina estaba apagada
a las 03:30, systemd ejecuta el respaldo cuando el timer se activa de nuevo, por
ejemplo tras un reinicio. En un servidor casero que pierde la luz, este es el ajuste
que importa.

El script hace cuatro cosas:

```bash
FILE="$DIR/app-$(date +%Y%m%d-%H%M).sql.gz"
docker compose exec -T db pg_dump -U <usuario> -d <db> --no-owner | gzip -9 > "$FILE.tmp"

# un volcado vacío o diminuto significa que algo falló: conserva los respaldos viejos y avisa
if [ "$(stat -c %s "$FILE.tmp")" -lt 1000 ]; then
  rm -f "$FILE.tmp"; echo "backup FAILED (empty dump)" >&2
  ping down "empty dump"; exit 1
fi
mv "$FILE.tmp" "$FILE"; chmod 600 "$FILE"
find "$DIR" -name 'app-*.sql.gz' -mtime +14 -delete
```

- Escribe en un archivo `.tmp` y lo renombra solo cuando el volcado parece real, así
  que un archivo a medio escribir nunca cuenta como respaldo.
- Un volcado vacío falla con ruido y deja intactos los respaldos anteriores. La
  limpieza ocurre después de un buen volcado, así que una racha de noches malas no
  puede borrar tu último respaldo bueno.
- El directorio es `chmod 700` y cada archivo `600`. Los archivos están comprimidos,
  **no cifrados**.
- La retención es `find -mtime +14 -delete`. Catorce días, nada más sofisticado.

Un segundo timer, en la laptop, copia los respaldos del servidor cada 6 horas y los
conserva 30 días. Es un timer de usuario con `Persistent=true`, así que también se
pone al día cuando la laptop despierta de la suspensión. Esa es la copia fuera de la
máquina: si el disco del servidor muere, la laptop sigue teniendo los archivos.

<a id="latido"></a>

## Parte 4: saber cuándo falta una noche

Un respaldo que se detiene en silencio es peor que ninguno, porque crees que tienes
uno. El script reporta a un monitor:

- Si todo sale bien, llama a una URL push con `status=up` y el nombre y tamaño del archivo.
- Una trampa `ERR` y el chequeo de volcado vacío la llaman con `status=down`.
- El monitor espera un latido cada 25 horas (90.000 s, sin reintentos). El respaldo
  corre a las 03:30, así que una noche perdida levanta una alerta al día siguiente.

El caso de "ningún latido" es el más importante. Si el timer nunca se dispara, el
script nunca corre, así que no puede reportar nada. Solo que el monitor note el
silencio lo detecta. Comprobé ambas direcciones: el monitor pasó a DOWN cuando no
llegó un latido, y a UP tras la primera corrida buena.

La URL push es un secreto. Va en un archivo de entorno en el servidor, no en git.

<a id="restaurar"></a>

## Restáuralo antes de necesitarlo

```bash
gunzip -c ARCHIVO.sql.gz | docker compose exec -T db psql -U <usuario> -d <db>
```

Esto es para una base **vacía**. El 18 de diciembre de 2026 restauré un respaldo en
el servidor y comparé los conteos de filas antes y después. Coincidieron. Hasta que
lo haces una vez, tienes archivos, no respaldos.

Todavía no restauré desde la copia de la laptop. Esa es la próxima prueba.

<a id="docker-es"></a>

## Cómo se vería con todo en Docker

Este es un boceto de la alternativa, no lo que corro. Hoy la base de datos, NATS y el
servicio de tiles son contenedores, y la API, el servidor web y el túnel son
servicios de systemd. Aquí está la misma configuración con los seis como contenedores:

```text
hoy                                         todo en Docker (boceto, sin probar)

systemd                                     systemd
 ├─ docker.service ─► db, nats, tiles        └─ docker.service ─► un proyecto compose
 ├─ api      (java -jar)                          ├─ db        healthcheck: pg_isready
 ├─ web      (python)                             ├─ nats
 ├─ tunnel   (cloudflared)                        ├─ tiles
 └─ backup.timer ─► backup.sh                     ├─ api       depends_on: db healthy
                                                  ├─ web
despliegue: git merge → mvnw package              └─ tunnel    depends_on: api, web
            → systemctl restart api
                                            despliegue: git merge → docker compose build api
respaldo: timer + script en el host                     → docker compose up -d api
                                            respaldo: el mismo timer del host, ejecutando
secretos: /etc/<app>/api.env                          docker compose exec db pg_dump
                                            secretos: env_file o Docker secrets
                                            puertos: ninguno publicado; el túnel llega
                                                     a la api por el nombre del servicio
```

```yaml
# solo un boceto: docker-compose.yml
services:
  api:
    build: ./api
    restart: unless-stopped
    env_file: /etc/<app>/api.env
    depends_on:
      db: { condition: service_healthy }
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://localhost:8090/q/health/ready"]
  tunnel:
    image: cloudflare/cloudflared
    restart: unless-stopped
    command: tunnel --config /etc/cloudflared/config.yml run
    depends_on: [api, web]
```

Qué cambia y qué se mantiene:

| Tema | systemd para la app | Todo en Docker |
|---|---|---|
| Esperar a Postgres | `Restart=always` reintenta hasta que responde | `depends_on` con un healthcheck, así la API no arranca antes |
| Despliegue | compilar en el host y reiniciar la unidad | construir una imagen, `up -d api` recrea el contenedor |
| Reversión | ninguna, el jar viejo se sobrescribe | posible: guarda la etiqueta de la imagen anterior y levántala |
| Java en el host | necesita un JDK en el servidor | ninguno, el JDK está en la imagen |
| Logs | `journalctl -u api` | `docker compose logs api`, o el journal si configuras el driver de logs |
| Puertos | el túnel llega a `localhost:8090` | sin puerto publicado, el túnel usa el nombre del servicio en la red de compose |
| Qué lo inicia todo | unidades systemd | `docker.service`, luego la política de reinicio de Docker |
| El timer de respaldo | systemd en el host | sigue siendo systemd en el host, solo llama a `docker compose exec` |

Dos cosas se mantienen igual en ambos casos. systemd sigue iniciando Docker al
arrancar, así que el problema del orden de arranque se mueve, no desaparece. Y el
timer de respaldo, el latido y la prueba de restauración no dependen de cómo corre la
API.

Si publicas un puerto, enlázalo a `127.0.0.1`. Los puertos publicados de Docker
saltan las reglas `INPUT` del firewall del host, así que `127.0.0.1:8090:8090` es la
protección y un simple `8090:8090` no lo es.

No pasé la API a Docker. El argumento a favor es una reversión por etiqueta de imagen
y no tener JDK en el host. El argumento en contra es una capa más entre el proceso y
`journalctl`, y una compilación que ahora necesita un registro o un caché local de
imágenes.

<a id="amenazas"></a>

## Contra qué protege esto, y contra qué no

| Riesgo | ¿Cubierto? |
|---|---|
| La API se cae, o Postgres tarda tras un arranque | Sí. `Restart=always` reintenta |
| La máquina se reinicia o pierde la luz | Sí. Las unidades y los timers arrancan con el sistema, y un respaldo perdido corre al arrancar |
| Un despliegue con error de compilación | Sí, por diseño. El script se detiene antes del reinicio |
| Un despliegue que compila pero falla al arrancar | **No.** El jar viejo ya no está. `Restart=always` entra en bucle y el bucle de espera reporta "not ready" |
| Una migración de base de datos mala | **No.** Flyway solo avanza. Restaura el respaldo tomado antes |
| Perder el disco del servidor | Parcial. La copia de la laptop tiene hasta 6 horas y no restauré desde ella |
| Alguien que lea los archivos de respaldo | **No.** No están cifrados. Solo los protegen los permisos |
| Perder el servidor y la laptop a la vez | **No.** No hay copia fuera de mi casa |

<a id="trampas"></a>

## Trampas

| Síntoma | Causa | Solución |
|---|---|---|
| La API falla justo después de un arranque | Postgres aún no estaba listo | `Restart=always` y `RestartSec=5` |
| El despliegue dice "not ready after 60 s" | Una migración fallida, o falta un valor de entorno | `journalctl -u api -n 50` |
| El despliegue no cambia nada | El cambio nunca se envió. El servidor despliega `origin/main` | Haz push primero. El script imprime un aviso |
| Un respaldo corre pero no sirve | El volcado estaba vacío | El chequeo de tamaño falla la corrida y avisa DOWN |
| Un respaldo nunca corre y nada se queja | El timer no está habilitado, o la máquina estaba apagada | `Persistent=true` y el latido de 25 horas |

<a id="verificacion"></a>

## Verificación de datos y recursos

Comprobado contra la documentación del proveedor el 20 de diciembre de 2026:

- `Persistent=` en un timer guarda en disco la hora del último disparo y ejecuta el servicio cuando el timer se activa, si se perdió una ejecución mientras estaba inactivo. Solo tiene efecto con `OnCalendar=`. [systemd.timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)
- `Restart=` y `RestartSec=` (por defecto 100 ms) en una unidad de servicio. [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

El resto del post describe mi propia configuración, no una afirmación de un
proveedor. Ejecuté cada parte en mi máquina, salvo lo marcado arriba como no probado.

</div>
