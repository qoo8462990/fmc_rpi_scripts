import paho.mqtt.client as mqtt
import time
import binascii
import urllib.request
import os
import sys
import pytz
import datetime
import socket
import crcmod
import avilink
import serial
import base
from struct import *
import atexit
from numpy import base_repr
import subprocess
import ast
import json
import configparser
import io
import yaml
import binascii
from itertools import count
from sqlite3 import Timestamp
import crcmod
import sys
import time
from pathlib import Path
import os
import paho.mqtt.client as mqtt
from struct import *
from influxdb import InfluxDBClient
import argparse
import math
import urllib.request
from multiprocessing import Process
import urllib3
import time
import datetime
import pytz
from getpass import getpass
import hashing_passwords as hp
import mysql.connector
from enum import IntEnum
import json
import ast
import yaml
# import sendEmail as sendEmail

# Init configure lines start
import shutil
import glob
import config_profile
# os.system('sudo systemctl stop mqtt_avicon.service')	

# What -i and -s actually select, as a table, because the three outputs (primary
# broker, media host, auth DBs) do not move together and the p2p cases are easy
# to get wrong. Written in profile names rather than hostnames on purpose: the
# hosts live in config_templates/servers/*.yaml and this text cannot drift from
# them. The default region is interpolated so it stays true if it is changed.
EPILOG = """\
no arguments: deployment menu
-----------------------------
Run with no flags and it asks for the deployment shape, then the external server
profile and the RSSI display source, before touching the FCU:

  mode              mqtt    mqtt2     media     rssi   auth DB registered
  ----------------  ------  --------  --------  -----  ------------------
  1 p2p only        p2p     disabled  p2p       p2p    none
  2 external only   NAME    disabled  NAME      asked  NAME
  3 p2p + external  p2p     NAME      NAME      asked  NAME (once)

The rssi column is config.yaml's internet.type -- which link's signal the UI
displays (p2p, wifi or wwan), not routing. "asked" is a three-way prompt; mode 1
skips it and writes p2p, the only link there is. In the menu the answer never
gates registration: that follows the mode, per the last column above.

This is the only path that writes mqtt2. Modes 1 and 2 disable an mqtt2 already
in config.yaml rather than deleting it, so its host survives and `enable: true`
brings it back. Mode 3 costs one password prompt, not two: the primary auth DB
and the mqtt2 host are the same server.

The camera-app janus block follows the same rules, except that mode 3 asks.
Video and telemetry do not have to travel together -- a unit on a thin uplink
can carry telemetry to both brokers and keep video on the aircraft -- so mode 3
offers dual camera streaming as its own question:

  answer     janus                host2       enableHost2
  ---------  -------------------  ----------  -----------
  enabled    p2p local server     NAME media  true
  disabled   p2p local server     kept        false

Either way the primary stream stays on the p2p local server, next to the p2p
broker; disabling only drops the copy sent over the uplink, and leaves the
host2 line in place so `enableHost2: true` brings it back. Modes 1 and 2 are
not asked -- they have one media host, and enabling host2 there would aim the
stream at whatever host the camera configs happen to still carry -- so they
write `enableHost2: false` and keep the host2 line, mirroring how mqtt2 is
disabled; the media column above is then the only janus host. A flag-driven run
without -2 leaves host2 and enableHost2 alone, just as it never writes mqtt2 --
unless it passes `--dual-camera off`, which writes `enableHost2: false` and
keeps the host2 line exactly like the single-broker menu modes. That is how an
update bundle moving a unit back to p2p-only switches the second stream off
instead of inheriting whatever the previous provisioning left there.

A profile marked `site_specific` (the site local server) sits at a different
address at every install, so its file holds an example rather than a default.
Picking one asks for the real address and CA path, warns if the CA is not on the
unit yet, and probes the server's MySQL port before the FCU exchange -- so an
unreachable or mistyped server is a question now, not a failed registration
several minutes later. -s does not prompt and only warns: use the menu for a
site server.

--mode: the menu answered by flag
---------------------------------
--mode names the menu's mode outright and takes the menu's branch exactly, so
an unattended caller states the deployment shape instead of leaving it to be
inferred from which other flags happen to be present. Every answer the menu
would ask must be passed; a missing or contradicting one exits 2 before
the FCU exchange and before anything is written:

  args                                              menu  mqtt2     host2
  ------------------------------------------------  ----  --------  --------
  --mode p2p                                        1     disabled  disabled
  --mode external -s NAME -i RSSI                   2     disabled  disabled
  --mode dual -2 NAME -i RSSI --dual-camera on|off  3     NAME      on|off

"disabled" is the menu's move: enable: false, host kept. It is what keeps a
p2p-only bundle p2p-only on a unit whose config.yaml arrived with mqtt2 enabled
-- left by an earlier provisioning, or shipped inside an fmu-core bundle.
Registration follows the menu table above, not -i.
service/deploy_with_p2p_init.sh, run by the update service with no terminal,
passes --mode from the bundle manifest's AVILON_MODE.

what the arguments select
-------------------------
Passing -i, -s or -2 without --mode skips the menu and keeps the older flag
behaviour, in which mqtt2 is never written -- shell/fmu_internet_setup.sh drives
that path. -2 there is menu mode 3 without the validation --mode adds.

-s picks the primary broker (config.yaml `mqtt`). -i sets internet.type (the
RSSI display source, as above) and on this path also decides whether media stays
on-aircraft and gates MySQL registration entirely. NAME is any profile in
config_templates/servers/: {profiles}.

  args                    mqtt    media   rssi   auth DB registered
  ----------------------  ------  ------  -----  ------------------
  -i wifi|wwan            p2p     {region:<6}  as -i  {region}
  -i wifi|wwan -s p2p     p2p     {region:<6}  as -i  {region}
  -i wifi|wwan -s NAME    NAME    NAME    as -i  NAME
  -i p2p                  p2p     p2p     p2p    none -- see below
  -i p2p -s NAME          NAME    NAME    p2p    none -- see below
  -i RSSI -2 NAME         p2p     NAME    as -i  NAME (once)
  -i RSSI -s N1 -2 N2     N1      N2      as -i  N2, and N1 if it differs

The last two rows are menu mode 3 written as flags, and they write mqtt2 <- the
-2 profile. As in the menu, mqtt2 pulls media and the auth DB to the far end of
the uplink whatever -i says, and -i p2p no longer suppresses registration there:
a second broker the unit connects to needs credentials on it regardless of which
link's RSSI the UI shows. --dual-camera on|off is menu mode 3's dual camera
streaming question, defaulting to off; the primary janus stream stays on the p2p
local server either way.

wifi and wwan behave identically; only p2p differs. On wifi/wwan with a p2p
primary, media and the auth DB fall back to the default region ({region}):
192.168.225.55 is not reachable off-aircraft and the p2p broker has no mqttauth
database. The auth DB is the *broker* host of the media profile, not its
media_host -- those differ for a profile that borrows another deployment's media
host, such as tw_test.

mqtt2 registration
------------------
However mqtt2 got there -- menu mode 3 or a hand edit -- it is registered, not
just configured. Each broker authenticates against its own mqttauth database, so
a unit registered only on the primary's server is rejected by the second broker.
The mqtt2 host joins the list above unless it is absent, `enable: false`, or
already the primary auth DB; each case prints which applies. One root password
per host, so the common dual-telemetry setup costs no extra one:

  mqtt=p2p, mqtt2={region:<9}  1 password  (same host as the primary auth DB)
  mqtt=p2p, mqtt2=other      2 passwords

Each password is read from $AVILON_MYSQL_ROOT_PW_<HOST> or $AVILON_MYSQL_ROOT_PW
if either is set, and prompted for otherwise -- <HOST> being the host with every
non-alphanumeric character folded to '_' and uppercased, so dronenet-tw-2 is
$AVILON_MYSQL_ROOT_PW_DRONENET_TW_2_AVILON_IO. That is how an unattended run
registers at all: the update service exports the manifest's install.env into the
deploy script it runs. Never passed as an argument -- an argument is visible in
`ps`. With no terminal and no variable set, the host is reported unregistered
rather than the script dying on a closed stdin, and an environment password that
the server rejects drops through to the prompt instead of being retried forever.

-i p2p on its own skips registration entirely, mqtt2 included -- that gate is
about having a route off-aircraft at all. Provisioning a dual-broker unit with
-i p2p and a hand-edited config.yaml leaves both servers without credentials;
-2 is the flag that says there is a second broker, and it registers.

A failure on one host is reported and the remaining hosts still run, so a bad
password on the second broker cannot undo a primary registration that already
committed. On a terminal each failure is offered a retry, since a mistyped root
password and a server that is not up yet are both fixable on the spot and
everything else is already written by then. Skipping is explicit, and the script
exits non-zero naming the hosts left unregistered.
""".format(region=config_profile.DEFAULT_REGION,
           profiles=', '.join(config_profile.list_profiles()) or '(none)')

