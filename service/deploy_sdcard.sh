#!/bin/bash
# Deploy the SD card mount service.
#
# Replaces the udev RUN+= / systemd-mount transient-unit scheme with a static
# sdcard.mount unit, and binds ppk_recorder.service to it so the recorder's file
# descriptors are closed by systemd when the card leaves.
#
# Idempotent. Backs up whatever is currently installed to ~/sdcard-mount-backup/.
# Run on the board:  sudo bash ./service/deploy_sdcard.sh
# Roll back with:    sudo bash ./service/deploy_sdcard.sh --rollback

set -u

REPO=/home/avilon/fmc_rpi_scripts
SRC="$REPO/service"
UDEV_SRC="$REPO/udev"
BACKUP=/home/avilon/sdcard-mount-backup

say() { echo "[sdcard] $*"; }
die() { echo "[sdcard] ERROR: $*" >&2; exit 1; }

[ "$(id -u)" = "0" ] || die "run with sudo"

# ---------------------------------------------------------------- rollback ----
if [ "${1:-}" = "--rollback" ]; then
  [ -d "$BACKUP" ] || die "no backup at $BACKUP -- nothing to roll back to"
  say "rolling back from $BACKUP"
  systemctl disable --now sdcard.mount 2>/dev/null
  rm -f /lib/systemd/system/sdcard.mount
  [ -f "$BACKUP/11-sd-mount.rules" ] \
    && cp "$BACKUP/11-sd-mount.rules" /etc/udev/rules.d/11-sd-mount.rules \
    || rm -f /etc/udev/rules.d/11-sd-mount.rules
  [ -f "$BACKUP/ppk_recorder.service" ] \
    && cp "$BACKUP/ppk_recorder.service" /lib/systemd/system/ppk_recorder.service
  rm -f /etc/systemd/system/sdcard.mount.wants/ppk_recorder.service
  systemctl daemon-reload
  udevadm control --reload
  systemctl enable ppk_recorder.service 2>/dev/null
  say "rolled back. Reboot to return to a clean state."
  exit 0
fi

# ------------------------------------------------------------------ checks ----
[ -f "$SRC/sdcard.mount" ]         || die "missing $SRC/sdcard.mount -- is the repo synced?"
[ -f "$SRC/ppk_recorder.service" ] || die "missing $SRC/ppk_recorder.service"
[ -f "$UDEV_SRC/11-sd-mount.rules" ] || die "missing $UDEV_SRC/11-sd-mount.rules"

# ------------------------------------------------------------------ backup ----
# Taken ONCE, on the first deploy. deploy.sh calls this script every time it runs,
# and a later pass would otherwise copy the files we ourselves installed into the
# backup and call them the originals.
mkdir -p "$BACKUP"
if [ ! -f "$BACKUP/.taken" ]; then
  for f in /etc/udev/rules.d/11-sd-mount.rules \
           /lib/systemd/system/ppk_recorder.service \
           /lib/systemd/system/sdcard.mount; do
    [ -f "$f" ] && cp -a "$f" "$BACKUP/" && say "backed up $f"
  done
  touch "$BACKUP/.taken"
else
  say "backup already taken at $BACKUP -- leaving it alone"
fi
chown -R avilon:avilon "$BACKUP" 2>/dev/null

# ----------------------------------------------- clear any existing transient --
# A transient sdcard.mount left over from the old scheme owns the name we want.
if systemctl show sdcard.mount -p Transient 2>/dev/null | grep -q "Transient=yes"; then
  say "a TRANSIENT sdcard.mount holds the name -- clearing it"
  systemctl stop ppk_recorder.service 2>/dev/null
  umount -l /sdcard 2>/dev/null
  systemctl stop sdcard.mount sdcard.automount 2>/dev/null
  systemctl reset-failed sdcard.mount sdcard.automount 2>/dev/null
fi

# ----------------------------------------------------------------- install ----
say "installing sdcard.mount"
install -m 644 -o root -g root "$SRC/sdcard.mount" /lib/systemd/system/sdcard.mount

