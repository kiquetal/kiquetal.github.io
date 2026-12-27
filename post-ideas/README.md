# Post ideas

Working list of future blog posts. This folder is outside `src/` and `public/`, so
it is not part of the site. The repo is public: write topics and angles only. No
real hostnames, IPs, tunnel IDs, tokens, account IDs or user counts.

Status values: `idea`, `branch started`, `draft`, `published`.

## Queue

| # | Working title | Status | Angle | Source material |
|---|---|---|---|---|
| 0 | A server with no open ports: keys-only SSH, Tailscale and a Cloudflare tunnel on an Oracle free VM | published | Published 21 Dec 2026 from branch `blog/oracle-vm-tailscale-cloudflare-tunnel` | `hosting-on-ser8/oracle-secure-vm-tailscale.md`, `cloudflare-tunnel-host-vs-docker.md` |
| 1a | WSL2 as an always-on server: idle timeouts, a boot task and Tailscale unattended mode | published | Branch `blog/wsl2-always-on-server`. The power-cut incident. Does not repeat the keys-only part of post 0. Merge only after post 0 is published | Rodamos `infra/ser8/windows.ps1` steps 1 to 4 |
| 1b | Who sets the clock under WSL2 | published | Branch `blog/wsl2-clock-who-sets-it`. Windows w32time stopped, chrony fighting WSL's time daemon, 2,779 warnings in 24 h, 1 to 3 ms after the fix. Published after 1a, which it links to | Rodamos `docs/arch-to-know.md` section 12, `docs/ser8-clock.drawio` |
| 2 | The tunnel is the bottleneck, not the machine | idea | Move the API from a laptop to a home server and load test it. Direct to the server it handled thousands of requests per second. Through Cloudflare and the tunnel one client reached tens. One tunnel per machine | Rodamos `docs/arch-to-know.md` sections 10 and 11 |
| 3 | Who watches the server: Uptime Kuma and Beszel on a second machine | idea (absorbs row 11) | Public status page, network probes, hub and agent bound to the Tailscale IP only. Links back to post 0 for the VM setup | Rodamos `docs/monitoring.md`, `docs/beszel-pattern.md` |
| 4 | Web Push with only JDK crypto | idea | RFC 8291 and 8292, the RFC test vector, an SSRF guard that accepts only real push services | Rodamos `docs/plan.md`, API code |
| 5 | Privacy decisions for a live location map | idea | A short delay and rounding on the public map. Why "hide the first km" was dropped: it guesses where someone lives | Rodamos `docs/plan.md` decisions of 14 Dec |
| 6 | Cloudflare Access in front of an admin path | idea | Protect `/admin` without a VPN | Rodamos `docs/arch-to-know.md` section 6 |
| 7 | Follow-up to post 0: testing what I had not tested | idea | Tagged-node policy and the cloud-init path on a throwaway VM, with real results. Update the "not tested" rows | Post 0, Tailscale admin access needed |
| 8 | Moving a Cloudflare tunnel to another machine | idea | A tunnel is an ID plus a credentials file. Copy the file, write the same config, stop the old machine, start the new one: same URLs, other machine. A second tunnel keeps the laptop for test data | Rodamos `docs/arch-to-know.md` section 10. Use placeholders for tunnel ID and hostnames |
| 9 | What a Quarkus API must be told behind a proxy | idea | Trust the forwarded headers, accept only expected Host values, take the real client IP from Cloudflare, set which pages may call the API | Rodamos `docs/arch-to-know.md` section 3. Read it in full first |
| 10 | Running a small API on a home server: systemd units, a short deploy script and a backup you have restored | draft | Branch `blog/home-server-systemd-deploy-backup`. Units with `Restart=always`, the deploy script, the nightly `pg_dump` timer with `Persistent=true`, the 25 h heartbeat, one real restore. Untested: failed-build deploy, restore from the laptop copy. Merge only after rows 1a and 1b | Rodamos `infra/ser8/deploy.sh`, units, `scripts/backup.sh`, `docs/arch-to-know.md` section 8 |
| 11 | Watching a home server from another machine with Beszel | merged into 3 | Hub and agent in SSH mode over Tailscale, agent bound to its Tailscale IP only. Trade-off of showing systemd services through a read-only D-Bus socket. Overlaps with post 3, so decide whether to merge them. Links to post 0 | Rodamos `docs/beszel-pattern.md`, `docs/monitoring.md` |
| 12 | Passwordless SSH to a Windows 11 server and its WSL Ubuntu, over Tailscale | merged into 1a | Now Problem 4 of the always-on post (branch `blog/wsl2-always-on-server`). Tested on 20 Dec 2026 (results in the post). Still open: leaving the Windows server on keys only, and a mixed-case account against a lowercase `AllowUsers`. Could become its own post later if it grows | `hosting-on-ser8/passwordless-ssh.md` (repo `/mydata/codes/2026/hosting-on-ser8`) |

