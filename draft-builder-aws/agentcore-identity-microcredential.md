# Securing Agent Identities on AWS: What My Own AgentCore Labs Taught Me

> **AWS Builder Center draft.** Paste this into the Builder Center editor.
> Wherever you see `[📷 UPLOAD IMAGE HERE: ...]`, delete that line and upload
> the named image manually at that position in the editor.
>
> **Publish the original on kiquetal.dev FIRST.** Done: `draft: false`, merged to
> `master`, live URL returned 200 on 22 Dec 2026. Then cross-post here with the canonical link set.
>
> **Title (paste into the editor's Title field):**
> Securing Agent Identities on AWS: What My Own AgentCore Labs Taught Me
>
> **Brief description / summary (paste into the editor's Description field):**
> I prepared for the AWS Securing Agent Identities Demonstrated microcredential by building Amazon Bedrock AgentCore Identity pieces in a test account and breaking them on purpose. These are the findings that surprised me: a tag condition that denies everyone, a role that retags its way in, four ARNs for one call, and what CloudTrail does not show.
>
> **Canonical URL (set this in the editor):**
> https://kiquetal.dev/blog/2026-12-04-agentcore-identity-microcredential
>
> **Suggested tags/topics (add in the editor):**
> `Security`, `Identity and Access Management (IAM)`, `Amazon Bedrock`, `Generative AI`, `Security, Identity, & Compliance`
> (Lead with `Security` / `IAM` for discoverability.)
>
> **Do not add** any wording about the assessment tasks. Keep the "unofficial, not affiliated with AWS" line and the badge link.

---

I earned the free AWS Skill Builder microcredential **AWS Securing Agent Identities Demonstrated**. It is a hands-on lab assessment, not a multiple choice test, so reading the docs was not enough. I prepared by building each piece in a test account, breaking it on purpose and reading the real error text.

My badge: [AWS Securing Agent Identities Demonstrated on Credly](https://www.credly.com/badges/8150175d-3334-4e1f-874f-2160d93137d1/public_url).

This post is about the skills and what my own labs showed me. It does not describe the assessment tasks. This is unofficial and not affiliated with AWS. The service changes often, so check the current AWS docs. My labs ran in `us-east-1` on the CLI versions of one week in late November 2026.

*Originally published on [kiquetal.dev](https://kiquetal.dev/blog/2026-12-04-agentcore-identity-microcredential), with a Spanish version.*

## Why agent identity is different

An agent is not a human with a password and not a plain service with a fixed job. It decides at run time which tools to call, often on behalf of a user. Four questions cover it:

1. **Who is the agent?** A workload identity.
2. **Who may call it?** Inbound authorization.
3. **What may it call?** Outbound authorization.
4. **Who did what?** Detection.

## Three zones and one detection layer

| Zone | Question | What decides it |
|---|---|---|
| **Inbound** | Who may call the agent? | SigV4 with IAM, or a JWT authorizer (signature, issuer, expiry, then your rules: client, audience, scope, custom claim). An optional resource policy sits on top. |
| **Identity** | Who is the agent, and which token does it get? | The workload identity and the workload access token APIs. IAM decides who may fetch a token. |
| **Outbound** | What may the agent get from outside? | The credential provider, the token vault, and the role's IAM policy. |
| **Detect** | Who did what? | CloudWatch metrics, spans, CloudTrail. |

Three rules apply in every zone:

- An explicit Deny always wins.
- The trust policy says who may *become* the role. The permission policy says what the role may *touch*.
- Most calls are checked against **two or more ARNs**, a parent and a child.

## How I studied

Read, build, break on purpose, fix. For each lab I made the call fail in a known way, wrote down the exact error, then fixed it. Error text taught me more than the documentation, because many errors name the exact ARN that is missing.

## Runtime-hosted vs self-hosted

If you host the agent on AgentCore Runtime, some protection comes for free, and you still create or configure a good part of it. If you host it yourself, you add more.

[📷 UPLOAD IMAGE HERE: What Runtime protects, what you still configure, what you add when self-hosted — runtime-vs-you-protections.png]
> File: `public/blog/2026-12-04-agentcore-identity-microcredential/runtime-vs-you-protections.png`
> URL:  https://kiquetal.dev/blog/2026-12-04-agentcore-identity-microcredential/runtime-vs-you-protections.png

The row that matters most: Runtime does **not** limit which credential providers an agent may use. You do that with the role's policy.

### Self-hosted: create the identity before the role can ask for a token

On Runtime, the workload identity is created for you and named after the runtime. When you host the agent yourself (ECS, EKS, Lambda, EC2), nothing exists until you create it, and the order matters:

1. **An admin or a pipeline creates the workload identity and tags it.** The `agentcore` CLI (1.3.0 here) has no workload-identity or tag command, so I used the AWS CLI service `bedrock-agentcore-control`.
2. **An admin or a pipeline creates the role for the compute.** The trust policy lets the compute service assume it. The permission policy allows `GetWorkloadAccessToken` on the directory and on the identity.
3. **The agent assumes its own role and fetches the token.** It needs no keys, because the role is attached to the compute.

The permission policy uses two Allow statements, because the directory has no tags, plus one Deny. Placeholders only:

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

When the agent acts for a user, pass a verified JWT. A user ID is an opaque string that the service cannot verify, so prefer the JWT form and limit who may call the user-ID action. Do not print or store the token.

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

## The tag is the door

Tag-based access is the natural way to say "agents of team red may fetch tokens only for red identities". The condition compares the identity's tag with the caller's. The catch is who may change the tag.

[📷 UPLOAD IMAGE HERE: The tag is the door — role retags the identity to get in, explicit Deny closes it — lab-02-3-tag-door.png]
> File: `public/blog/2026-12-04-agentcore-identity-microcredential/lab-02-3-tag-door.png`
> URL:  https://kiquetal.dev/blog/2026-12-04-agentcore-identity-microcredential/lab-02-3-tag-door.png

In my lab, a role with `TagResource` retagged the identity and let itself in. An explicit Deny on `TagResource` and `UntagResource` closed it. In real work the agent never needs to tag anything. A pipeline or a person sets the tags, and the agent role holds only `GetWorkloadAccessToken` on its own identity.

**Two spellings of the condition.** I verified the global form, `aws:ResourceTag/<key>`, in my own account. It is also the one the Service Authorization Reference lists for these actions. A service-prefixed form, `bedrock-agentcore:ResourceTag/<key>`, was accepted in a hands-on check, but I did **not** test it in my own labs. Test it in your account before you rely on it. In both forms the tag key on each side is yours to choose, and a mismatch between the two sides (`Owner` against `team`) is a quiet way to get an `AccessDenied`.

## Four ARNs for one call

`GetResourceApiKey` reports missing permissions one ARN at a time, in this order: provider, identity, directory, token vault. I added one ARN per step and called again. With all four allowed, my call still failed until I also allowed `secretsmanager:GetSecretValue` on the secret behind the provider. I did not find that on the docs page I read, so treat it as observed, and verify it.

[📷 UPLOAD IMAGE HERE: The four ARNs of GetResourceApiKey in the order IAM reports them, plus the secret read — lab-02-4-four-arns.png]
> File: `public/blog/2026-12-04-agentcore-identity-microcredential/lab-02-4-four-arns.png`
> URL:  https://kiquetal.dev/blog/2026-12-04-agentcore-identity-microcredential/lab-02-4-four-arns.png

The service does not bind an identity to a provider by itself. Only the role's policy decides. Give each agent its own role, scope the provider ARNs, and add an explicit Deny on the sensitive providers.

## What detection really shows

I assumed CloudTrail would show everything. It did not.

- In CloudTrail event history, identity data-plane calls (`GetWorkloadAccessToken*`, `GetResourceApiKey`) appeared as management events, with an `errorCode` when they failed.
- `InvokeAgentRuntime` did not appear in event history.
- EventBridge received identity create and delete events, but not the token calls within 11 minutes.
- Token calls denied by IAM still increment `WorkloadAccessTokenFetchFailures` with `ExceptionType=AccessDeniedException`, so a single alarm covers them.

No alarm exists until you build it. I built two that fired: one for token failures and one for identity changes.

## Limits of my labs

- I did not run a timed dry run before the real attempt.
- Some points need checking in the docs: the secret-read requirement, which JWT type `GetWorkloadAccessTokenForJWT` accepts, and runtime versions and endpoints.
- One account, one region, one week of CLI versions.

## Tips if you prepare

- Practice with timed faults, not only with working setups.
- Read each error for the resource name it gives you. It often tells you the next fix.
- Write the IAM policies from memory, then compare them with the docs.
- Run every lab in a test account and finish with the cleanup checklist.

My study kit, with notes, labs and diagrams, is public: [microcredentials-securing-agents-demonstrated](https://github.com/kiquetal/microcredentials-securing-agents-demonstrated).

---

> Public-safe: no account IDs, access keys or real ARNs appear here. `REGION` and `ACCOUNT` are placeholders. No assessment tasks are described.
>
> Left out on purpose, with the blog as the full source: the CLI commands to create and tag the identity, the Python snippet that fetches the token, and the ASCII diagrams (the editor is unreliable with preformatted art).

---

### Image upload checklist (for the editor)

Upload the **PNG** versions. Each one is also served live on kiquetal.dev, so you can upload the file **or** paste the URL directly in the editor:

1. `runtime-vs-you-protections.png` — in "Runtime-hosted vs self-hosted".
   https://kiquetal.dev/blog/2026-12-04-agentcore-identity-microcredential/runtime-vs-you-protections.png
2. `lab-02-3-tag-door.png` — in "The tag is the door".
   https://kiquetal.dev/blog/2026-12-04-agentcore-identity-microcredential/lab-02-3-tag-door.png
3. `lab-02-4-four-arns.png` — in "Four ARNs for one call".
   https://kiquetal.dev/blog/2026-12-04-agentcore-identity-microcredential/lab-02-4-four-arns.png

The PNG files live in the repo at `public/blog/2026-12-04-agentcore-identity-microcredential/`.
