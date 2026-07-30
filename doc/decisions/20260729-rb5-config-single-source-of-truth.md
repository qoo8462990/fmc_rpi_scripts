# fmu-core's `config.yaml` becomes the single source of truth; `config.ini` retires

- **status:** accepted
- **decided:** 2026-07-29
- **scope:** `fmc_rpi_scripts` @ `sighter_dualTelem_dev` (`0efd20e`) + `fmu-core` @ `dev/dualTelemMergeVisionLand` (`9d8e78f`)

## Question

The RB5 carries two configuration stores: `config.ini` (INI, owned by `fmc_rpi_scripts`,
gitignored, seeded from `config_templates/*.ini`) and `cmd/rb5/config.yaml` (YAML, owned by
`fmu-core`, schema = the `Options` struct in `cmd/rb5/options.go`). Which is authoritative, and
what may it legitimately hold?

## Decision

`config.yaml` is the single source of truth for connectivity and device identity. `config.ini`
retires. The per-region deployment profile stays a separate, RPi-owned file — it is an *input* to
`fmu_init.py`, never the runtime store.

Rule of thumb: **`config.ini` named the aircraft, `config.yaml` says what it talks to** — and after
the migration, `config.yaml` does both.

## Why

**`config.ini` has no unique fields.** Verified section by section against the `Options` struct
(`fmu-core/cmd/rb5/options.go:264-432`):

| `config.ini` | `Options` field |
|---|---|
| `[fc_info]` displayserial36/10, coreserial36/10, firmwarever, bootver | `FCUOptions` `:270-275`, identical yaml names |
| `[fmu_info]` version, telemetry_code, unix, imei, cimi, cellular | `FMUOptions` `:327-332`, identical yaml names |
| `[fmu_info] avicon_port` | `fc_info.port` `:276` — **different parent section** |
| `[server] dronenet` / `dronenet-port` | `mqtt.host` `:286` / `mqtt.port` `:287` |
| `[server] media-dronenet` | `media.host` `:316` |
| `[server] certificates` | `mqtt.self_sign_certificate_path` `:289` — **semantics differ**, see below |
| `[internet]` type, reconnect | `InternetOptions` `:342-343` |

**Identity had two writers.** `fmu-core` reads the FCU serials and writes them to `config.yaml`
(`avicon_cmd_request_fc_ver_and_id.go:85-90`); `mqtt_avicon_server.py:311-319` reads the same
serials and writes them to `config.ini`. Readership was split ~6 files on yaml, ~8 on ini, with
`rtk_correction/rtk_rover_correction.py` straddling both *in one file* — connectivity from yaml
(`:56-57`), credentials from ini (`:59-60`). A swapped FCU or a service that ran while the other
didn't puts half the scripts on one identity and half on another, against the same broker.

**INI as the source of truth was rejected.** `fmu-core` is Go and imports only `gopkg.in/yaml.v2`
(`options.go:13`). `config.yaml` carries nested structure INI cannot express without inventing an
encoding — `visual_marker.landing_fsm` is a nested block, and four types (`ModulePriorityList`,
`RPCompensateList`, `ModuleFloatMap`, `ModuleVec3Map`, `options.go:21-262`) carry hand-written
`Marshal`/`UnmarshalYAML` codecs that exist specifically to dodge YAML indentation pitfalls.

## The binding constraint: `config.yaml` is a projection target, never a profile

Two independent processes rewrite the whole file, so any key not declared in the `Options` struct
is silently dropped:

1. **`fmu-core` `SaveOptions`** (`options.go:449-514`) — `yaml.Marshal` on the struct, `os.Rename`
   over the file. Called from `avicon_cmd_request_fc_ver_and_id.go:96`. **It is not gated by
   `fc_info.requestFromFCU`**: the handler is registered unconditionally at `main.go:579`
   (`d.MatchPacket(28, afc.Handler)`); `requestFromFCU` only gates the outbound request at `:586`.
   Any inbound packet-28 rewrites the file, including in flight.
2. **`fmu_init.py:311-312`** — `yaml.safe_load` + `yaml.dump`. PyYAML defaults to
   `sort_keys=True`, so it also reorders every top-level section alphabetically.

`LoadOptions` (`:434-447`) uses a non-strict decoder, so the drop is invisible at both ends.

Consequences: comments in `config.yaml` are destroyed on first boot (~25 inline docs for
`visual_marker`/`landing_fsm`); no consumer may depend on key order or line numbers; and the
deployment profile must live outside this file. RPi-only settings have no home here either —
adding them requires a field in `fmu-core`'s `Options`, which prices every RPi setting at a Go
release. Prefer a separate RPi-owned file for those.

## Blocking prerequisite: `displayserial10` scaling diverges

`fmu-core` writes the raw display ID:

```go
// avicon_cmd_request_fc_ver_and_id.go:89
a.opt.FCUOptions.DisplaySerial10 = fmt.Sprintf("%d", displayID)
```