parser = argparse.ArgumentParser(
    description="Provision this RB5 unit: read identity from the FCU, write config.yaml and config.ini, and register the unit on each broker's auth DB.",
    epilog=EPILOG,
    formatter_class=argparse.RawDescriptionHelpFormatter)
# Both default to None so "no flags at all" is distinguishable from "-i wifi",
# which is what selects the deployment menu below. The old default of "wifi"
# made those two cases identical.
parser.add_argument("-i", "--interface", choices=["wwan", "wifi", "p2p"], default=None, help="written to config.yaml as internet.type: the link whose RSSI the UI displays. On this flag path it also gates auth-DB registration (p2p registers nothing). Default: wifi. Passing this or -s skips the deployment menu")
parser.add_argument("-s", "--server", help="server profile for the primary broker (mqtt); see config_templates/servers/. Defaults to 'p2p' -- the primary broker is the p2p local server on every interface. Passing this or -i skips the deployment menu, and a flag-driven run never writes mqtt2: add or retarget it from the menu, or by editing config.yaml on the device")
parser.add_argument("-2", "--server2", default=None, help="server profile for the second broker (mqtt2), which is what menu mode 3 writes. Passing it makes a flag-driven run the dual-telemetry shape: mqtt stays the -s primary, media and the auth DB follow this profile, and it is registered. Without it a flag-driven run leaves mqtt2 alone, as it always has")
parser.add_argument("--mode", choices=["p2p", "external", "dual"], default=None, help="the deployment menu's mode answer as a flag: p2p = menu 1 (p2p only), external = menu 2 (-s NAME, external only), dual = menu 3 (-2 NAME, p2p + external). With it the run takes the menu's branch exactly -- p2p and external disable an mqtt2 already in config.yaml and write enableHost2: false, dual writes mqtt2 -- and every answer the menu would ask must be passed; a missing or contradicting one is an error before anything is written. Without it -i/-s/-2 keep their older flag behaviour")
parser.add_argument("--dual-camera", choices=["on", "off"], default=None, help="whether video also goes to the second profile's media host (camera-app enableHost2). With -2 it defaults to off, the answer that keeps the uplink carrying telemetry alone. Without -2 only 'off' is accepted: it writes enableHost2: false and keeps the host2 line, like the single-broker menu modes; 'on' there has no host2 to aim at and is an error. Omitted without -2, the camera's host2 lines stay untouched")

# The dead `try: args = parser.parse_args() except argparse.ArgumentError` that
# stood here is gone. argparse raises SystemExit on a bad argument, never
# ArgumentError, so the fallback could not fire -- and it hardcoded
# interface="wifi", which would have silently bypassed the menu if it ever had.
args = parser.parse_args()


def prompt_choice(title, options):
    """Numbered menu; returns the index chosen. Reprompts until the input is valid."""
    print("")
    print(title)
    for number, (label, detail) in enumerate(options, 1):
        print("  %d. %-16s %s" % (number, label, detail))
    while True:
        try:
            raw = input("Select [1-%d]: " % len(options)).strip()
        except EOFError:
            # No tty: someone piped or nohup'd this. Failing with the way out
            # beats looping on an empty read or silently picking a default that
            # rewrites their brokers.
            sys.exit("deployment menu needs a terminal; re-run with -i/-s instead (see --help)")
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return int(raw) - 1
        print("Enter a number between 1 and %d." % len(options))


def prompt_text(label, default):
    """Free-text prompt showing the current value; empty input keeps it."""
    try:
        raw = input("  %s [%s]: " % (label, default)).strip()
    except EOFError:
        sys.exit("deployment menu needs a terminal; re-run with -i/-s instead (see --help)")
    return raw or default