| 13 | Programmed=True and nothing listens: port 80 on kgateway | idea | Strongest seniority signal. A hypothesis (non-root Envoy cannot bind 80), a first conclusion that was wrong, reading the controller source (kgateway adds the `ip_unprivileged_port_start` sysctl itself for listeners below 1024 and overrides your value), then forcing the failure on purpose with `omitDefaultSecurityContext`. Punchline: the Gateway reported `Programmed=True` while Envoy logged `cannot bind`. Baseline first, one change per run, expected result written before each run | `operator-apis/docs/lab/cluster-setup.md` steps 6a, 6e to 6i |
| 14 | Istio Gateway + VirtualService to Gateway API: a field-by-field map | idea | Evergreen, people search for it. Three objects in the old world (proxy install, Istio Gateway, VirtualService) against two in the new one, two CRDs both named Gateway on one cluster, what has no equivalent (`subset`, one hostname per listener, both sides must agree to attach a route). Uses the translation diagram | `operator-apis/docs/diagrams/istio-to-gateway-api.drawio`, the guide section "Old world to new world" |
| 15 | A gateway with no sidecar in front of a sidecar mesh | idea | PERMISSIVE works with plaintext, STRICT gives a 503 with nothing in the backend's metrics. The kgateway flag adds `sds` and an `istio-proxy` that only fetches a certificate (`DISABLE_ENVOY=true`). Measured cost: the controller restarts and every gateway pod is replaced. Proof from the sidecar's own metric (`connection_security_policy`) | `operator-apis/docs/lab/cluster-setup.md` steps 6c, 6d, 6j, diagram `istio-mtls-flag.drawio` |
| 16 | Debugging a container that has no `cat` | idea | Short post. The shell builtin `read` cut `1024` to `1`. Proof with `pid_max`. Reading the real value with `nsenter -n cat` from the node. Plus the other checks that worked: sidecar metrics, EndpointSlices, a dead port-forward | `operator-apis/docs/lab/debugging-tips.md` |
| 17 | Replacing an API gateway behind an Istio ingress with a one-line rollback | idea | Keep the ingress, point one VirtualService destination at the new gateway. Wait until the lab tests the open items (Host header, path rewrite, client IP, aggregation). Write it generically, no company details | `operator-apis` decision 0005 |

Suggested order after post 0: 1a, then 1b, then 3. Post 3 links to post 0.

## Notes to keep

- **Windows OpenSSH and `KbdInteractiveAuthentication`.** Microsoft's docs list it as not
  available on Windows and say the only authentication methods are `password` and
  `publickey`. **Tested on 20 Dec 2026** (OpenSSH_9.5p2 for Windows): `sshd -t` accepts
  it, and with `PasswordAuthentication no` only the server still offered
  `keyboard-interactive`. Adding `KbdInteractiveAuthentication no` left `publickey` only.
  Source: https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_server_configuration
- **`AllowUsers` on Windows.** Microsoft says account names must be lowercase. **Tested on
  20 Dec 2026:** it is enforced (`AllowUsers someoneelse` refused my key), and
  `AllowUsers KIQUETAL` still let the lowercase account in. Not tested: a mixed-case account
  against a lowercase pattern. The Windows server was restored to its original config and still
  accepts passwords; turning them off for good is not decided.
- **WSL idle shutdown.** `.wslconfig` has `instanceIdleTimeout` (default 15000 ms,
  `-1` disables) and, on Windows 11, `vmIdleTimeout` (default 60000 ms). Systemd in
  WSL is `[boot] systemd=true` in `/etc/wsl.conf`. Source:
  https://learn.microsoft.com/en-us/windows/wsl/wsl-config
- **Default SSH shell on Windows.** It is `cmd.exe`. The `DefaultShell` registry
  value changes it for the server. I used `RemoteCommand wsl -d Ubuntu` on one
  client alias instead, so scripts that expect cmd keep working.
- **Checklist for every post, from post 0:** a decision record at the top, a threat
  model ("what this protects against, and what it does not"), a "why not X" table,
  a fact-check section with links, tested and untested parts labeled, and
  placeholders for every real value.

## SER8 hosting series (added 20 Dec 2026)

