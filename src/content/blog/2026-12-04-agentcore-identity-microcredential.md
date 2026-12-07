---
title:
  en: 'Securing Agent Identities on AWS: What the Microcredential Labs Taught Me About AgentCore'
  es: 'Asegurando Identidades de Agentes en AWS: Lo Que Me Enseñaron los Labs de la Microcredencial sobre AgentCore'
excerpt:
  en: 'I earned the AWS Securing Agent Identities Demonstrated microcredential. I prepared with my own labs on Amazon Bedrock AgentCore in a test account, breaking things on purpose and reading the real errors. These are the findings that surprised me: a Cognito token with no aud, the tag that is also the door, four ARNs for one call, and what CloudTrail really shows.'
  es: 'Obtuve la microcredencial AWS Securing Agent Identities Demonstrated. Me preparé con mis propios labs en Amazon Bedrock AgentCore en una cuenta de pruebas, rompiendo cosas a propósito y leyendo los errores reales. Estos son los hallazgos que me sorprendieron: un token de Cognito sin aud, la etiqueta que también es la puerta, cuatro ARNs para una sola llamada, y lo que CloudTrail realmente muestra.'
date: 2026-12-04
tags: ['aws', 'agentcore', 'bedrock', 'iam', 'jwt', 'cognito', 'ai-agents', 'security', 'microcredential']
draft: false
updated: 2026-12-07
---

<div class="lang-en">

I earned the free AWS Skill Builder microcredential **AWS Securing Agent
Identities Demonstrated**. It is a hands-on lab assessment, not a multiple
choice test, so reading the docs was not enough. I prepared by building each
piece in a test account, breaking it on purpose and reading the real error
text.