# Per-site values entered at the menu, keyed by profile name, merged over the
# file whenever that profile is loaded. Kept out of the yaml because they belong
# to this unit's install, not to the repo.
profile_overrides = {}


def load_profile(name):
    """config_profile.load_profile plus anything the operator typed for it."""
    profile = config_profile.load_profile(name)
    profile.update(profile_overrides.get(name, {}))
    return profile


def prompt_site_details(name, profile):
    """Ask for the values a site_specific profile can only hold an example of.

    A site local server sits at a different address at every install and its CA
    is copied onto the unit by hand, so the profile file cannot know either.
    Shipping the example as though it were a default is what made first-time
    provisioning write an unreachable broker into config.yaml and then fail
    MySQL registration against that same wrong host.
    """
    print("")
    print("Profile '%s' is site-specific: the file holds an example, not this site's values." % name)
    overrides = {'host': prompt_text("Server address", profile.get('host', ''))}

    # media_host is prompted separately only when it is not simply the broker
    # box; on a site server one machine normally serves both.
    if profile.get('media_host') == profile.get('host'):
        overrides['media_host'] = overrides['host']
    else:
        overrides['media_host'] = prompt_text("Media/janus host", profile.get('media_host') or overrides['host'])

    if profile.get('self_sign_certificate'):
        ca = prompt_text("CA certificate path", profile.get('self_sign_certificate_path', ''))
        overrides['self_sign_certificate_path'] = ca
        if not os.path.exists(ca):
            # Not fatal: the operator may well copy the CA across after
            # provisioning. Fatal-looking, though, because a missing CA fails
            # the TLS handshake at runtime with a much less obvious error.
            print("  WARNING: %s does not exist on this unit." % ca)
            print("  Copy the server's CA there before starting services, or the broker will not connect.")
    return overrides


def check_reachable(host, port, what):
    """Warn early if a host is not answering, rather than at the end of a long run.

    Registration is the last thing this script does, minutes after the FCU
    exchange, so a server that is down or mistyped used to surface only after
    all that waiting. A three-second TCP probe up front turns that into an
    immediate question. Advisory only -- a firewall that drops 3306 is not proof
    the server is wrong.
    """
    try:
        sock = socket.create_connection((host, port), timeout=3)
    except (socket.error, OSError) as e:
        print("")
        print("WARNING: cannot reach %s at %s:%d (%s)" % (what, host, port, e))
        print("Provisioning will continue; registration at the end will fail if it stays unreachable.")
        return False
    sock.close()
    print("%s at %s:%d is reachable." % (what, host, port))
    return True


def choose_deployment():
    """Ask for the deployment shape. Returns (rssi_source, primary, secondary).

    The first value lands in config.yaml as internet.type: the link whose RSSI
    the UI displays (p2p, wifi or wwan), not a routing choice.

    The three modes are the shapes units are actually built in, which the two
    flags express only indirectly: -i and -s are orthogonal, but "p2p only" and
    "p2p + external" differ in mqtt2 rather than in either flag. Asked up front,
    before the FCU serial exchange, so the operator can answer and walk away
    rather than being stopped again later.
    """
    externals = [name for name in config_profile.list_profiles() if name != 'p2p']
    if not externals:
        sys.exit("no external server profiles in config_templates/servers/; cannot offer a menu")

    mode = prompt_choice("Deployment mode:", [
        ("p2p only",       "on-aircraft link only; no external server, nothing registered"),
        ("external only",  "one global or site broker; no p2p telemetry"),
        ("p2p + external", "p2p primary plus the external server as mqtt2 (dual telemetry)"),
    ])
    if mode == 0:
        # No uplink to measure, so the RSSI source is not asked: the p2p radio
        # is the only link there is.
        return 'p2p', 'p2p', None

    labels = []
    for name in externals:
        profile = config_profile.load_profile(name)
        if profile.get('site_specific'):
            labels.append((name, "site server -- asks for the address"))
        elif name == config_profile.DEFAULT_REGION:
            labels.append((name, "default region"))
        else:
            labels.append((name, ""))
    server = externals[prompt_choice("External server profile:", labels)]

    profile = config_profile.load_profile(server)
    if profile.get('site_specific'):
        profile_overrides[server] = prompt_site_details(server, profile)

    # internet.type is not routing -- it picks which link's RSSI the UI
    # displays. All three links can be present on an external-mode unit, so all
    # three are offered; registration is gated by the mode above, not by this.
    interface = ('p2p', 'wifi', 'wwan')[prompt_choice("RSSI display source:", [
        ("p2p",  "signal of the on-aircraft p2p link"),
        ("wifi", "signal of the wifi uplink"),
        ("wwan", "signal of the cellular uplink"),
    ])]

    # The external server is also the auth DB, so probe it now rather than after
    # the FCU exchange. 3306 is MySQL: this is the connection register_device()
    # will make at the very end.
    check_reachable(load_profile(server)['host'], 3306, "MySQL auth DB")

    if mode == 1:
        return interface, server, None
    return interface, 'p2p', server


def janus_host_of(profile):
    """Where this profile's video goes: its media host, or the broker itself.

    A profile that names no media_host serves janus from the broker box -- the
    p2p local server is the one that matters here.
    """
    return profile.get('media_host') or profile['host']


def choose_dual_camera():
    """Ask whether video goes to both janus hosts. Returns a bool.

    Only asked in mode 3, which is the only shape with a second host to stream
    to. The answer is independent of mqtt2 on purpose: the uplink cost of a
    second video stream is nothing like a second telemetry connection, so the
    two get separate answers rather than one mode deciding both.
    """
    return prompt_choice("Dual camera streaming:", [
        ("enabled",  "video to both janus hosts (enableHost2: true)"),
        ("disabled", "video to the p2p local server only; host2 is kept, not deleted"),
    ]) == 0


# A flag-driven run keeps exactly its old behaviour, including never writing
# mqtt2 -- shell/fmu_internet_setup.sh and the README both drive this by flag.
# The menu only takes over when nothing was passed, which today is
# system_init.sh:7, an operator sitting at the unit.
from_menu = args.interface is None and args.server is None and args.mode is None
# Menu modes 1 and 2 (and --mode p2p/external) mean one broker: an mqtt2 left
# in config.yaml -- by an earlier provisioning, or by an fmu-core bundle that
# ships its own config.yaml -- is disabled, not left running against the mode.
single_broker = False


