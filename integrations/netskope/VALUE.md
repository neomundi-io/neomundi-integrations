# Business value and ROI

## 1. Who this is for

A security team already running Netskope's SSE/CASB platform who wants
a Shadow AI cross-check against an independently configured policy,
with real byte-volume visibility per AI vendor at the per-event level
— without this connector itself ever calling Netskope's API.

## 2. What the technology keeps, and what NeoMundi adds

**Netskope keeps** its own cloud-app visibility pipeline, traffic
inspection and classification — nothing about Netskope's own
configuration is touched by this connector.

**NeoMundi adds** an independently configured policy, applied to
Netskope's own general events — flagging every observed access to a
known AI vendor that the policy does not authorize. On top of that,
this connector surfaces real byte volume (`total_bytes`) per vendor at
the per-event level — `defender-cloud-apps` has byte volume too, but
only as a whole-reporting-period aggregate; this connector can tie
byte volume to a specific event, user and device.

**This is a complement, not a replacement** for Netskope's own
dashboard and policy enforcement.

## 3. The situations where this pays for itself

### A. A per-event byte-volume signal no aggregate report can give

`total_bytes` per event, summed into `VendorSummary.total_bytes`, is a
real magnitude signal tied to a specific user, device and moment —
something `defender-cloud-apps`'s whole-period aggregate cannot offer,
since it reports one summed number per app per window, never per
event.

### B. Two independent device/user counts

`distinct_users` and `distinct_devices` answer different questions —
one person using several enrolled devices, or several people sharing
one device, show up distinctly — a real signal this schema's per-event
granularity makes possible.

### C. A documented input to a Shadow AI governance program, scoped precisely and marked 🟡

🟡 This connector answers what Netskope's own general event metadata
(never content, never Netskope's own unconfirmed AI-specific
classification) can show, cross-checked against your policy. See
[LIMITATIONS.md](LIMITATIONS.md) for what it does not establish.

## 4. Cost, honestly

| Item | Amount |
|---|---|
| Running this connector | €0 — never calls the NeoMundi API or Netskope's own REST API |
| Getting the events export | A Netskope tenant with the Events/Alerts REST API v2 enabled — not independently verified against Netskope's own pricing |
| This package | free, Apache-2.0 |

## 5. What would make this more valuable

- Costing a real Netskope test tenant and qualification against a live
  export (E2) — not attempted here.
- Independently confirming Netskope's own AI-API Security / SkopeAI
  field shape against a primary source, to evaluate whether it is
  worth building against once it stabilizes — not attempted here, see
  [LIMITATIONS.md](LIMITATIONS.md) #3.
- Independently confirming `ccl`'s full enumerated value set, to
  evaluate whether a cross-check similar to
  `defender-cloud-apps`'s `disagrees_with_defender` is possible — not
  attempted here, see [LIMITATIONS.md](LIMITATIONS.md) #2.
