# LinkedIn Post: Securing Agent Identities on AWS (AgentCore microcredential, what the labs taught me)

> 📷 **Image to upload**: `assets/2026-12-04-agentcore-identity-tag-door.png`
> ("the tag is the door": a role that may TagResource retags the identity and lets itself in; an explicit Deny on TagResource/UntagResource closes it). It is an English-text draw.io export. Use the same image on the ES post, or remake it first.

> ⚠️ **LinkedIn formatting rule**: LinkedIn does NOT support Markdown and collapses single line breaks. Everything below the "READY TO POST" marker uses a BLANK LINE between every block and `▸` as manual bullets. Copy it verbatim, keep the blank lines, do not re-wrap.

> ⛔ **Before posting**
> ▸ The blog post is still `draft: true` on branch `blog/agentcore-identity-microcredential`. The link 404s until it is merged to `master` and deployed.
> ▸ Do not add assessment tasks or wording. Talk about skills and your own labs.
> ▸ Credly badge link is in both posts. Also add the credential to your LinkedIn profile (Licenses & certifications) with the same URL.
> ▸ Unofficial, not affiliated with AWS.

> 📣 **Amplification**: full bilingual write-up at https://kiquetal.dev/blog/2026-12-04-agentcore-identity-microcredential. Post on LinkedIn AND cross-post to the AWS Builder Center with the blog as canonical source.

---
## ✅ READY TO POST — English (copy verbatim, keep blank lines)

I earned the AWS "Securing Agent Identities Demonstrated" microcredential. It is a hands-on lab, not multiple choice, so I prepared by breaking things on purpose in my own AWS account and reading the real errors. 🧵

Here is what surprised me about identity for AI agents on Amazon Bedrock AgentCore. 👇

▸ A Cognito ACCESS token has client_id and no aud. So allowedAudience can never match it. Use allowedClients.

▸ Auth errors are not all 401. A bad signature or claim mismatch is 401. A token that cannot be parsed is 403.

▸ GetWorkloadAccessToken is checked against TWO ARNs: the directory and the identity. A tag condition on a combined statement denies everyone, because the directory has no tags. Split it into two statements.

▸ GetResourceApiKey names the missing ARNs one at a time: provider, identity, directory, vault. Even with all four allowed, mine needed secretsmanager:GetSecretValue on the provider's secret.

The one I would put on a wall:

▸ THE TAG IS THE DOOR. Tag-based access says "team red agents get tokens only for red identities". But a role that is allowed TagResource can retag the identity and let itself in. An explicit Deny on TagResource and UntagResource closes it. The agent never needs to tag anything. A pipeline or a person does.

And on detection:

▸ Identity data-plane calls showed up in CloudTrail event history as management events. InvokeAgentRuntime did not.

▸ IAM-denied token calls still raise WorkloadAccessTokenFetchFailures, so one alarm covers them.

If you host the agent yourself instead of on Runtime, nothing is created for you: create the workload identity first, tag it, then give the compute role access. The post has the commands and policies.

Limits, honestly: one account, one region (us-east-1), one week of CLI versions, and I did not do a timed dry run first. AWS changes this service often, so check the current docs.

My badge: https://www.credly.com/badges/8150175d-3334-4e1f-874f-2160d93137d1/public_url

Full write-up with diagrams, the CLI commands and policy examples:

👉 https://kiquetal.dev/blog/2026-12-04-agentcore-identity-microcredential

#AWS #BedrockAgentCore #AIAgents #IAM #CloudSecurity #DevSecOps #AWSCertification #InfoSec

---
## ✅ READY TO POST — Español (copiar tal cual, mantener líneas en blanco)

Obtuve la microcredencial de AWS "Securing Agent Identities Demonstrated". Es un laboratorio práctico, no de opción múltiple, así que me preparé rompiendo cosas a propósito en mi propia cuenta de AWS y leyendo los errores reales. 🧵

Esto es lo que me sorprendió de la identidad de agentes de IA en Amazon Bedrock AgentCore. 👇

▸ Un ACCESS token de Cognito tiene client_id y no tiene aud. Entonces allowedAudience nunca puede coincidir. Usá allowedClients.

▸ Los errores de autenticación no son todos 401. Una firma inválida o un claim que no coincide es 401. Un token que no se puede parsear es 403.

▸ GetWorkloadAccessToken se verifica contra DOS ARNs: el directory y la identity. Una condición de tag en un statement combinado le niega el acceso a todos, porque el directory no tiene tags. Separalo en dos statements.

▸ GetResourceApiKey nombra los ARNs que faltan de a uno: provider, identity, directory, vault. Aun con los cuatro permitidos, el mío necesitó secretsmanager:GetSecretValue sobre el secreto del provider.

El que pondría en la pared:

▸ LA ETIQUETA ES LA PUERTA. El acceso por tags dice "los agentes del equipo rojo solo obtienen tokens de identidades rojas". Pero un rol con permiso TagResource puede cambiar el tag de la identidad y dejarse entrar solo. Un Deny explícito sobre TagResource y UntagResource lo cierra. El agente nunca necesita etiquetar nada. Lo hace un pipeline o una persona.

Y en detección:

▸ Las llamadas del data plane de identidad aparecieron en el historial de CloudTrail como eventos de administración. InvokeAgentRuntime no.

▸ Las llamadas de token denegadas por IAM igual suben WorkloadAccessTokenFetchFailures, así que una sola alarma las cubre.

Si hospedás el agente vos en lugar de usar Runtime, no se crea nada por vos: creá primero la workload identity, etiquetala y recién después dale acceso al rol del cómputo. El post tiene los comandos y las políticas.

Límites, con honestidad: una cuenta, una región (us-east-1), las versiones del CLI de una semana, y no hice un simulacro cronometrado antes. AWS cambia este servicio seguido, así que revisá la documentación actual.

Mi insignia: https://www.credly.com/badges/8150175d-3334-4e1f-874f-2160d93137d1/public_url

Artículo completo con diagramas, los comandos del CLI y ejemplos de políticas:

👉 https://kiquetal.dev/blog/2026-12-04-agentcore-identity-microcredential

#AWS #BedrockAgentCore #AIAgents #IAM #CloudSecurity #DevSecOps #AWSCertification #InfoSec

---
## 🔎 Fact-check (2026-12-06)

▸ **Cognito access token has client_id, no aud; errors 401 vs 403; two-ARN check; four ARNs plus GetSecretValue; CloudTrail and metric behavior** — observed in my own test-account labs (Labs 1 to 4, 2026-11-28 to 2026-12-03). Source: `blog-notes.md` findings 1, 2, 3, 6, 11, 12 in the study repo. Not independently re-verified today.

▸ **GetSecretValue requirement** — observed, not on the docs page I read. Marked "verify in docs" in the study repo.

▸ **aws:ResourceTag supported on GetWorkloadAccessToken** — confirmed in Lab 2 and listed in the AWS Service Authorization Reference for AgentCore (`aws:ResourceTag/${TagKey}` on `workload-identity` and `workload-identity-directory`).

▸ **Not in this post on purpose**: the service-prefixed key `bedrock-agentcore:ResourceTag/...`. It is in the blog but I did not test it in my labs and the reference does not list it. Keep it out of the LinkedIn text until tested.

▸ **Not claimed**: assessment format, duration or tasks.