def check_mode_args():
    """Validate a --mode run: every menu answer present, none contradicting.

    Called before the FCU exchange and before any file is written, so an
    update bundle with an incomplete install.env fails with nothing touched.
    Returns (interface, primary, secondary, dual_camera) as the menu would.
    """
    errors = []
    server = args.server
    if args.mode == 'p2p':
        if args.interface not in (None, 'p2p'):
            errors.append("--mode p2p shows the p2p link's RSSI; -i must be p2p or omitted")
        if server not in (None, 'p2p'):
            errors.append("--mode p2p has no external server; -s must be p2p or omitted")
        if args.server2:
            errors.append("--mode p2p has no second broker; drop -2")
        if args.dual_camera == 'on':
            errors.append("--mode p2p has no host2; --dual-camera must be off or omitted")
        result = ('p2p', 'p2p', None, False)
    elif args.mode == 'external':
        if not server or server == 'p2p':
            errors.append("--mode external needs -s NAME, an external server profile")
        if args.interface is None:
            errors.append("--mode external needs -i p2p|wifi|wwan (the RSSI display source)")
        if args.server2:
            errors.append("--mode external has one broker; drop -2")
        if args.dual_camera == 'on':
            errors.append("--mode external has no host2; --dual-camera must be off or omitted")
        result = (args.interface, server, None, False)
    else:  # dual
        if not args.server2 or args.server2 == 'p2p':
            errors.append("--mode dual needs -2 NAME, an external server profile")
        if server not in (None, 'p2p'):
            errors.append("--mode dual keeps the p2p primary; -s must be p2p or omitted")
        if args.interface is None:
            errors.append("--mode dual needs -i p2p|wifi|wwan (the RSSI display source)")
        if args.dual_camera is None:
            errors.append("--mode dual needs --dual-camera on|off")
        result = (args.interface, 'p2p', args.server2, args.dual_camera == 'on')
    known = config_profile.list_profiles()
    for flag, name in (('-s', server), ('-2', args.server2)):
        if name and name not in known:
            errors.append("%s %s: no such profile in config_templates/servers/ (%s)" % (flag, name, ', '.join(known)))
    if errors:
        # Exit 2, argparse's own code for a bad command line: deploy_with_p2p_init.sh
        # fails the update on it, where any other non-zero exit is only a warning.
        print("fmu_init.py --mode %s: nothing written\n  " % args.mode + "\n  ".join(errors), file=sys.stderr)
        sys.exit(2)
    return result


if args.mode:
    # The menu, answered by flag. The update service runs this with no
    # terminal, so the bundle's manifest names the mode itself rather than
    # leaving it to be inferred from which flags happen to be present.
    args.interface, primary_name, secondary_name, dual_camera = check_mode_args()
    single_broker = secondary_name is None
    # The menu's registration rule: the mode decides, not the RSSI source.
    registers = primary_name != 'p2p' or secondary_name is not None
    for name in (primary_name, secondary_name):
        if name and config_profile.load_profile(name).get('site_specific'):
            print("WARNING: profile '%s' is site-specific and --mode does not prompt;" % name)
            print("config.yaml will get the example address from its file. Run with no flags to enter it.")
    if registers:
        check_reachable(load_profile(secondary_name or primary_name)['host'], 3306, "MySQL auth DB")
elif from_menu:
    args.interface, primary_name, secondary_name = choose_deployment()
    single_broker = secondary_name is None
    # Modes 1 and 2 have one media host, so there is nothing to ask: the
    # single-broker rule below writes enableHost2: false as it always did.
    dual_camera = choose_dual_camera() if secondary_name else False
    # The menu's interface answer is only the RSSI display source, so it cannot
    # gate registration: an external-mode unit displaying the p2p link's RSSI
    # still needs credentials on its server. The mode decides -- exactly the
    # "auth DB registered" column of the menu table in --help.
    registers = primary_name != 'p2p' or secondary_name is not None
else:
    args.interface = args.interface or 'wifi'
    primary_name = args.server or 'p2p'
    # -2 is the whole reason menu mode 3 is reachable without a terminal: the
    # update service runs service/deploy_with_p2p_init.sh with no tty, so every
    # answer the menu used to ask for has to arrive as a flag. Absent, this path
    # keeps its old contract exactly -- mqtt2 untouched, host2 untouched.
    secondary_name = args.server2
    if secondary_name:
        # Same defaulting as the menu's mode 3: the second broker is the
        # external one, so the primary stays on the p2p local server unless -s
        # says otherwise.
        dual_camera = args.dual_camera == 'on'
    else:
        if args.dual_camera == 'on':
            sys.exit("--dual-camera on needs -2: without a second profile there is no host2 to aim at")
        # 'off' is the single-broker menu modes' answer arriving as a flag:
        # enableHost2: false, host2 line kept. It exists so a p2p-only update
        # bundle can switch the second stream off on a unit that was earlier
        # provisioned dual -- otherwise None, "leave host2/enableHost2 alone",
        # exactly as this path leaves mqtt2 alone.
        dual_camera = False if args.dual_camera == 'off' else None
    # Flag path keeps its old contract on -i: p2p means no route off-aircraft,
    # so nothing is registered. -2 overrides that the same way the menu's mode
    # does -- a unit with a second broker needs credentials on it whichever
    # link's RSSI the UI happens to display.
    registers = secondary_name is not None or args.interface != 'p2p'
    # -s or -2 names a site_specific profile: no prompt happens on this path, so
    # config.yaml would get the example address out of the file. Warned rather
    # than prompted for, because the flag path has to stay non-interactive --
    # fmu_internet_setup.sh and the update service both drive it unattended.
    for flag, name in (('-s', primary_name), ('-2', secondary_name)):
        if name and config_profile.load_profile(name).get('site_specific'):
            print("WARNING: profile '%s' is site-specific, and %s does not prompt." % (name, flag))
            print("config.yaml will get the example address from its file, which is probably not this site's.")
            print("Run with no flags to enter the real address and CA path.")
    if secondary_name:
        # The menu probes the external server before the FCU exchange so an
        # unreachable one is a question now rather than a failed registration
        # minutes later. Unattended there is nobody to ask, but the line still
        # earns its place in the update service's log: it is the difference
        # between "the password is wrong" and "the server was never reachable".
        check_reachable(load_profile(secondary_name)['host'], 3306, "MySQL auth DB")

