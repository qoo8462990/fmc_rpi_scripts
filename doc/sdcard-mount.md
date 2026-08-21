# SD card mounting on the RB5

**Slot:** D1 — design and specification · **Target path in repo:** `doc/sdcard-mount.md`
**State:** implemented (files written), **not yet runtime-verified on a board**
**Applies to:** `48FNT7JXV45` and any RB5 image that mounts `/dev/mmcblk0p1` at `/sdcard`

---

## What this replaces, and why

The stock image mounts the card from a udev rule:

```
ACTION=="add", SUBSYSTEM=="block", RUN+="/usr/bin/systemd-mount ... $devnode /sdcard"
ACTION=="remove",                  RUN+="/usr/bin/systemd-umount /sdcard"
```

`systemd-mount` asks PID 1 to create a **transient** unit *by name* — `sdcard.mount`. The name is
the scarce resource, and that is where the bug lives.

**The failure chain, in order:**

1. The card is pulled. The **device** disappears; the **mount** does not. Open file descriptors held
   by `rb5` and `ppk_recorder.py` stay open and formally valid.
2. udev runs `systemd-umount /sdcard`. The VFS reference count is non-zero, so `umount()` returns
   **`EBUSY`** (exit 32). The unit cannot stop, so it **keeps its name** and stays `active/mounted` —
   a stale mount over a card that is no longer there.
3. The card is re-inserted. `systemd-mount` tries to create `sdcard.mount` and fails, because a unit
   by that name already exists. **udev does not route `RUN+=` stderr to the journal**, so this fails
   silently and leaves no trace.
4. The card is pulled again. By now a holder has attempted a write, got `EIO`, and closed. The
   unmount succeeds and the name is freed.
5. The card is inserted again and mounts.

That is the double toggle: two insert cycles, because the first one only clears the way.

**Measured, 2026-08-10:** a re-insert 0.7 s after removal needed **three** toggles — holders release
on `EIO` from their next write, not when the device vanishes. The release is time-dependent, not
event-driven, which is why the bug looks intermittent.

## The design

Two changes, addressing two independent problems.

```
                 card inserted                        card pulled
                      |                                    |
              udev tags the device                 device unit goes away
                      |                                    |
            dev-mmcblk0p1.device active          dev-mmcblk0p1.device inactive
                      |                                    |
          .wants/ starts sdcard.mount            BindsTo= stops sdcard.mount
                      |                                    |
                mount(2) exfat                     umount(2) MNT_DETACH   <- LazyUnmount=yes
                      |                                    |
        .wants/ starts ppk_recorder            BindsTo= stops ppk_recorder  <- fds closed by systemd
                      |                                    |
              writes to /sdcard/PPK              kernel reaps the fs
```

**The card is a 128 GB SDXC, exFAT.** That is the fleet format, and it decides what the
mount costs: `mount(8)` hands exFAT to `/sbin/mount.exfat`, so the mount is backed for its
whole life by a resident single-threaded `exfat-fuse` daemon, and every read, write, stat
and fsync on `/sdcard` is a round trip into it. `statfs` in particular walks the allocation
bitmap -- one bit per cluster over all 128 GB -- because exFAT computes free space rather
than storing it. `Type=auto` is still what the unit asserts: it reads the superblock, so an
oddly formatted card mounts instead of failing. See `sdcard_state_cached()` in
`ppk_recorder.py` for what this costs a loop that asks per iteration.

### 1. `sdcard.mount` — a static unit

| property | why |
|---|---|
| static file in `/lib/systemd/system/` | the unit name is **permanently owned by the file**. There is no "name already taken" state, so the silent-failure path in step 3 cannot exist |
| `BindsTo=dev-mmcblk0p1.device` | card leaves → systemd stops the mount. Replaces the `remove` rule |
| `WantedBy=dev-mmcblk0p1.device` | card arrives → systemd starts the mount. Replaces the `add` rule |
| `LazyUnmount=yes` | `umount -l` / `MNT_DETACH`. Detaches a **busy** mount immediately: path free, unit free, teardown deferred until the last fd closes. This is what breaks step 2 |
| no udev `RUN+=` at all | failures go to the journal (`journalctl -u sdcard.mount`) instead of nowhere |