Every Python writer divides by 100000 when `telemetry_code > 3` (`fmu_init.py:219-222`,
`mqtt_avicon_server.py:311-315`). `FMUOptions.TelemetryCode` is declared (`options.go:328`) and
**read nowhere in `fmu-core`** — grep returns only the declaration and `cmd/rb5_old`.

Dormant today: no Python reads `displayserial10` out of the yaml, and the committed profile has
`telemetry_code: "2"`. It activates the moment `config.ini` retires, and the value feeds every
Janus `userID`/`room`/`secret`/`pin` (`fmu_init.py:281-309`, `mqtt_avicon_server.py:326-345`).

**Fix `fmu-core` before retiring `config.ini`.** Open question: whether any deployed device runs
`telemetry_code > 3`. If the fleet is all `<= 3` this is routine cleanup that can land in parallel;
otherwise it is urgent and strictly blocking.

## Already implemented (item 1)

Per-broker TLS trust is declared in `config.yaml` via `self_sign_certificate` /
`self_sign_certificate_path` on each of `mqtt` and `mqtt2`, replacing an inference from whether the
host string parsed as an IP literal. The old heuristic could not express the three deployment
targets — p2p local (`192.168.225.55`, no CA), remote local (IP *or* mDNS, own CA file), global
(hostname, system bundle) — because host format and trust root are independent axes.

Changed in `vio_mission.py`, `upgrade.py`, `rtk_correction/rtk_rover_correction.py`; mirrors
`fmu-core/cmd/rb5/tls.go` `NewTLSConfig`. Note `[server] certificates` means "the CA bundle,
always" while `self_sign_certificate_path` means "the private CA, consulted only when
`self_sign_certificate: true`" — the templates put the *system* bundle in `certificates` for the
public-CA case, so a 1:1 field map would be wrong. Ported by hoisting a `SYSTEM_CA` constant.

## Migration order

1. **`fmu-core` `displayserial10` fix** — hard prerequisite for step 4 (other repo, other branch).
2. **`fmu_init.py` stops holding literals** — `192.168.225.55` and two CA paths (`:238-247`) move
   into per-region profiles; `fmu_init.py` becomes a projector. It also gains ownership of the
   `mqtt2` block, which has three readers (`upgrade.py`, `vio_mission.py`,
   `rtk_correction/rtk_rover_correction.py`) and **zero writers** today.
3. **Port the remaining live readers** — `shell/wifi_ap.sh` (**deployed**: builds the AP SSID and
   passphrase; porting it before deleting `config.ini` is what keeps the aircraft reachable),
   `setup_hostname.sh` (`deploy.sh:148`), and `rtk_correction/rtk_rover_correction.py` identity.
4. **Delete `[server]` and the dark readers**, then `config.ini` itself.

Shell idiom for step 3: `shell/dial.sh:18-25` already parses `config.yaml`
(`sed -n -E "s/^\s*$key:\s*(.*)/\1/p"`). It is **section-blind** — safe for `displayserial36`
(unique in the file), wrong for `host:`, which appears three times (`mqtt`, `mqtt2`, `media`).

## Refuted concern

The MySQL host at `fmu_init.py:325` was thought to break under the migration because `mqtt.host` is
`192.168.225.55` in p2p mode. It does not: the block is guarded by `if args.interface != 'p2p':`
(`:323`), and on every path that reaches it `mqtt.host == config['server']['dronenet']` by
construction (`:235`). The real issue is narrower — broker host and auth-DB host are the same value
by coincidence, undeclared. Give it an explicit profile field rather than inheriting the
coincidence.

## Open questions

- What is `telemetry_code` on the fleet being migrated? Gates the urgency of step 1. Its semantics
  are documented in neither repo.
- Should "every `config.yaml` key read by `fmc_rpi_scripts` exists in `Options`" be enforced in CI?
  Nothing enforces it today, and a silent `SaveOptions` drop is invisible until a device misbehaves.
- Should the profile stay INI (`config_templates/*.ini`, zero work) or become YAML (removes the last
  INI parser from the repo)? Needed for `mqtt`+`mqtt2` nesting, which flat INI expresses only by
  inventing `dronenet2-ca`-style keys.
- `fmu_init_no_request.py` is a near-duplicate of `fmu_init.py` and is what
  `shell/fmu_internet_setup.sh:14-23` actually invokes at runtime. Fold it in behind a flag, or
  port separately? Doubling the projector doubles the drift surface.

## Addendum 2026-07-30: one seed template, no `mqtt2` provisioning

Two of the open questions above are now settled by implementation.

**The deployment profile is YAML.** `config_templates/servers/*.yaml` holds it; the INI templates
collapsed from four to a single `conf_template.ini`. This was possible because the four differed
*only* in `[server]` (verified by diff — `conf_local.ini` also carried different placeholder serials,
which `fmu_init.py:200-208` overwrites from the FCU anyway). With brokers no longer sourced from
INI, there was nothing left to choose between, so the interactive template picker is gone:
`config.ini` is generated on first run and provisioning continues. That matters beyond tidiness —
`shell/fmu_internet_setup.sh` invokes `fmu_init_no_request.py` unattended, where an `input()` prompt
would hang.