config_file='/home/avilon/fmc_rpi_scripts/config.ini'
if not os.path.exists(config_file):
    # One template, generated rather than chosen. The four old templates differed
    # only in [server], and brokers no longer come from here at all -- so there is
    # nothing left to pick between. Provisioning stays non-interactive, which
    # matters because shell/fmu_internet_setup.sh runs the no_request variant
    # unattended; a prompt there would hang the boot.
    template = '/home/avilon/fmc_rpi_scripts/config_templates/conf_template.ini'
    shutil.copy(template, config_file)
    print("No config.ini detected; generated from config_templates/conf_template.ini")
    # [server] is long gone from the template -- brokers come from the server
    # profiles now. avicon_port is the one value here nothing else can guess.
    print("Check [fmu_info] avicon_port matches this unit's FCU serial port.")


# Init indoor START
print("Initializing indoor config...")
indoor_setting_template = "/home/avilon/fmc_rpi_scripts/indoor_config/setting_template.json"
indoor_setting_template_to = '/home/avilon/fmc_rpi_scripts/indoor_config/setting.json'
if os.path.exists(indoor_setting_template_to):
    #test file empty
    with open(indoor_setting_template_to, encoding='utf-8') as file:
        if len(file.read())==0:
            print("Detect empty config file. Try to fix it...")
            shutil.copy(indoor_setting_template, indoor_setting_template_to)
            print("Overwrite indoor config done.")
        else:
            print("indoor setting already exist, skip.")
else:
    shutil.copy(indoor_setting_template, indoor_setting_template_to)
# Init indoor END

# Init configure lines End

config = configparser.ConfigParser()
config.read('/home/avilon/fmc_rpi_scripts/config.ini')

packet = avilink.AviLinkPacket()
avi = avilink.Monitor()

packet_mq = avilink.AviLinkPacket()
avi_mq = avilink.Monitor()


# Load the YAML file
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r', encoding='utf-8') as file:
    data = yaml.safe_load(file)

# Access the value on line 11 (/dev/ttyUSB1)
port_value = config['fmu_info']['avicon_port']

# Print the result
print(port_value)

with serial.Serial(port_value, 460800) as ser:

    got_heartbeat = False
    while not got_heartbeat:

        bs = ser.read(ser.in_waiting)
        for b in bs:
            if avi.decode(packet, b) == True:
                if packet.op == avilink.AVILINK_OPERATION_BROADCAST:
                    if packet.id == avilink.AVILINK_HEARTBEAT_PKT_ID:
                        print("got heartbeat")

                        system_time, state,  error, uav_type= avi.decode_heartbeat(packet) 

                        print("heartbeat state:",system_time, state,  error, uav_type)
                        got_heartbeat = True

    param_id = 0
    param_type = 4
    ack = 0
    _payload,length = avi.pack_cmd_request_fc_ver_and_id(avilink.AVILINK_COMPONENT_ID_APP, 1 )
    print(_payload)
    ser.write(_payload)
    start_time = 0

    got_fc_ver_resp = False
    while not got_fc_ver_resp :

        if (time.time() - start_time ) >0.05:
            start_time = time.time()
            ser.write(_payload)
            print("resending...")

        bs = ser.read(ser.in_waiting)
        for b in bs:
            if avi.decode(packet, b) == True:
                # print("got it",packet)
                if packet.op == avilink.AVILINK_OPERATION_RESPONSE:
                    
                    if packet.id == avilink.AVILINK_CMD_REQUEST_FC_VER_AND_ID:
                        print(binascii.hexlify(packet.payload))
                        print("got fc version")
                        firmware_ver = []
                        core_id = []
                        display_id = []
                        ack,firmware_ver,boot_ver,core_id,display_id= avi.decode_resp_request_fc_ver_and_id(packet) 
                        print("ack:", ack)
                        print("firmware_ver:",firmware_ver )
                        print("boot ver:",boot_ver)
                        print("core_id:", binascii.hexlify(core_id) )
                        print("display_id:",binascii.hexlify(display_id) )
                        
                        try:
                            firmware_ver_str  = firmware_ver.decode('utf-8')
                            boot_ver_str  = boot_ver.decode('utf-8')
                            print("firmware_ver:",firmware_ver_str )
                            print("boot ver:",boot_ver_str)
                        except:
                            firmware_ver_str  = "bootloader"
                            boot_ver_str  = "bootloader"
                        
                        display_id_int  = int.from_bytes( display_id, byteorder='little', signed=False )
                        core_id_int  = int.from_bytes( core_id, byteorder='little', signed=False )
                        print("order is LSB")
                        print("core id(hex):", hex(core_id_int),"len:",len(core_id))
                        print("core id(base10):", core_id_int)
                        print("core id(base36):", base.base36encode(core_id_int))
                        print("core id(base36 numpy)", base_repr(core_id_int, 36))
                        print("display id(hex):", hex(display_id_int),"len:",len(display_id))
                        print("display id(base10):", display_id_int)
                        print("display id(base36):", base.base36encode(display_id_int))
                        print("display id(numpy base36):", base_repr(display_id_int, 36))

                        got_fc_ver_resp = True





config['fc_info']['displaySerial36'] = base.base36encode(display_id_int)
if config['fmu_info'].getint('telemetry_code') > 3:
    config['fc_info']['displaySerial10'] = str(int(display_id_int/100000))
else:
    config['fc_info']['displaySerial10'] = str(int(display_id_int))
config['fc_info']['coreSerial36'] = base.base36encode(core_id_int)
config['fc_info']['coreSerial10'] =  str(core_id_int)
config['fc_info']['firmwareVer'] = firmware_ver_str
config['fc_info']['bootVer'] = boot_ver_str
# overwrite the fcu info



# replace yaml file 
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r', encoding='utf-8') as file:
    data = yaml.safe_load(file)
# internet.type: the link whose RSSI the UI displays (p2p, wifi or wwan).
data['internet']['type'] = args.interface