My badge: [AWS Securing Agent Identities Demonstrated on Credly](https://www.credly.com/badges/8150175d-3334-4e1f-874f-2160d93137d1/public_url).

This post is about the skills and what the labs showed me. It does not describe
the assessment tasks. This is unofficial and not affiliated with AWS. The
service changes often, so check the current AWS docs. My labs ran in
`us-east-1` on the CLI versions of one week in late November 2026.

**Contents**

- [Why agent identity is different](#why)
- [Three zones and one detection layer](#zones)
- [How I studied](#how)
- [Runtime-hosted vs self-hosted](#hosted)
- [Findings that surprised me](#findings)
- [The tag is the door](#tag-door)
- [Four ARNs for one call](#four-arns)
- [What detection really shows](#detection)
- [Limits of my labs](#limits)
- [Tips if you prepare](#tips)

<a id="why"></a>

## Why agent identity is different

An agent is not a human with a password and not a plain service with a fixed
job. It decides at run time which tools to call, often on behalf of a user. Four
questions cover it:

1. **Who is the agent?** A workload identity.
2. **Who may call it?** Inbound authorization.
3. **What may it call?** Outbound authorization.
4. **Who did what?** Detection.

<a id="zones"></a>

## Three zones and one detection layer

| Zone | Question | What decides it |
|---|---|---|
| **Inbound** | Who may call the agent? | SigV4 with IAM, or a JWT authorizer (signature, issuer, expiry, then your rules: client, audience, scope, custom claim). An optional resource policy sits on top. |
| **Identity** | Who is the agent, and which token does it get? | The workload identity and the workload access token APIs. IAM decides who may fetch a token. |
| **Outbound** | What may the agent get from outside? | The credential provider, the token vault, and the role's IAM policy. |
| **Detect** | Who did what? | CloudWatch metrics, spans, CloudTrail. |

Three rules apply in every zone: an explicit Deny always wins; the trust policy
says who may *become* the role while the permission policy says what the role
may *touch*; and most calls are checked against **two or more ARNs**, a parent
and a child.

<a id="how"></a>

## How I studied

Read, build, break on purpose, fix. For each lab I made the call fail in a known
way, wrote down the exact error, then fixed it. Error text taught me more than
the documentation, because many errors name the exact ARN that is missing.

<a id="hosted"></a>

## Runtime-hosted vs self-hosted

If you host the agent on AgentCore Runtime, some protection comes for free. You
still create or configure a good part of it. If you host it yourself, you add
more.

![What Runtime protects automatically, what you still create or configure even on Runtime, and what you add when self-hosted, across eight layers. Rows 6 to 8 (outbound credentials, who may invoke, detection) are on you in every case.](/blog/2026-12-04-agentcore-identity-microcredential/runtime-vs-you-protections.png)

The row that matters most: Runtime does **not** limit which credential
providers an agent may use. You do that with the role's policy.

### Self-hosted: create the workload identity first

On Runtime, the workload identity is created for you and named after the
runtime. When you host the agent yourself (ECS, EKS, Lambda, EC2), nothing
exists until you create it, and the order matters. The role cannot ask for a
token for an identity that is not there yet.

```
 1. ADMIN / PIPELINE            2. ADMIN / PIPELINE            3. THE AGENT (runtime)
 create the identity            create the role                fetch and use the token

 create-workload-identity       trust:  who may BECOME it      assumes its own role
   --name my-agent              (ecs-tasks, lambda, ...)       (attached to the compute)
   --tags Team=red              perms:  GetWorkloadAccessToken      |
        |                       on directory + identity             v
        v                       role tag  Team=red             GetWorkloadAccessToken
 workload-identity/my-agent          |                         (my-agent)
 (tag Team=red)  <-------------------+--- IAM checks both ARNs      |
                                                                    v
                                                         workloadAccessToken
                                                         -> GetResourceApiKey ...
```

**Step 1, create the identity and tag it (admin or pipeline, not the agent).**
The `agentcore` CLI (1.3.0 here) manages projects and credential providers but
has no workload-identity or tag command, so I used the AWS CLI service
`bedrock-agentcore-control`:

```bash
REGION=us-east-1

# create the identity with its first tags, and keep the ARN
ARN=$(aws bedrock-agentcore-control create-workload-identity \
  --name my-agent \
  --tags Project=demo,Team=red \
  --region $REGION \
  --query workloadIdentityArn --output text)

# tag it (or change a tag) later, only from an admin identity
aws bedrock-agentcore-control tag-resource \
  --resource-arn "$ARN" \
  --tags Team=blue \
  --region $REGION
```

**Step 2, create the role for the compute.** The trust policy says who may
become the role. The permission policy says what the role may touch. These are
two separate policies. The permissions use two statements, because the
directory has no tags:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "Directory",
      "Effect": "Allow",
      "Action": "bedrock-agentcore:GetWorkloadAccessToken",
      "Resource": "arn:aws:bedrock-agentcore:REGION:ACCOUNT:workload-identity-directory/default"
    },
    {
      "Sid": "OwnIdentityByTag",
      "Effect": "Allow",
      "Action": "bedrock-agentcore:GetWorkloadAccessToken",
      "Resource": "arn:aws:bedrock-agentcore:REGION:ACCOUNT:workload-identity-directory/default/workload-identity/*",
      "Condition": {
        "StringEquals": { "aws:ResourceTag/Team": "${aws:PrincipalTag/Team}" }
      }
    },
    {
      "Sid": "NobodyRetags",
      "Effect": "Deny",
      "Action": ["bedrock-agentcore:TagResource", "bedrock-agentcore:UntagResource"],
      "Resource": "*"
    }
  ]
}
```

**Step 3, fetch the token from the agent code.** The code runs with the role
attached to the compute, so it needs no keys:

```python
from bedrock_agentcore.services.identity import IdentityClient

client = IdentityClient("us-east-1")

# agent acting on its own
token = client.get_workload_access_token(workload_name="my-agent")

# agent acting for a user, with a verified JWT (recommended)
token = client.get_workload_access_token(workload_name="my-agent", user_token=jwt)
```

Do not print or store the token. The CLI equivalents I ran were
`aws bedrock-agentcore get-workload-access-token --workload-name NAME` and
`get-workload-access-token-for-user-id --workload-name NAME --user-id ID`. A
user ID is an opaque string that the service cannot verify, so prefer the JWT
form and limit who may call the user-ID action.

<a id="findings"></a>

## Findings that surprised me

All of these were observed in my test account.

| # | Finding |
|---|---|
| 1 | A Cognito **access token has `client_id` and no `aud`**, so `allowedAudience` can never match it. Use `allowedClients`. |
| 2 | Auth errors are not all 401. A missing token, a bad signature or a claim mismatch is 401. A token that cannot be parsed, or an empty `Bearer `, is 403. |
| 3 | `GetWorkloadAccessToken` is authorized against **two ARNs**: the directory and the identity. A tag condition on a combined statement denies everyone, because the directory has no tags. Split it into two statements. |
| 4 | Runtime-managed identities cannot fetch tokens directly ("linked to a service"). Identities you create can. |
| 5 | `InvokeAgentRuntime` is authorized against the runtime ARN and `runtime-endpoint/DEFAULT`. A resource policy statement allows exactly **one** resource ARN. |
| 6 | A custom claim on `cognito:groups` works, but you need a **new token** after joining the group. |
| 7 | A bearer token sent to a SigV4 runtime, or a SigV4 call sent to a JWT runtime, gets `403 Authorization method mismatch`. IAM is checked first. |
| 8 | Switching a runtime's authorizer type in place works, but an attached resource policy blocks it, and the `Authorization` header allowlist is JWT-only. |

<a id="tag-door"></a>

## The tag is the door

Tag-based access is the natural way to say "agents of team red may fetch tokens
only for red identities". The condition compares the identity's tag with the
caller's. The catch is who may change the tag.

![The tag is the door. Role A cannot get a token for a blue identity. Once role A is allowed TagResource it retags the identity to red and gets in. An explicit Deny on TagResource and UntagResource closes the door, and the tag stays blue.](/blog/2026-12-04-agentcore-identity-microcredential/lab-02-3-tag-door.png)

In my lab, a role with `TagResource` retagged the identity and let itself in. An
explicit Deny on `TagResource` and `UntagResource` closed it. In real work the
agent never needs to tag anything. A pipeline or a person sets the tags, and the
agent role holds only `GetWorkloadAccessToken` on its own identity.

### Two spellings of the tag condition

The condition compares a tag on the resource with a tag on the caller. I met
two spellings of the resource side:

```
 resource (workload identity)          caller (IAM role)
 tag  Owner = blue                     tag  team = blue
        |                                     |
        v                                     v
 "bedrock-agentcore:ResourceTag/Owner"  ==  "${aws:PrincipalTag/team}"
        ^
        |  service-prefixed form, accepted in a hands-on check
        |
 "aws:ResourceTag/Owner"                ==  "${aws:PrincipalTag/team}"
        ^
        |  global form, the one in the Service Authorization Reference,
        |  and the one I verified in my own Lab 2
```

```json
"Condition": {
  "StringEquals": {
    "bedrock-agentcore:ResourceTag/Owner": "${aws:PrincipalTag/team}"
  }
}
```

I verified the global form (`aws:ResourceTag`) in my own account. I used the
service-prefixed form in a hands-on check and it was accepted, but I did **not**
test it in my own labs, and the Service Authorization Reference I read lists
only `aws:ResourceTag/${TagKey}` for these actions. Test it in your account
before you rely on it. In both forms the tag key on each side is yours to
choose, and a mismatch between the two sides (`Owner` against `team`) is a quiet
way to get an `AccessDenied`.

<a id="four-arns"></a>

## Four ARNs for one call

`GetResourceApiKey` reports missing permissions one ARN at a time, in this
order: provider, identity, directory, token vault. I added one ARN per step and
called again. With all four allowed, my call still failed until I also allowed
`secretsmanager:GetSecretValue` on the secret behind the provider. I did not
find that on the docs page I read, so treat it as observed, and verify it.

![The four ARNs of GetResourceApiKey in the order IAM reports them, the fifth requirement observed in my account (reading the provider's secret), and the explicit Deny guardrail for sensitive providers.](/blog/2026-12-04-agentcore-identity-microcredential/lab-02-4-four-arns.png)

Also: the service does not bind an identity to a provider by itself. Only the
role's policy decides. Give each agent its own role, scope the provider ARNs,
and add an explicit Deny on the sensitive providers.

<a id="detection"></a>

## What detection really shows

I assumed CloudTrail would show everything. It did not.

- In CloudTrail event history, identity data-plane calls
  (`GetWorkloadAccessToken*`, `GetResourceApiKey`) appeared as management
  events, with an `errorCode` when they failed.
- `InvokeAgentRuntime` did not appear in event history.
- EventBridge received identity create and delete events, but not the token
  calls within 11 minutes.
- Token calls denied by IAM still increment `WorkloadAccessTokenFetchFailures`
  with `ExceptionType=AccessDeniedException`, so a single alarm covers them.

No alarm exists until you build it. I built two that fired: one for token
failures and one for identity changes.

<a id="limits"></a>

## Limits of my labs

- I did not run a timed dry run before the real attempt.
- Some points are marked "verify in docs": the secret-read requirement, which
  JWT type `GetWorkloadAccessTokenForJWT` accepts, and runtime versions and
  endpoints.
- One account, one region, one week of CLI versions.

<a id="tips"></a>

## Tips if you prepare

- Practice with timed faults, not only with working setups.
- Read each error for the resource name it gives you. It often tells you the
  next fix.
- Write the IAM policies from memory, then compare them with the docs.
- Run every lab in a test account and finish with the cleanup checklist.

My study kit, with notes, labs and diagrams, is public: [microcredentials-securing-agents-demonstrated](https://github.com/kiquetal/microcredentials-securing-agents-demonstrated).

</div>

<div class="lang-es hidden">

Obtuve la microcredencial gratuita de AWS Skill Builder **AWS Securing Agent
Identities Demonstrated**. Es una evaluación práctica en laboratorio, no de
opción múltiple, así que leer la documentación no bastaba. Me preparé
construyendo cada pieza en una cuenta de pruebas, rompiéndola a propósito y
leyendo el texto real de los errores.

Mi insignia: [AWS Securing Agent Identities Demonstrated en Credly](https://www.credly.com/badges/8150175d-3334-4e1f-874f-2160d93137d1/public_url).

Este post trata de las habilidades y de lo que me mostraron los labs. No
describe las tareas de la evaluación. Es no oficial y no está afiliado a AWS.
El servicio cambia seguido, así que revisa la documentación actual de AWS. Mis
labs corrieron en `us-east-1` con las versiones del CLI de una semana de
finales de noviembre de 2026.

**Contenido**

- [Por qué la identidad de un agente es distinta](#por-que)
- [Tres zonas y una capa de detección](#zonas)
- [Cómo estudié](#como)
- [Hospedado en Runtime vs autohospedado](#hospedado)
- [Hallazgos que me sorprendieron](#hallazgos)
- [La etiqueta es la puerta](#etiqueta-puerta)
- [Cuatro ARNs para una sola llamada](#cuatro-arns)
- [Qué muestra realmente la detección](#deteccion)
- [Límites de mis labs](#limites)
- [Consejos si te preparas](#consejos)

<a id="por-que"></a>

## Por qué la identidad de un agente es distinta

Un agente no es un humano con contraseña ni un servicio común con una tarea
fija. Decide en tiempo de ejecución qué herramientas llamar, muchas veces en
nombre de un usuario. Cuatro preguntas lo cubren:

1. **¿Quién es el agente?** Una identidad de workload.
2. **¿Quién puede llamarlo?** Autorización de entrada (inbound).
3. **¿Qué puede llamar él?** Autorización de salida (outbound).
4. **¿Quién hizo qué?** Detección.

<a id="zonas"></a>

## Tres zonas y una capa de detección

| Zona | Pregunta | Qué lo decide |
|---|---|---|
| **Inbound** | ¿Quién puede llamar al agente? | SigV4 con IAM, o un authorizer JWT (firma, issuer, expiración, y luego tus reglas: client, audience, scope, claim personalizado). Una resource policy opcional va encima. |
| **Identity** | ¿Quién es el agente y qué token recibe? | La identidad de workload y las APIs de workload access token. IAM decide quién puede obtener un token. |
| **Outbound** | ¿Qué puede obtener el agente de afuera? | El credential provider, el token vault y la política IAM del rol. |
| **Detect** | ¿Quién hizo qué? | Métricas de CloudWatch, spans, CloudTrail. |

Tres reglas aplican en todas las zonas: un Deny explícito siempre gana; la
trust policy dice quién puede *convertirse* en el rol y la permission policy
dice qué puede *tocar* el rol; y la mayoría de las llamadas se verifican contra
**dos o más ARNs**, un padre y un hijo.

<a id="como"></a>

## Cómo estudié

Leer, construir, romper a propósito, arreglar. En cada lab hice fallar la
llamada de una forma conocida, anoté el error exacto y luego lo arreglé. El
texto de los errores me enseñó más que la documentación, porque muchos errores
nombran el ARN exacto que falta.

<a id="hospedado"></a>

## Hospedado en Runtime vs autohospedado

Si hospedas el agente en AgentCore Runtime, parte de la protección viene gratis.
Aun así, creas o configuras una buena parte. Si lo hospedas tú, agregas más.

![Qué protege Runtime automáticamente, qué creas o configuras todavía incluso en Runtime, y qué agregas cuando es autohospedado, en ocho capas. Las filas 6 a 8 (credenciales de salida, quién puede invocar, detección) son tuyas en todos los casos.](/blog/2026-12-04-agentcore-identity-microcredential/runtime-vs-you-protections.png)

La fila que más importa: Runtime **no** limita qué credential providers puede
usar un agente. Eso lo haces con la política del rol.

### Autohospedado: crea primero la workload identity

En Runtime, la workload identity se crea por ti y lleva el nombre del runtime.
Cuando hospedas el agente tú mismo (ECS, EKS, Lambda, EC2), no existe nada hasta
que la creas, y el orden importa. El rol no puede pedir un token para una
identidad que todavía no está.

```
 1. ADMIN / PIPELINE            2. ADMIN / PIPELINE            3. EL AGENTE (ejecución)
 crear la identidad             crear el rol                   obtener y usar el token

 create-workload-identity       trust:  quién puede SER el rol asume su propio rol
   --name my-agent              (ecs-tasks, lambda, ...)       (adjunto al cómputo)
   --tags Team=red              perms:  GetWorkloadAccessToken      |
        |                       sobre directory + identity          v
        v                       tag del rol  Team=red          GetWorkloadAccessToken
 workload-identity/my-agent          |                         (my-agent)
 (tag Team=red)  <-------------------+--- IAM revisa ambos ARNs     |
                                                                    v
                                                         workloadAccessToken
                                                         -> GetResourceApiKey ...
```

**Paso 1, crea la identidad y etiquétala (admin o pipeline, no el agente).**
El CLI `agentcore` (1.3.0 aquí) maneja proyectos y credential providers pero no
tiene un comando de workload identity ni de tags, así que usé el servicio del
AWS CLI `bedrock-agentcore-control`:

```bash
REGION=us-east-1

# crea la identidad con sus primeros tags y guarda el ARN
ARN=$(aws bedrock-agentcore-control create-workload-identity \
  --name my-agent \
  --tags Project=demo,Team=red \
  --region $REGION \
  --query workloadIdentityArn --output text)

# etiquétala (o cambia un tag) después, solo desde una identidad admin
aws bedrock-agentcore-control tag-resource \
  --resource-arn "$ARN" \
  --tags Team=blue \
  --region $REGION
```

**Paso 2, crea el rol para el cómputo.** La trust policy dice quién puede
convertirse en el rol. La permission policy dice qué puede tocar el rol. Son dos
políticas separadas. Los permisos usan dos statements, porque el directory no
tiene tags:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "Directory",
      "Effect": "Allow",
      "Action": "bedrock-agentcore:GetWorkloadAccessToken",
      "Resource": "arn:aws:bedrock-agentcore:REGION:ACCOUNT:workload-identity-directory/default"
    },
    {
      "Sid": "OwnIdentityByTag",
      "Effect": "Allow",
      "Action": "bedrock-agentcore:GetWorkloadAccessToken",
      "Resource": "arn:aws:bedrock-agentcore:REGION:ACCOUNT:workload-identity-directory/default/workload-identity/*",
      "Condition": {
        "StringEquals": { "aws:ResourceTag/Team": "${aws:PrincipalTag/Team}" }
      }
    },
    {
      "Sid": "NobodyRetags",
      "Effect": "Deny",
      "Action": ["bedrock-agentcore:TagResource", "bedrock-agentcore:UntagResource"],
      "Resource": "*"
    }
  ]
}
```

**Paso 3, obtén el token desde el código del agente.** El código corre con el
rol adjunto al cómputo, así que no necesita claves:

```python
from bedrock_agentcore.services.identity import IdentityClient

client = IdentityClient("us-east-1")

# el agente actuando por sí mismo
token = client.get_workload_access_token(workload_name="my-agent")

# el agente actuando por un usuario, con un JWT verificado (recomendado)
token = client.get_workload_access_token(workload_name="my-agent", user_token=jwt)
```

No imprimas ni guardes el token. Los equivalentes en CLI que ejecuté fueron
`aws bedrock-agentcore get-workload-access-token --workload-name NAME` y
`get-workload-access-token-for-user-id --workload-name NAME --user-id ID`. Un
user ID es una cadena opaca que el servicio no puede verificar, así que prefiere
la forma con JWT y limita quién puede llamar a la acción de user ID.

<a id="hallazgos"></a>

## Hallazgos que me sorprendieron

Todos se observaron en mi cuenta de pruebas.

| # | Hallazgo |
|---|---|
| 1 | Un **access token de Cognito tiene `client_id` y no tiene `aud`**, así que `allowedAudience` nunca coincide. Usa `allowedClients`. |
| 2 | Los errores de autenticación no son todos 401. Un token ausente, una firma inválida o una discrepancia de claims es 401. Un token que no se puede parsear, o un `Bearer ` vacío, es 403. |
| 3 | `GetWorkloadAccessToken` se autoriza contra **dos ARNs**: el directory y la identity. Una condición de tag en un statement combinado niega a todos, porque el directory no tiene tags. Sepáralo en dos statements. |
| 4 | Las identidades administradas por Runtime no pueden obtener tokens directamente ("linked to a service"). Las que creas tú sí. |
| 5 | `InvokeAgentRuntime` se autoriza contra el ARN del runtime y `runtime-endpoint/DEFAULT`. Un statement de resource policy permite exactamente **un** ARN de recurso. |
| 6 | Un claim personalizado sobre `cognito:groups` funciona, pero necesitas un **token nuevo** después de unirte al grupo. |
| 7 | Un bearer token enviado a un runtime SigV4, o una llamada SigV4 enviada a un runtime JWT, recibe `403 Authorization method mismatch`. IAM se verifica primero. |
| 8 | Cambiar el tipo de authorizer de un runtime en el lugar funciona, pero una resource policy adjunta lo bloquea, y la allowlist del header `Authorization` es solo para JWT. |

<a id="etiqueta-puerta"></a>

## La etiqueta es la puerta

El acceso basado en tags es la forma natural de decir "los agentes del equipo
rojo solo pueden obtener tokens de identidades rojas". La condición compara el
tag de la identidad con el del llamador. La trampa es quién puede cambiar el
tag.

![La etiqueta es la puerta. El rol A no puede obtener un token de una identidad azul. Cuando se le permite TagResource al rol A, cambia el tag a rojo y entra. Un Deny explícito sobre TagResource y UntagResource cierra la puerta, y el tag sigue azul.](/blog/2026-12-04-agentcore-identity-microcredential/lab-02-3-tag-door.png)

En mi lab, un rol con `TagResource` cambió el tag de la identidad y se dejó
entrar solo. Un Deny explícito sobre `TagResource` y `UntagResource` lo cerró.
En el trabajo real el agente nunca necesita etiquetar nada. Un pipeline o una
persona define los tags, y el rol del agente solo tiene `GetWorkloadAccessToken`
sobre su propia identidad.

### Dos formas de escribir la condición de tag

La condición compara un tag del recurso con un tag del llamador. Me encontré
dos formas de escribir el lado del recurso:

```
 recurso (workload identity)           llamador (rol IAM)
 tag  Owner = blue                     tag  team = blue
        |                                     |
        v                                     v
 "bedrock-agentcore:ResourceTag/Owner"  ==  "${aws:PrincipalTag/team}"
        ^
        |  forma con prefijo del servicio, aceptada en una prueba práctica
        |
 "aws:ResourceTag/Owner"                ==  "${aws:PrincipalTag/team}"
        ^
        |  forma global, la de la Service Authorization Reference,
        |  y la que verifiqué en mi propio Lab 2
```

```json
"Condition": {
  "StringEquals": {
    "bedrock-agentcore:ResourceTag/Owner": "${aws:PrincipalTag/team}"
  }
}
```

Verifiqué la forma global (`aws:ResourceTag`) en mi propia cuenta. Usé la forma
con prefijo del servicio en una prueba práctica y fue aceptada, pero **no** la
probé en mis propios labs, y la Service Authorization Reference que leí lista
solo `aws:ResourceTag/${TagKey}` para estas acciones. Pruébala en tu cuenta
antes de depender de ella. En ambas formas la clave del tag de cada lado la
eliges tú, y una diferencia entre los dos lados (`Owner` contra `team`) es una
forma silenciosa de obtener un `AccessDenied`.

<a id="cuatro-arns"></a>

## Cuatro ARNs para una sola llamada

`GetResourceApiKey` informa los permisos faltantes de un ARN a la vez, en este
orden: provider, identity, directory, token vault. Agregué un ARN por paso y
volví a llamar. Con los cuatro permitidos, mi llamada todavía fallaba hasta que
también permití `secretsmanager:GetSecretValue` sobre el secreto detrás del
provider. No lo encontré en la página de documentación que leí, así que
considéralo observado, y verifícalo.

![Los cuatro ARNs de GetResourceApiKey en el orden en que IAM los informa, el quinto requisito observado en mi cuenta (leer el secreto del provider), y el Deny explícito como barrera para providers sensibles.](/blog/2026-12-04-agentcore-identity-microcredential/lab-02-4-four-arns.png)

Además: el servicio no vincula una identidad a un provider por sí solo. Solo
decide la política del rol. Dale a cada agente su propio rol, limita los ARNs de
provider y agrega un Deny explícito sobre los providers sensibles.

<a id="deteccion"></a>

## Qué muestra realmente la detección

Asumí que CloudTrail mostraría todo. No fue así.

- En el historial de eventos de CloudTrail, las llamadas del data plane de
  identidad (`GetWorkloadAccessToken*`, `GetResourceApiKey`) aparecieron como
  eventos de administración, con un `errorCode` cuando fallaron.
- `InvokeAgentRuntime` no apareció en el historial de eventos.
- EventBridge recibió los eventos de creación y borrado de identidades, pero no
  las llamadas de token dentro de 11 minutos.
- Las llamadas de token denegadas por IAM igual incrementan
  `WorkloadAccessTokenFetchFailures` con `ExceptionType=AccessDeniedException`,
  así que una sola alarma las cubre.

No existe ninguna alarma hasta que la construyes. Construí dos que se
dispararon: una para fallas de token y otra para cambios de identidad.

<a id="limites"></a>

## Límites de mis labs

- No hice un simulacro cronometrado antes del intento real.
- Algunos puntos están marcados "verify in docs": el requisito de leer el
  secreto, qué tipo de JWT acepta `GetWorkloadAccessTokenForJWT`, y las
  versiones y endpoints de runtime.
- Una cuenta, una región, las versiones del CLI de una semana.

<a id="consejos"></a>

## Consejos si te preparas

- Practica con fallas cronometradas, no solo con configuraciones que funcionan.
- Lee cada error buscando el nombre del recurso que te da. Muchas veces te dice
  la siguiente corrección.
- Escribe las políticas IAM de memoria y luego compáralas con la documentación.
- Corre cada lab en una cuenta de pruebas y termina con la checklist de
  limpieza.

Mi kit de estudio, con notas, labs y diagramas, es público: [microcredentials-securing-agents-demonstrated](https://github.com/kiquetal/microcredentials-securing-agents-demonstrated).

</div>
