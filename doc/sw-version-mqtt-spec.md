# `sw_version` — MQTT interface specification

- **status:** stable — safe to build a client against
- **updated:** 2026-08-06
- **payload schema:** 2 — the body is `status.json`, owned by `avilon_sw_version_db`
- **implemented by:** `sw_version_publish.py` + `service/sw_version.service` (this repo)
- **merge request:** [rb5_fmu!25](https://gitlab.com/avilon/avilon_software_team/rb5_fmu/-/merge_requests/25)

**For the app team, implementing the client side.**

The drone side is implemented and runtime-verified against a real TLS broker on a development
host — 38 unit tests plus 13 end-to-end covering the handshake, subscription, both brokers
answering independently, and the reply not crossing brokers. Request, reply, envelope and body
are all exactly as specified below. **Not yet deployed to an aircraft**, and the production
brokers' auth and certificate trust are unproven, so expect first live integration to be where
those surface.

---

## 1. What this is

The drone knows which software it is running — every module, its exact commit, whether the working
tree was modified, and whether that matches a released set someone approved. This interface hands
that answer to the app.

**Request/reply.** The app asks; the drone replies once. There is no periodic broadcast and
**nothing is retained** — if the app wants a current answer it asks for one. A drone that is off
returns nothing at all rather than leaving a stale verdict on the broker.

Division of labour: the drone observes and judges, the app renders. The app is **not** expected to
compare commits or compute a verdict — `ready` is already the answer.

## 2. Transport

Same broker, credentials and TLS as every other topic the app already uses. No new connection, no
new auth.

| | |
|---|---|
| **request topic** | `Security/mqtt_server/<droneSerial>/avilink/fmu_cmd/sw_version` |
| **reply topic** | `Security/<droneSerial>/mqtt_server/avilink/fmu_cmd/sw_version` |
| **QoS** | 1 both ways |
| **retain** | **false** both ways |
| **payload** | UTF-8 JSON |
| **size** | ~400 B for 4 modules, ~1 KB for 10. No chunking. |

`<droneSerial>` is the same identifier used on every other topic — the MQTT username
(`avicon` + `displayserial36`).

> **The segment swap is the only difference between the two topics**, and it is what marks
> direction: `Security/mqtt_server/<id>/…` is app → drone, `Security/<id>/mqtt_server/…` is
> drone → app. The sub-path `avilink/fmu_cmd/sw_version` is identical on both. Subscribing to the
> topic you publish on is the most likely integration mistake here — you would hear your own
> requests and never a reply.
>
> This is exactly the convention `vio_mission.py` already uses for every one of its
> request/reply pairs (`vio_mission_select`, `vio_mission_upload`, `rtab_map`, `fmc_cmd`,
> `indoor_basemap`), so the app's existing `fmu_cmd` response handling applies unchanged. Note it
> is **not** under `data/telemetry/`, where `corridor_correction` and `waypoint_status` live —
> that namespace is for unsolicited broadcasts, and this is an answer to a question.

## 3. Request

```json
{ "pkg_type": "cmd", "pkg_id": "sw_version" }
```

Publish to the request topic. That is the whole request — there are no parameters, and no way to
ask for a subset.

The drone is deliberately liberal about what it accepts: an empty payload, or any JSON without an
explicit non-`cmd` `pkg_type`, is treated as a valid request. This is so `mosquitto_pub -m ''`
works for debugging. **Send the well-formed object above anyway** — the leniency is a debugging
affordance, not part of the contract.

A payload with `"pkg_type": "res"` is ignored, so the reply can never trigger another reply.

## 4. Reply envelope

The same five-key envelope used across this namespace — `pkg_type`/`pkg_id`/`timestamp`/`ack` as in
every `vio_mission.py` response, with the payload under `data` as in `corridor_correction` and
`waypoint_status`:

```json
{
  "pkg_type": "res",
  "pkg_id": "sw_version",
  "timestamp": 1785916129.159,
  "ack": 0,
  "data": { }
}
```

| field | type | notes |
|---|---|---|
| `pkg_type` | string | always `"res"` — this is an answer, not a broadcast |
| `pkg_id` | string | always `"sw_version"` |
| `timestamp` | **float** | Unix epoch **seconds**, when the reply was sent. See the warning below. |
| `ack` | int | always `0`. **Carries no meaning here** — do not read success from it. |
| `data` | object | the payload, §5 |

> ⚠️ **`timestamp` units differ from `vio_mission.py`'s other `fmu_cmd` responses.** Those stamp
> `base.get_utc_time()` — `int(epoch × 10000)`, i.e. 100 µs units. This one is **float seconds**,
> matching the reference reader in `avilon_sw_version_db`. A shared handler that assumes one
> convention across all `fmu_cmd` responses will misread it by four orders of magnitude.
>
> It is low-consequence — the time a client should actually display is `data.generated_at` (when
> the drone last probed), not this one (when it answered) — but say so if you would rather the two
> were unified, and the drone side will change. **This is an open decision, not a settled one.**

> **`ack` is not a status code.** It is `0` here on success and on failure alike, and
> `vio_mission.py` uses `ack` 0 *and* 1 to mean success in different handlers, so it carries no
> reliable meaning anywhere in this namespace. Success or failure is read from `data`, per §7.

## 5. `data` — the status body

`data` is the drone's `status.json` forwarded verbatim. Nothing is added, removed or reformatted in
transit, so this schema is owned by `avilon_sw_version_db` and shared by anything else that reads
that file.

| field | type | notes |
|---|---|---|
| `schema` | int | **`2`.** See §9 before writing a comparison against it. |
| `generated_at` | string | when the drone last *probed*, e.g. `"2026-08-04T15:29+0800"`. Local time with UTC offset. **Not** when the reply was sent — see §7.3. |
| `platform` | string | `"rb5"`, `"rb3"` |
| `bundle` | string \| **null** | the released set this aircraft is held to, e.g. `"tw-wavein-v0.1.0-001-dirty"`. **`null` means no target has been set** — see §7.2. |
| `ready` | string \| **null** | `null` \| `"ok"` \| `"warn"` \| `"fatal"`. The verdict. See §7.1. |
| `module_list_from` | string | the bundle whose *module list* was probed. Not a claim to match it — it only says which modules were looked for. |
| `modules` | object | module id → row, §6 |

### Tag grammar

`bundle` and `module_list_from` follow:

```
<team>-<project>-v<X>.<Y>.<Z>[-<BBB>]-<status>      tw-wavein-v0.1.0-001-dirty
```

`status` is `clean` or `dirty` and describes **how the set was recorded** — whether every module
was committed at record time. It is *not* a lifecycle and not a test result. Display it as part of
the name; do not parse meaning out of it beyond that.

## 6. `modules` — one row per module

Keys are module ids (`"fmu-core"`, `"multi_vio_v2_ws"`, `"fmc_rpi_scripts"`, …). The set varies by
aircraft and by bundle; **do not hardcode it** — render whatever arrives.

**Always present:**

| field | type | notes |
|---|---|---|
| `commit` | string \| null | full 40-char SHA. `null` when nothing could prove it (see `probe`). |
| `describe` | string \| null | `git describe --long --tags`, e.g. `"axonv3-v0.2.1-24-g6f76b7c"`. `null` when untagged. Good for display; the commit is the identity. |
| `dirty` | bool \| **null** | tracked files modified. **`null` is "unknown", not "clean"** — a tarball install has no working tree to inspect. Three-state; render accordingly. Untracked files do *not* count as dirty, matching `git describe --dirty`. |
| `probe` | string | how the answer was obtained, §6.1 |

**Present only when a target bundle is set** (added by the verdict pass):

| field | type | notes |
|---|---|---|
| `ok` | bool | true only when this row is `"ok"`. Safe for a client that ignores `severity`. |
| `severity` | string | `"ok"` \| `"warn"` \| `"fatal"` for this row |
| `expected` | string \| null | the commit the target bundle recorded |
| `match` | string | *why it passed*, when it did: `"commit"` \| `"dirty"` \| `"manifest"` |
| `mismatch` | string | *why it did not*, human-readable, e.g. `"have 4011ede0d000, want f782bb09c6dc"` |

**Present only when relevant:**

| field | type | notes |
|---|---|---|
| `dirty_files` | string[] | up to **5** changed paths, for a human |
| `dirty_more` | int | how many changed paths beyond those 5 |
| `dirty_digest` | string | fingerprint of *what* changed, for comparison |
| `ignored_dirty` | string[] | up to 5 modified files that an ignore rule deliberately does not count (per-machine config) |
| `ignored_more` | int | how many beyond those 5 |
| `declared_version` | string | what the update service's `manifest.json` says was installed |

> `ignored_dirty` on an otherwise-clean module is not a fault — it is config that is *expected* to
> differ per machine. Worth showing on a detail view so "clean" never silently means "clean apart
> from what we stopped looking at", but it should not colour the row.

### 6.1 `probe` — how strong the evidence is

| value | meaning | strength |
|---|---|---|
| `git` | read from a real checkout | **observed**, exact |
| `stamp` | `.avilon-version.json` written at pack time | **observed**, exact |
| `manifest` | the update service's record of what it installed | **declared** — no commit, not verified |
| `missing` | no directory, nothing readable | nothing known |

`manifest` is a claim, not an observation: it is what the installer believed it put there, and the
tree could have been changed since. Today an OTA-installed module lands here, because releases are
packed as plain tarballs with no `.git` and no commit field. **Until that is fixed upstream, an
OTA-updated drone cannot reach `ready: "ok"`.** Do not treat that as an app bug.

If `commit` and `declared_version` are both present and disagree, that disagreement *is* the
finding: the module was modified after the update service installed it.

### 6.2 `match` — why a passing row passed

| value | meaning |
|---|---|
| `commit` | exact commit, clean tree — the strong case |
| `dirty` | same commit **and the same uncommitted changes** as the target recorded |
| `manifest` | manifest version only — **declared, not observed** |

Two rows can both be `ok` on very different evidence. If the UI shows a per-module pass, showing
`match` beside it is what keeps that honest.

## 7. The three rules a client must follow

### 7.1 Compare `ready == "ok"`. Never test it for truthiness.

```dart
final ready = data['ready'] as String?;   // null | "ok" | "warn" | "fatal"
final pass  = ready == 'ok';
```

`"fatal"` is a **non-empty string**, so `if (ready != null)`, `if (ready)`, or any truthiness test
reports a drone running the wrong software as a good one. This is the single most consequential
line in the integration, and it is why `schema` moved from 1 to 2 — in schema 1 `ready` was a
boolean.

| `ready` | meaning | it is |
|---|---|---|
| `"ok"` | every module is what the target recorded | **the only pass** |
| `"warn"` | every module **is** the recorded software, but at least one working tree has been changed on top of it | a failure, told apart from `fatal` |
| `"fatal"` | at least one module is **not that software at all** | a failure |
| `null` | no target set — nothing to compare against | **unverified**, see 7.2 |

`ready` is the worst severity among the module rows. `warn` is not a middle state between yes and
no, and it is not permission to fly.

### 7.2 `null` is "unverified" — not a pass and not a failure.

When `bundle` is `null`, `ready` is `null` and the per-module `ok`/`severity`/`expected` keys are
**absent entirely**. The drone is reporting what it observed with nothing to check it against,
because no one has told this aircraft which released set it is supposed to be.

Render it as a distinct third state — "unverified" / "no target set". Collapsing it into either a
pass or a failure is wrong in both directions, and a client that assumes `ok` is always present
will throw on a null.

### 7.3 `generated_at` is the probe time, not the reply time.

`timestamp` (envelope) says when the drone answered. `generated_at` (body) says when it last
actually looked. If the probe service has died, the drone still replies promptly with a **stale but
valid** reading, and only `generated_at` reveals it.

Show `generated_at` wherever the verdict is shown, and mark a reading conspicuously old — a probe
runs at boot and after each update, so hours are normal on a drone that has been sitting, but a
reading from before the last known update is suspect.

## 8. Failure and timeouts

If the drone cannot read its status file, it **still replies** — silence is indistinguishable from
a dead service, so failure is always reported explicitly:

```json
{
  "pkg_type": "res", "pkg_id": "sw_version", "timestamp": 1785916129.223, "ack": 0,
  "data": {
    "error": "unknown schema 1 (this reader speaks 2)",
    "status_path": "/home/avilon/avilon_sw_version_db/status.json"
  }
}
```

**Detect it by the presence of `data.error`** — not by `ack`, and not by a missing `ready` (which
legitimately means unverified). An error body has `error` and `status_path` and none of the §5
fields.

Causes: the probe has never run, the file is missing/truncated/mid-write, or the drone's reader
speaks an older `schema` than the file. All are drone-side conditions the app can only report.

**No reply at all** means the drone is off, off-network, or the service is not running — the app
cannot distinguish these. Suggested client behaviour: 5 s timeout, retry once, then surface
"no answer from aircraft". Do not poll in a tight loop; this is a screen-open / pull-to-refresh
interaction, not telemetry.

## 9. Schema versioning

`data.schema` is `2`. A future change to the body will increment it.

Read it as **"if `schema` is not what I know, do not interpret the body"** — show the raw reading
and a "reader out of date" notice rather than guessing at fields. That is exactly what the drone's
own reader does with a file it does not recognise, and it is what stops a schema change silently
producing a wrong verdict. Concretely: gate on `schema == 2`, and treat `!= 2` as a distinct state
alongside "unverified" and "error".

## 10. Worked examples

**Verified and passing** — every module matches the approved set:

```json
{
  "pkg_type": "res", "pkg_id": "sw_version", "timestamp": 1785916129.159, "ack": 0,
  "data": {
    "schema": 2,
    "generated_at": "2026-08-05T09:12+0800",
    "platform": "rb5",
    "bundle": "tw-wavein-v0.1.0-001-clean",
    "ready": "ok",
    "module_list_from": "tw-wavein-v0.1.0-001-clean",
    "modules": {
      "fmu-core": {
        "commit": "f782bb09c6dc6d0960d66a6d101f4e02c20d47a8",
        "describe": null, "dirty": false, "probe": "git",
        "ok": true, "severity": "ok",
        "expected": "f782bb09c6dc6d0960d66a6d101f4e02c20d47a8",
        "match": "commit"
      },
      "multi_vio_v2_ws": {
        "commit": "3c0b10b05c409793637fae744fce37b8f171ea34",
        "describe": "photon-v5.4.2-beta-4-g3c0b10b", "dirty": false, "probe": "git",
        "ok": true, "severity": "ok",
        "expected": "3c0b10b05c409793637fae744fce37b8f171ea34",
        "match": "commit"
      }
    }
  }
}
```

**`warn`** — right software, but a tree was modified on top of it:

```json
{
  "schema": 2,
  "generated_at": "2026-08-05T09:12+0800",
  "platform": "rb5",
  "bundle": "tw-wavein-v0.1.0-001-clean",
  "ready": "warn",
  "module_list_from": "tw-wavein-v0.1.0-001-clean",
  "modules": {
    "multi_vio_v2_ws": {
      "commit": "3c0b10b05c409793637fae744fce37b8f171ea34",
      "describe": "photon-v5.4.2-beta-4-g3c0b10b", "dirty": true, "probe": "git",
      "dirty_files": ["src/land.cc", "cmd/rb5/tags.yaml"],
      "dirty_digest": "a91f0c2e",
      "ok": false, "severity": "warn",
      "expected": "3c0b10b05c409793637fae744fce37b8f171ea34",
      "mismatch": "uncommitted changes"
    }
  }
}
```

**`fatal`** — a module is different software entirely:

```json
{
  "modules": {
    "fmu-core": {
      "commit": "4011ede0d000a1b2c3d4e5f60718293a4b5c6d7e",
      "describe": "detour_v1.6.3-16-g4011ede", "dirty": false, "probe": "git",
      "ok": false, "severity": "fatal",
      "expected": "f782bb09c6dc6d0960d66a6d101f4e02c20d47a8",
      "mismatch": "have 4011ede0d000, want f782bb09c6dc"
    }
  }
}
```

**Unverified** — no target set. Note `bundle` and `ready` null, and **no `ok`/`severity`/`expected`
on the rows at all**:

```json
{
  "schema": 2,
  "generated_at": "2026-08-04T15:29+0800",
  "platform": "rb5",
  "bundle": null,
  "ready": null,
  "module_list_from": "tw-wavein-v0.1.0-clean",
  "modules": {
    "fmc_rpi_scripts": {
      "commit": "6f76b7c40312802868fb2fd1ac65debbaf40db9e",
      "describe": "axonv3-v0.2.1-24-g6f76b7c", "dirty": false, "probe": "git"
    }
  }
}
```

## 11. Client checklist

- [ ] subscribe to the **reply** topic (`Security/<id>/mqtt_server/avilink/fmu_cmd/sw_version`) —
      note it differs from the request topic only by the segment swap
- [ ] publish `{"pkg_type":"cmd","pkg_id":"sw_version"}` to the **request** topic
- [ ] gate on `data.schema == 2`; anything else → "reader out of date"
- [ ] `data.error` present → error state, show `error`
- [ ] `data.ready == "ok"` → pass. **Never** truthiness
- [ ] `data.ready == null` → "unverified", a third state; `ok`/`severity` keys will be missing
- [ ] `dirty == null` → "unknown", not "clean"
- [ ] show `generated_at` beside the verdict; flag an old reading
- [ ] render whatever module ids arrive; do not hardcode the list
- [ ] 5 s timeout, one retry, then "no answer from aircraft"
- [ ] do not poll continuously — this is an on-demand query

## 12. Wording, and what this does *not* cover

Label the verdict **"software version: ready"**, never "ready to fly".

This reports **code**, not configuration. `config.ini`, `individual_config`, the server profiles and
the manifest's `env` are all outside it, so two aircraft on the same passing bundle can still behave
materially differently. Also not in this payload: the **lifecycle** state (in-test / verified /
approved — that is tracked separately and is mutable, unlike the bundle tag), and anything about
flight-readiness, battery, or sensors.

---

**Ownership.** This contract is owned jointly: `avilon_sw_version_db` owns the body (§5, §6) and
this repo owns the topics and the envelope (§2, §4). A body change is a `schema` bump. A topic or
envelope change is **not** currently versioned, so raise it before making one — a client cannot
detect it.

**Changes** land alongside the implementation in this repo; see [rb5_fmu!25](https://gitlab.com/avilon/avilon_software_team/rb5_fmu/-/merge_requests/25) for the original
review, including the two questions left open there (`timestamp` units, and the hardcoded status
path).