# primary_name/secondary_name were settled up front, by flag or by menu. On the
# flag path the primary is the p2p local server unless -s says otherwise -- the
# link is always there and telemetry stays on-aircraft.
primary = load_profile(primary_name)
config_profile.apply_primary(data, primary)

if secondary_name:
    secondary = load_profile(secondary_name)
    config_profile.apply_secondary(data, secondary)
elif single_broker:
    # "p2p only" and "external only" mean one broker, so an mqtt2 left over from
    # a previous run would quietly contradict the mode just chosen. Disabled
    # rather than deleted, so the host survives to be switched back on.
    secondary = None
    config_profile.disable_secondary(data)
else:
    # Flag-driven: mqtt2 is the operator's, untouched either way.
    secondary = None

# Media follows the far end of the link, not the primary broker. With a second
# broker it goes there; otherwise to the -s server, or to the p2p host on -i p2p,
# or to the hardcoded default region when the primary is p2p and so has no media
# host reachable off-aircraft. In single-broker modes this value is also the
# camera-app janus host; in dual mode the camera splits instead -- primary
# janus on the p2p local server, host2 here (see the janus block below).
if secondary:
    media_profile = secondary
elif args.interface == 'p2p' or primary_name != 'p2p':
    media_profile = primary
else:
    media_profile = load_profile(config_profile.DEFAULT_REGION)
config_profile.apply_media(data, media_profile.get('media_host'))

# The camera's dual-janus block follows the same rules as mqtt2, plus the
# menu's dual camera streaming answer. With a second broker the primary stream
# stays on the p2p local server, next to the p2p broker, whether or not the
# second one runs -- so turning it off leaves video where an operator standing
# at the aircraft can see it, instead of moving it to the far end of the
# uplink. host2 carries the external deployment's media host when it is on, and
# is left as it stands when it is off, so enableHost2 alone switches it back.
# Single-broker menu modes flip enableHost2 off without forgetting the host --
# the disable_secondary() move -- as does a flag-driven run passing
# --dual-camera off; a flag-driven run without it touches neither line.
if secondary:
    janus_host = janus_host_of(primary)
    janus_host2 = janus_host_of(secondary) if dual_camera else None
    janus_enable2 = bool(dual_camera)
else:
    janus_host = data['media']['host']
    janus_host2 = None
    # dual_camera is False from the menu or from --dual-camera off, None when
    # a flag-driven run said nothing about it.
    janus_enable2 = None if dual_camera is None else False

print("mqtt  <- server profile %s (%s)" % (primary_name, primary['host']))
if secondary:
    print("mqtt2 <- server profile %s (%s)" % (secondary_name, secondary['host']))
elif single_broker:
    print("mqtt2 disabled (single-broker mode; any host already in config.yaml is kept)")
else:
    print("mqtt2 config untouched (hand-edited in config.yaml; a flag-driven run never writes it), but it is registered on the auth DB below if present")
print("media <- %s" % data['media']['host'])
if secondary and dual_camera:
    print("janus <- %s, host2 <- %s (dual camera streaming on)" % (janus_host, janus_host2))
elif secondary:
    print("janus <- %s; dual camera streaming off, enableHost2: false (the host2 address is kept for switching back on)" % janus_host)
elif single_broker:
    print("janus <- %s; host2 disabled (single-broker mode; its host in the camera configs is kept)" % janus_host)
elif dual_camera is False:
    print("janus <- %s; host2 disabled (--dual-camera off; its host in the camera configs is kept)" % janus_host)
else:
    print("janus <- %s; host2/enableHost2 untouched (a flag-driven run without --dual-camera never writes them)" % janus_host)

data['fc_info']['port'] = config['fmu_info']['avicon_port']
print("RSSI display source (internet.type) <- %s" % args.interface)


with open('/home/avilon/fmc_rpi_scripts/config.ini', 'w', encoding='utf-8') as configfile:
    config.write(configfile)

def trailing_comment(value_text):
    """The `# ...` at the end of a value line, when it really is a comment.

    A rewritten line keeps whatever was documented on it. Skipped when the #
    sits inside a quoted value, which is what the quote parity check is for --
    crude, but the alternative is a yaml parser, and a parser is what this
    function exists to avoid.
    """
    marker = value_text.find('#')
    if marker <= 0 or not value_text[marker - 1].isspace():
        return ''
    before = value_text[:marker]
    if before.count('"') % 2 or before.count("'") % 2:
        return ''
    return '  ' + value_text[marker:].strip()


def patch_yaml_section(path, section, updates):
    """Rewrite scalar keys inside one top-level yaml section, matching by key.

    The camera configs are edited as text rather than loaded and dumped,
    because their comments are content: the commented-out alternates
    (# cameraSource: "V4L2", the thermal resolutions, the IMX577 frame sizes)
    are how the next person switches a unit over. A yaml.dump round trip drops
    every one of them -- 23 lines in config_oak_down.yaml alone -- along with
    the quoting and the blank lines, which is what made a freshly provisioned
    unit's config unrecognisable next to the checkout it came from.
    ruamel.yaml would round-trip comments and all, but it is not installed on
    the units.

    Fixed line numbers used to do this job, and the janus block's layout
    differs between files -- config_oak_down.yaml keeps the RTP forwarder
    above the dual-host block, the others below it -- so a line number aimed
    at one layout writes into the middle of the other. The key is the anchor
    instead, which makes the layout irrelevant. Nothing this function is not
    given a key for is touched, byte for byte.

    Keys found in the section are rewritten in place, every occurrence, so a
    duplicated key cannot keep a stale value (yaml readers take the last one).
    A rewritten line keeps its own indentation and its trailing comment. Keys
    not found are appended at the section's end -- a config predating the
    dual-janus block still comes out valid.
    """
    # Explicit utf-8, here and on every open() in this file: the update service
    # runs us under systemd with no locale, where python 3.6 defaults to ascii,
    # and the camera-app configs carry non-ascii comments ('→').
    with open(path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    start = next((i for i, line in enumerate(lines)
                  if line.rstrip() == section + ':'), None)
    if start is None:
        print("WARNING: no '%s:' section in %s; left untouched" % (section, path))
        return

    # The section runs until the next top-level key: the first non-blank line
    # not indented under the header.
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].strip() and not lines[i][0] in ' \t'), len(lines))

    section_indent = None
    written = set()
    for i in range(start + 1, end):
        line = lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith('#') or ':' not in stripped:
            continue
        indent = line[:len(line) - len(line.lstrip())]
        if section_indent is None:
            section_indent = indent
        # Only the section's own keys. A nested block -- landing_fsm: in the
        # fmu-core config, and any the camera app grows -- can carry the same
        # name one level down, where it means something else.
        if indent != section_indent:
            continue
        key, _, value_text = stripped.partition(':')
        key = key.strip()
        if key in updates:
            lines[i] = "%s%s: %s%s\n" % (indent, key, updates[key],
                                         trailing_comment(value_text))
            written.add(key)

    missing = [key for key in updates if key not in written]
    if missing:
        # Append after the section's last non-blank line, keeping any blank
        # separator between this section and the next one where it was. Every
        # key of a block mapping has to sit at one indentation, so this copies
        # the section's rather than assuming two spaces.
        insert_at = next(i for i in range(end - 1, start, -1) if lines[i].strip()) + 1
        lines[insert_at:insert_at] = ["%s%s: %s\n" % (section_indent or '  ', key,
                                                     updates[key])
                                      for key in missing]

    with open(path, 'w', encoding='utf-8') as f:
        f.writelines(lines)