say "installing ppk_recorder.service (bound to sdcard.mount)"
systemctl stop ppk_recorder.service 2>/dev/null
systemctl disable ppk_recorder.service 2>/dev/null   # drop the old multi-user.target link
install -m 644 -o root -g root "$SRC/ppk_recorder.service" /lib/systemd/system/ppk_recorder.service

say "neutralising the udev mount rule"
install -m 644 -o root -g root "$UDEV_SRC/11-sd-mount.rules" /etc/udev/rules.d/11-sd-mount.rules

systemctl daemon-reload
udevadm control --reload

systemctl enable sdcard.mount        # -> dev-mmcblk0p1.device.wants/sdcard.mount
systemctl enable ppk_recorder.service # -> sdcard.mount.wants/ppk_recorder.service

# Start now if the card is already in.
if [ -b /dev/mmcblk0p1 ]; then
  say "card present -- starting sdcard.mount"
  systemctl start sdcard.mount || die "sdcard.mount failed to start: journalctl -u sdcard.mount"
  # On a re-run the mount is usually ALREADY active, so the start above is a no-op
  # and does not re-pull the .wants -- but we stopped ppk_recorder further up to
  # replace its unit file. Start it explicitly so a repeat deploy does not leave
  # the recorder down until the next card removal/insert.
  if systemctl is-active --quiet sdcard.mount; then
    say "sdcard.mount active -- starting ppk_recorder.service"
    systemctl start ppk_recorder.service \
      || say "WARNING: ppk_recorder failed to start: journalctl -u ppk_recorder.service"
  fi
fi

# ------------------------------------------------------------------ verify ----
echo
say "--- verification ---"
systemctl show sdcard.mount -p Transient -p FragmentPath -p LazyUnmount \
                            -p ActiveState -p SubState -p Result
echo "mounted: $(grep ' /sdcard ' /proc/mounts || echo 'NO')"
echo "ppk:     $(systemctl is-active ppk_recorder.service)"

# The version mirror needs the card writable BY avilon, not merely mounted --
# see the uid/gid comment in sdcard.mount. Mounted-but-root-owned is a DIFFERENT
# failure from no-card, and it is the one this check exists to catch: the probe
# reports it only on stderr, where nobody is looking.
if mountpoint -q /sdcard 2>/dev/null; then
  if sudo -u avilon test -w /sdcard 2>/dev/null; then
    echo "version:  /sdcard is writable by avilon -- sw_version.tag.txt will be written"
  else
    echo "version:  /sdcard is NOT writable by avilon -- the version mirror will be"
    echo "          SKIPPED. Expected Options=rw,relatime,uid=1000,gid=1000 in"
    echo "          sdcard.mount; then: systemctl restart sdcard.mount"
  fi
fi

# The version mirror is written by the avilon_sw_version_db clone, which is put
# on the drone by hand and is not pulled by anything here. A clone whose
# SDCARD_DIR is not /sdcard writes NOTHING and does not say so: mirror_tag_file()
# never creates its own target -- correctly, since that would put the file on the
# eMMC underneath a mount point -- so a wrong path is indistinguishable from an
# empty card slot. Report which clone is installed. Read-only and best-effort.
VDB=/home/avilon/avilon_sw_version_db/service/versionlib.py
if [ -r "$VDB" ]; then
  if grep -q '^SDCARD_DIR = "/sdcard"' "$VDB"; then
    echo "version:  avilon_sw_version_db targets /sdcard  OK"
  else
    echo "version:  avilon_sw_version_db targets $(grep -m1 '^SDCARD_DIR' "$VDB" | cut -d'"' -f2)"
    echo "          -- NOT /sdcard, so it will write nothing and not say so."
    echo "          Update that clone:  git -C ${VDB%/service/*} pull --ff-only"
  fi
fi
echo
say "EXPECT: Transient=no, FragmentPath=/lib/systemd/system/sdcard.mount, LazyUnmount=yes"
say "Then test: pull the card, wait 5s, re-insert ONCE. It must mount on the first toggle."