**Provisioning never writes `mqtt2`.** The earlier design defaulted `mqtt2` to the unit's global
server, read from `[server] dronenet`, and kept an existing block if one was present. That is
dropped: `mqtt2` is now purely a hand edit of `config.yaml`, and `fmu_init.py` neither creates,
retargets, nor disables it. Consequences:

- A freshly provisioned unit runs **one broker** (p2p) until someone adds `mqtt2`. It does not
  report to a global server by default. This is the deliberate trade: no config the operator did not
  ask for, at the cost of no telemetry off-aircraft until they do.
- `config_profile.global_profile_from_ini()`, `has_secondary()` and `resolve()` are deleted — they
  existed only to serve `mqtt2`. `apply_profiles()` is now `apply_primary()`.
- `apply_media()` takes a host string rather than a profile, because the media host for wwan/wifi no
  longer comes from a broker profile.

**`[server]` is gone from `config.ini`.** The default region is hardcoded as
`config_profile.DEFAULT_REGION` (`tw2`), overridable per run with `-s`. It supplies two things that
used to be read from INI:

- **media host** for wwan/wifi units. `mqtt` is p2p on those interfaces and `192.168.225.55` is not
  a reachable media server off-aircraft, so media falls back to the default region. When `-s` names
  a server explicitly, that server's `media_host` wins.
- **auth-DB host** (`fmu_init.py`'s MySQL registration, non-p2p only). This previously reused
  `[server] dronenet` and silently depended on the broker host and the DB host being the same value.
  It now comes from the same region profile media uses, so the two cannot drift.

**The six `[server]` readers were already dead**, which is why removing the section costs nothing.
Verified against `service/deploy.sh` and `shell/run_concurrent.sh`: `mqtt_avicon_server.py` and
`serial_port_server.py` are commented out of `run_concurrent.sh` (`:11-12`) and the fmu-core `rb5`
binary runs in their place under `mqtt_avicon.service`; `serial_port.service` and
`fmu_control.service` are commented out of `deploy.sh` (`:18-23`, `:47-52`) and `run_concurrent.sh:9`
stops `fmu_control` explicitly; nothing anywhere invokes `wwan.py`, `ipp3_utm.py` or
`warehouse_mp_example.py`. They still contain `config['server'][...]` reads and will now raise on a
freshly provisioned unit — harmless while nothing runs them. Rather than delete them they carry a
`DEPRECATED` module docstring naming what superseded each one and the `[server]` hazard;
`service/serial_port.service`, `service/fmu_control.service` and `shell/fmu_control.sh` are marked
too, since those are the live-looking entry points someone would reach for first.

**The earlier write-conflict worry was overstated.** fmu-core already owns every field those scripts
wrote: it probes the modem for IMEI/CIMI/cellular/phone number at `main.go:517-561`, and because the
same `&opt` reaches the packet-28 handler (`:580`), `SaveOptions` persists them. Identity arrives the
same way. No Python process needs to write those values.

What remains in `config.ini`: `[fc_info] displayserial36` (read by `shell/wifi_ap.sh:11` for the AP
SSID and by `setup_hostname.sh` via `deploy.sh:148`), and `[fmu_info] avicon_port` +
`telemetry_code`. Three values, two shell readers.

**Unresolved inconsistency.** The retired `conf_local.ini` named the local server's CA
`/home/avilon/droxo_local.crt`; `config_templates/servers/local.yaml` names it
`/home/avilon/local-server.crt`. Only one can be right on a device, and the repo no longer contains
the contradiction to notice. Confirm against an actual local server before using the `local`
profile.

### Still open in the flow itself

The intended sequence is `fmu_init.py` writes `config.yaml` → operator adjusts `config.yaml` →
every service reads `config.yaml`. Two things break step 2 → step 3 regardless of `config.ini`:

- **Re-running init reverts adjustments.** `shell/fmu_internet_setup.sh` invokes
  `fmu_init_no_request.py -i <iface>` on every interface change, and `apply_primary()` re-projects
  `mqtt` unconditionally. `mqtt2` is safe (never touched) but a hand edit to `mqtt` is not. Making
  init seed-only — write a key only when absent, except `internet.type` and `media.host`, which are
  what `-i` exists to change — would close this. Not done.
- **`fmu_init.py` and a running fmu-core both rewrite the file wholesale.** fmu-core loads options
  once (`main.go:432`) and `SaveOptions` marshals that in-memory struct over the file, so any edit
  made while `rb5` is up is reverted on the next packet-28. The commented-out
  `# os.system('sudo systemctl stop mqtt_avicon.service')` at the top of both init scripts suggests
  this has been hit. Either that stop becomes real, or fmu-core re-reads before saving.

Also: `yaml.dump(data, file, default_flow_style=False)` defaults to `sort_keys=True`, so every init
run alphabetizes `config.yaml` and strips comments — and `SaveOptions` does the same from Go. If
operators are expected to hand-edit `config.yaml`, it cannot carry comments telling them what to
edit.