Everything about the Windows 11 mini PC that runs the Rodamos API. Rows 1a and 1b
cover the Windows and WSL side. Suggested order for the rest: 8 and 10 first (no
testing needed), then 11 together with row 3, then 6. Skipped on purpose: the load
test (row 2), and Docker published ports bypassing the firewall (post 0 already
covers binding to `127.0.0.1`). Row 12 (Windows OpenSSH and WSL, keys only) is now a section of post 1a. The two Windows OpenSSH checks above were tested on 20 Dec 2026. Deciding to leave the Windows server on keys only is still open.

## Publishing order (set 20 Dec 2026)

Merge a branch to `master` only when the posts it links to are already live, so no
link is dead. Before each merge: set `draft: false`, check the `date` field, click
the internal links, and follow the "Before posting" list in the LinkedIn draft.

| Step | Post | Branch | Why here | Open before publishing |
|---|---|---|---|---|
| 1 | Row 0: Oracle VM, no open ports | `blog/oracle-vm-tailscale-cloudflare-tunnel` | **Published 21 Dec 2026** (`date` set to 2026-12-21, URL keeps the 12-19 slug). LinkedIn post: `linkedin-drafts/2026-12-19-oracle-vm-tailscale-cloudflare-tunnel.md` | Done. Untested rows stay labeled in the post |
| 2 | Row 1a: WSL2 always-on server | `blog/wsl2-always-on-server` | Links to step 1 and to 1b | Published 24 Dec 2026. Still open: decide whether to leave the Windows server on keys only (the post says it still accepts passwords). LinkedIn draft now has an SSH bullet. The infographic covers the four Windows settings, SSH is in the post |
| 2 | Row 1b: who sets the clock under WSL2 | `blog/wsl2-clock-who-sets-it` | Links to 1a and 1a links to it, so merge both in the same push | Nothing blocking |
| 3 | Row 10: small API on a home server | `blog/home-server-systemd-deploy-backup` | Links to steps 1 and 2 | Labeled untested in the post: a failed-build deploy, a restore from the laptop copy |

Step 2 (rows 1a and 1b) merged in the same push on 24 Dec 2026. Next: step 3.

Space the LinkedIn posts a few days apart: 1a first, then 1b. Rows 3, 5, 6, 8, 9 and 11
stay as ideas until they get a branch.

## kgateway and Gateway API series (added 27 Dec 2026)

Lab: minikube, Kubernetes 1.34, Istio 1.31.6, kgateway 2.5.3, Gateway API 1.7.0. Every
claim is measured in the lab or read in the source, with dates. The repo with the notes
(`operator-apis`) is private, so copy facts and diagrams, not file paths, into the posts.

Suggested order: 14 first (evergreen, search traffic, and it gives the reader the
vocabulary), then 13 (best story and LinkedIn hook), then 15, then 16 as a short one.
17 waits for the lab. Row 16 links to row 13.

LinkedIn hooks, one line each, to write in your own words:
- 13: "My gateway said Programmed=True. Envoy said Permission denied."
- 14: "Istio Gateway plus VirtualService is three objects. Gateway API is two. Here is the map."
- 15: "STRICT mTLS gave a 503, and the backend never saw the request."
- 16: "`read` told me 1. The kernel said 1024."

Keep out of every post: company or client names, real hostnames and IPs (pod IPs too),
anything about the product being built on top. Keep the "verified" and "not verified"
labels, as in the checklist above.



## Overall queue (set 27 Dec 2026)

Two series, alternated so one topic does not fill the feed. Each step is a blog post on
the site first, then a LinkedIn teaser a few days later.

| Step | Row | Post | State |
|---|---|---|---|
| 1 | 10 | Small API on a home server (systemd, deploy, backup) | draft, ready. Set today's `date`, test a failed-build deploy |
| 2 | 14 | Istio Gateway + VirtualService to Gateway API map | idea |
| 3 | 3 + 11 | Watching a home server from another machine (Uptime Kuma and Beszel, merged) | idea |
| 4 | 13 | Programmed=True and nothing listens | idea |
| 5 | 8 | Moving a Cloudflare tunnel to another machine | idea, no testing needed |
| 6 | 15 | Gateway with no sidecar in front of a sidecar mesh | idea |
| 7 | 16 | Debugging a container that has no `cat` | idea, short |
| Later | 6, 9 | Cloudflare Access for an admin path, Quarkus behind a proxy | idea |
| Later | 4, 5, 7 | Web Push, live-map privacy, Oracle VM follow-up | idea |
| Waiting | 17 | Replacing an API gateway with a one-line rollback | waits for the lab |
| Skipped | 2 | Tunnel as the bottleneck | skipped on purpose |

Decision: rows 3 and 11 become one post, since both cover watching the same server from a
second machine.