# Write the janus section of a camera-app config.yaml.
# host2/enableHost2 mirror mqtt2's rules: menu mode 3 writes both, the
# single-broker menu modes write only "enableHost2: false" so the host line
# survives to be switched back on, and a flag-driven run (enable2=None)
# touches neither.
def write_janus_config(path, user_id, display_name, common_id, host,
                       host2=None, enable2=None):
    if not os.path.exists(path):
        return
    # primary janus host
    updates = {
        'userID':      user_id,
        'host':        host,
        'displayName': display_name,
        'room':        common_id,
        'secret':      common_id,
        'pin':         common_id,
    }
    # second janus host
    if enable2 is not None:
        updates['enableHost2'] = 'true' if enable2 else 'false'
    if enable2 and host2:
        updates['host2'] = host2
    updates.update({
        'userID2':      user_id,
        'displayName2': display_name,
        'room2':        common_id,
        'secret2':      common_id,
        'pin2':         common_id,
    })
    patch_yaml_section(path, 'janus', updates)

serial10 = config['fc_info']['displaySerial10']

# config.yaml / config_cam1.yaml : primary camera, no id suffix
write_janus_config('/home/avilon/camera-app/cmd/rb5/config.yaml',
                   serial10, serial10, serial10, janus_host,
                   janus_host2, janus_enable2)
write_janus_config('/home/avilon/camera-app/cmd/rb5/config_cam1.yaml',
                   serial10, serial10, serial10, janus_host,
                   janus_host2, janus_enable2)
# config_cam2.yaml / config_thermal.yaml : second stream, userID +"2", displayName +"-2"
write_janus_config('/home/avilon/camera-app/cmd/rb5/config_cam2.yaml',
                   serial10 + "2", serial10 + "-2", serial10, janus_host,
                   janus_host2, janus_enable2)
write_janus_config('/home/avilon/camera-app/cmd/rb5/config_thermal.yaml',
                   serial10 + "2", serial10 + "-2", serial10, janus_host,
                   janus_host2, janus_enable2)
write_janus_config('/home/avilon/camera-app/cmd/rb5/config_oak_down.yaml',
                   serial10 + "2", serial10 + "-2", serial10, janus_host,
                   janus_host2, janus_enable2)

# The v4l2/itl612 apps have a single-host janus block: primary keys only, so
# nothing here can insert *2 keys their configs never declared.
for v4l2_streaming_path in ('/home/avilon/camera-app-v4l2/cmd/rb5/config.yaml',
                            '/home/avilon/camera-app-itl612/cmd/rb5/config.yaml'):
    if os.path.exists(v4l2_streaming_path):
        patch_yaml_section(v4l2_streaming_path, 'janus', {
            'userID':      serial10 + "2",
            'host':        data['media']['host'],
            'displayName': serial10 + "-2",
            'room':        serial10,
            'secret':      serial10,
            'pin':         serial10,
        })

with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'w', encoding='utf-8') as file:
    # sort_keys=False for the same reason as the camera configs: the file comes
    # back out in the order it was read, instead of alphabetized on every run.
    yaml.dump(data, file, default_flow_style=False, sort_keys=False)


# os.system('sudo systemctl start mqtt_avicon.service')	
# os.system('sudo systemctl restart 4g_online.service')	
# Register to server
deviceName = 'avicon'+config['fc_info']['displaySerial36']
pw = config['fc_info']['coreSerial36']
hash_pw = hp.make_hash(pw)
print (deviceName, pw, hash_pw, data['mqtt']['host'])

MYSQL_PW_ENV = 'AVILON_MYSQL_ROOT_PW'


def mysql_password_from_env(auth_db_host):
    """This host's root password out of the environment, or (None, None).

    The update service runs the deploy script with no terminal, so getpass() has
    nothing to read from and provisioning would stop one step short of being
    registered. The password arrives in the environment instead -- from the
    update bundle's manifest (install.env), which the service exports into the
    script it runs -- and never as an argument, which would put it in `ps` and
    in the shell history of anyone reproducing the run by hand.

    Per-host first, because the two auth DBs in a dual-broker unit are separate
    deployments and need not share credentials; the bare name is the fallback
    for the common case where they do, or where there is only one. The suffix is
    the host with every non-alphanumeric character folded to '_', uppercased:

      dronenet-tw-2.avilon.io  ->  AVILON_MYSQL_ROOT_PW_DRONENET_TW_2_AVILON_IO
    """
    suffix = ''.join(c if c.isalnum() else '_' for c in auth_db_host).upper()
    for name in ('%s_%s' % (MYSQL_PW_ENV, suffix), MYSQL_PW_ENV):
        value = os.environ.get(name)
        if value:
            return value, name
    return None, None