**`ForceUnmount=yes` is deliberately absent.** `LazyUnmount=yes` is what clears the `EBUSY`, and it
does so by detaching: holders keep their descriptors and drain, and the kernel reaps the filesystem
once the last one closes. `MNT_FORCE` is the blunt alternative — its effect depends on the
filesystem, and on a FUSE mount it is not inert — so asking for it would only risk cutting writes
short.

### 2. `ppk_recorder.service` — bound to the mount

`BindsTo=sdcard.mount` means systemd **stops the recorder unconditionally** when the mount goes
inactive. That closes its descriptors on the recorder's behalf, without changing a line of
`ppk_recorder.py`. `WantedBy=sdcard.mount` starts it again when the card returns.

Ordering note: `BindsTo` alone would deadlock — the mount cannot go inactive while the recorder
holds it. `LazyUnmount=yes` is what breaks the cycle: the detach succeeds regardless, the unit goes
inactive, and only then does `BindsTo` fire. **The two changes are a pair; neither is sufficient
alone.**

`WantedBy` also moves off `multi-user.target`. The recorder writes only to `/sdcard/PPK`, so running
it without a card is what produced the 0-byte files and the `Restart=always` cycling.

## Deploy

```
sudo bash ./service/deploy_sdcard.sh              # install (idempotent, backs up first)
sudo bash ./service/deploy_sdcard.sh --rollback   # restore what was there before
```

Backups land in `/home/avilon/sdcard-mount-backup/`.

## Acceptance criteria

| # | check | pass |
|---|---|---|
| 1 | `systemctl show sdcard.mount -p Transient -p FragmentPath` | `Transient=no`, `FragmentPath=/lib/systemd/system/sdcard.mount` |
| 2 | `systemctl show sdcard.mount -p LazyUnmount` | `yes` |
| 3 | pull the card, wait 5 s | `sdcard.mount` → `inactive`, **not** `active/mounted`; `/sdcard` absent from `/proc/mounts`; `ppk_recorder` → `inactive` |
| 4 | re-insert **once** | mounts on the **first** toggle; `ppk_recorder` → `active` |
| 5 | repeat 3–4 three times, once with a 1 s re-insert | passes every time — the fast re-insert is the case the old scheme failed worst |
| 6 | `journalctl -u sdcard.mount -u ppk_recorder.service` | transitions are visible; no silent gap |

Criterion 5 is the one that matters. The bug only shows on the cycle *after* a pull, and the short
re-insert is what exposed the three-toggle case.

## Known limits

- **`rb5` (fmu-core) is the other holder** and is not covered here. Same treatment applies —
  `BindsTo=sdcard.mount` in a drop-in — but its unit name is not established, and whether it writes
  to `/sdcard` at all is still unanswered (question sent 2026-08-07, no reply). Until then, lazy
  unmount is what keeps `rb5` from blocking the teardown; it just is not stopped cleanly.
- **Lazy unmount widens the silent-loss window.** After the detach, writes go into an orphaned
  filesystem and are discarded without an error. `ppk_recorder.py` calls `f.flush()` but never
  `os.fsync()`, so buffered PPK data is lost on removal. **Ship the `fsync` patch with or before
  this change** — this change makes that gap worse, not better.
- **`is_sdcard_mounted()` uses a substring match** on `/proc/mounts` (`any(path in line ...)`), which
  matches any mount whose line contains `/sdcard` anywhere. Independent defect; unaffected by this.
- **`mmcblk0` is not a stable name** across Qualcomm boards, where it is often internal eMMC. If this
  image ships elsewhere, pin the device by UUID or `PARTUUID` in `What=` instead.
- **Never create files under `/sdcard` while unmounted** — they land on the eMMC underneath the
  mountpoint, where the card hides them the moment it arrives.