def register_device(auth_db_host, mysql_password):
    """Create this unit's broker credentials and ACLs on one server's MySQL.

    Every broker the unit talks to authenticates against its own mqttauth
    database, so the same user/ACL rows have to exist on each of them -- a
    device registered only on the primary's server is rejected by the second
    broker. The rows are identical everywhere: the username is derived from the
    FCU display serial and the topics are not server-specific.
    """
    cnx_avilon = mysql.connector.connect(user='root', password=mysql_password, host=auth_db_host)
    cursor_avilon = cnx_avilon.cursor()

    sql = "DELETE FROM mqttauth.users WHERE (username = '%s')" % (deviceName)
    cursor_avilon.execute(sql)
    sql = "INSERT INTO mqttauth.users (username, pw) VALUES ('%s', '%s');" % (deviceName, hash_pw)
    cursor_avilon.execute(sql)

    sql = "DELETE FROM mqttauth.acls WHERE (username = '%s')" % (deviceName)
    cursor_avilon.execute(sql)
    sql = "INSERT INTO mqttauth.acls (username, topic) VALUES ('%s', 'rtk/#');" % (deviceName)
    cursor_avilon.execute(sql)
    sql = "INSERT INTO mqttauth.acls (username, topic) VALUES ('%s', 'Security/system_info/time/#');" % (deviceName)
    cursor_avilon.execute(sql)
    sql = "INSERT INTO mqttauth.acls (username, topic) VALUES ('%s', 'Security/%s/mqtt_server/avilink/#');" % (deviceName, deviceName)
    cursor_avilon.execute(sql)
    sql = "INSERT INTO mqttauth.acls (username, topic) VALUES ('%s', 'Security/mqtt_server/%s/avilink/#');" % (deviceName, deviceName)
    cursor_avilon.execute(sql)

    sql = "SELECT * FROM avilon.Device WHERE (SerialNumber = '%s');" %(deviceName)
    cursor_avilon.execute(sql)

    result = cursor_avilon.fetchone()

    if result == None:
        print("add drone to MySQL Device Table")
        sql = "INSERT INTO avilon.Device (SerialNumber) VALUES ('%s');" % (deviceName)
        cursor_avilon.execute(sql)
    else:
        print("No need to add drone to MySQL avilon.Device table")
    cnx_avilon.commit()
    cursor_avilon.close()
    cnx_avilon.close()


if registers:
    # The primary's auth DB lives on the global server, not on whatever mqtt
    # points at -- the p2p broker has no mqttauth database. Previously this
    # reused config.ini's [server] dronenet, which happened to be the same
    # value; now that config.ini holds no server settings it comes from the
    # same region profile media uses, so the two cannot drift apart.
    auth_db_hosts = [media_profile['host']]

    # mqtt2 comes from menu mode 3 or a hand edit of config.yaml -- either way a
    # broker the unit will connect to needs the same credentials, so it gets
    # registered too. Unlike the primary, its auth DB is the broker host itself:
    # nothing else names that deployment. The skip conditions mirror the runtime
    # readers (upgrade.py, vio_mission.py, rtk_rover_correction.py) -- absent,
    # disabled, or a duplicate host.
    mqtt2_config = data.get('mqtt2') or {}
    mqtt2_host = mqtt2_config.get('host')
    if not mqtt2_host:
        print("mqtt2 absent from config.yaml; registering on the primary auth DB only")
    elif not mqtt2_config.get('enable', True):
        print("mqtt2 disabled in config.yaml; skipping its auth DB")
    elif mqtt2_host in auth_db_hosts:
        print("mqtt2 host %s is already the primary auth DB; registering once" % mqtt2_host)
    else:
        auth_db_hosts.append(mqtt2_host)

    # Each host is registered independently, with its own root password -- the
    # two servers are separate deployments and need not share credentials. A
    # failure on one never aborts the others, so a typo'd password on the second
    # broker cannot undo a first registration that already committed.
    #
    # The password comes from the environment when it is there and from a prompt
    # when it is not, which is what lets one procedure serve both callers: an
    # operator at the unit types it, and the update service supplies it through
    # the manifest, having no terminal to type at.
    #
    # On a terminal a failure is offered a retry, because the two likely causes
    # at this point are both fixable on the spot: a mistyped root password, and
    # a server that is not up yet on a first-time install. Everything else is
    # already written by now, so re-running the whole script to correct one
    # password would mean sitting through the FCU exchange again. Skipping is
    # explicit rather than silent, and still exits non-zero.
    failed = []
    for auth_db_host in auth_db_hosts:
        mysql_password, env_name = mysql_password_from_env(auth_db_host)
        while True:
            print("registering %s on auth DB at %s" % (deviceName, auth_db_host))
            if env_name:
                print("using the root password in $%s" % env_name)
            elif sys.stdin.isatty():
                mysql_password = getpass("Enter MySQL root password for %s: " % auth_db_host)
            else:
                # No tty and nothing in the environment: say which variable is
                # missing rather than dying inside getpass on a closed stdin.
                # Everything except registration is written by now, so this is
                # reported like any other registration failure -- named, and
                # non-zero at the end.
                print("registration on %s SKIPPED: no terminal to prompt at and no password in the environment" % auth_db_host)
                print("set $%s (or $%s_<HOST>) in the update bundle's manifest install.env" % (MYSQL_PW_ENV, MYSQL_PW_ENV))
                failed.append(auth_db_host)
                break
            try:
                register_device(auth_db_host, mysql_password)
            except mysql.connector.Error as e:
                print("registration on %s FAILED: %s" % (auth_db_host, e))
                if env_name:
                    # The environment's password is the one that just failed and
                    # nothing can retype it, so retrying it would spin. Drop to
                    # the prompt if there is somebody there, and give up if not.
                    print("the password in $%s was rejected" % env_name)
                    env_name = None
                    if sys.stdin.isatty():
                        continue
                    failed.append(auth_db_host)
                    break
                if not sys.stdin.isatty():
                    failed.append(auth_db_host)
                    break
                if prompt_choice("Retry?", [
                        ("retry", "re-enter the password and try %s again" % auth_db_host),
                        ("skip", "leave %s unregistered and finish" % auth_db_host),
                ]) == 0:
                    continue
                failed.append(auth_db_host)
                break
            else:
                print("Adding device to MySQL ok (%s)" % auth_db_host)
                break

    if failed:
        print("")
        print("Config is written and the unit is provisioned; only registration is missing.")
        print("Once %s is reachable, re-run this script to register." % ' and '.join(failed))
        sys.exit("device registration failed on: %s" % ', '.join(failed))
