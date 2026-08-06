#!/usr/bin/env python3
"""Answer "what software is on this drone?" over MQTT.

avilon_sw_version_db owns the probing: its service/probe.py inspects every
installed module and writes ~/avilon_sw_version_db/status.json. This service
owns the wire: it reads that file, wraps the body in the telemetry envelope
avicon_next already decodes, and replies when the app asks.

    request   Security/mqtt_server/<user>/avilink/fmu_cmd/sw_version
    reply     Security/<user>/mqtt_server/avilink/fmu_cmd/sw_version

Same sub-path both ways, direction told by the segment swap -- the convention
every vio_mission.py handler already follows (:125, :276, :320, :514).

The client-side contract -- every field, the enumerations, worked examples and
the three rules a client must follow -- is doc/sw-version-mqtt-spec.md.

Reply on demand, not on a timer. The app asks and gets the reading as it
stands; nothing is retained, so a powered-off drone cannot leave a stale
verdict sitting on the broker looking current.

This side does not know what git is and never will. It does not probe, does
not judge, and does not write into the version-db directory -- that directory
has exactly one writer (probe.py), which is what makes lock-free reads safe.

The reader contract, all four rules enforced in VersionStatusReader:

  1. open once, read the whole file, then parse -- never re-open mid-parse, or
     an atomic rename can land between the two reads and mix two versions
  2. never crash on a bad file: missing, truncated, malformed, or a schema we
     do not know -> keep the last good value and carry on. A version report is
     not worth taking a service down for.
  3. publish generated_at as-is: if the probe service died, status.json is
     stale but valid, and only that timestamp reveals it
  4. write nothing into that directory -- that is what keeps "single writer" true

Ported from avilon_sw_version_db/service/read_status.py, which is the
reference implementation and stays the place the contract is specified.

    ./sw_version_publish.py             run the service
    ./sw_version_publish.py --print     print the reply and exit (no broker)
"""

import argparse
import json
import os
import ssl
import sys
import time

import paho.mqtt.client as mqtt
import yaml

CONFIG_PATH = '/home/avilon/fmu-core/cmd/rb5/config.yaml'
STATUS_PATH = '/home/avilon/avilon_sw_version_db/status.json'

PKG_ID = 'sw_version'

# Bump in lockstep with avilon_sw_version_db versionlib.STATUS_SCHEMA when a
# new copy is taken.
#
# 2: `ready` is a STRING -- null | "ok" | "warn" | "fatal" -- where it used to
#    be null | true | false. Only "ok" is a pass. Anything deciding on it must
#    compare `ready == "ok"`; `if ready:` is true for "fatal" and would present
#    a machine running the wrong software as a good one. That is why the schema
#    number moved: a reader still set to 1 rejects the file and goes visibly
#    stale instead of quietly lying. This service only forwards the body, but
#    the check is what stops a schema change reaching the app unannounced.
KNOWN_SCHEMA = 2

SYSTEM_CA = "/usr/lib/ssl/certs/ca-certificates.crt"


def log(msg):
    print('[sw_version] %s' % msg, flush=True)


class VersionStatusReader(object):
    """Reads status.json defensively and keeps the last good value."""

    def __init__(self, path=STATUS_PATH):
        self.path = path
        self._last_good = None
        self._last_error = None

    def read(self):
        """Return the newest good status dict, or None if we never got one.

        Never raises. On any failure the previous good value is returned, so a
        transient bad read cannot blank out the report.
        """
        try:
            # Rule 1: one open, one full read, then parse.
            with open(self.path, 'r') as f:
                raw = f.read()
            data = json.loads(raw)
        except (OSError, ValueError) as e:
            self._last_error = str(e)
            return self._last_good          # Rule 2

        schema = data.get('schema')
        if schema != KNOWN_SCHEMA:
            self._last_error = 'unknown schema %r (this reader speaks %d)' % (
                schema, KNOWN_SCHEMA)
            return self._last_good          # Rule 2

        self._last_error = None
        self._last_good = data
        return data

    @property
    def last_error(self):
        return self._last_error


def envelope(data):
    """Wrap a status body in the envelope avicon_next already decodes.

    `timestamp` is float epoch SECONDS, matching read_status.py in
    avilon_sw_version_db, which is the reference for this payload.

    NOTE the inconsistency this leaves, and check it before the app team
    builds: vio_mission.py's other fmu_cmd responses stamp
    base.get_utc_time() -- int(epoch * 10000), i.e. 100us units -- while the
    data/telemetry publishers use float seconds. Sharing the fmu_cmd path with
    vio_mission but not its units is a subtle trap. It is survivable because
    the load-bearing time for a reader is `generated_at` INSIDE the body (when
    the drone last probed), not this one (when it answered), but if the app
    team wants one convention across every fmu_cmd response, this is the line
    to change.

    `ack` is fixed at 0. Failure is reported inside `data` as an `error` key,
    deliberately not by moving `ack` -- vio_mission.py's handlers use ack 0
    (:121) and ack 1 (:214) both to mean success, so it carries no reliable
    meaning to overload.
    """
    return {
        'pkg_type': 'res',
        'pkg_id': PKG_ID,
        'timestamp': time.time(),
        'ack': 0,
        'data': data,
    }


def build_reply(reader):
    """The envelope to send, whether or not there is a readable status."""
    data = reader.read()
    if data is None:
        # Rule 2 taken all the way to the wire: still answer, and say why the
        # answer is empty. Silence is indistinguishable from a dead service.
        data = {'error': reader.last_error or 'no status file read yet',
                'status_path': reader.path}
    return envelope(data)


def set_tls(mq_client, broker_cfg):
    # Trust is declared per broker in config.yaml, never inferred from the host
    # being an IP or a name: a local server may be reached by IP or mDNS and
    # still ship its own CA. Mirrors fmu-core/cmd/rb5/tls.go NewTLSConfig().
    host = broker_cfg.get('host')
    if broker_cfg.get('self_sign_certificate'):
        ca_path = broker_cfg.get('self_sign_certificate_path')
        if ca_path and os.path.isfile(ca_path):
            mq_client.tls_set(ca_path)
            print('[tls %s] self-signed cert loaded from %s' % (host, ca_path))
        else:
            # fmu-core falls back to an empty CA pool here and connects anyway
            # because it sets InsecureSkipVerify; CERT_NONE is the paho equivalent.
            mq_client.tls_set(cert_reqs=ssl.CERT_NONE)
            print('[tls %s] no usable CA at %r, verification disabled' % (host, ca_path))
        mq_client.tls_insecure_set(True)
    else:
        mq_client.tls_set(SYSTEM_CA)
        print('[tls %s] public CAs (system trust store)' % host)


def on_connect(client, userdata, flags, rc):
    if rc == 0:
        try:
            client.subscribe(cmd_topic)
            log('subscribed %s' % cmd_topic)
        except Exception as e:
            log('subscribe failed: %s' % e)
    else:
        log('MQTT connect failed, rc=%s' % rc)


def on_subscribe(client, userdata, mid, granted_qos):
    log('on_subscribe: mid=%s qos=%s' % (mid, granted_qos))


def on_message(client, userdata, message):
    try:
        topic = str(message.topic)
        topicArray = topic.split('/')
        if len(topicArray) < 6:
            return
        droneSN = topicArray[2]

        if not (topicArray[3] == 'avilink' and topicArray[4] == 'fmu_cmd'
                and topicArray[5] == PKG_ID):
            return

        # Be liberal about the request body. A well-formed app sends
        # {"pkg_type":"cmd","pkg_id":"sw_version"}, but an empty payload from
        # mosquitto_pub is a legitimate way to ask too. Only an explicit
        # non-cmd pkg_type is ignored, so this can never answer its own reply.
        try:
            payload_info = json.loads(message.payload.decode('utf-8'))
            if isinstance(payload_info, dict):
                pkg_type = payload_info.get('pkg_type', 'cmd')
                if pkg_type != 'cmd':
                    return
        except (ValueError, UnicodeDecodeError):
            pass

        respPayload = json.dumps(build_reply(reader))
        # Same fmu_cmd/<name> sub-path as the request, segments swapped for the
        # return direction -- the vio_mission.py convention (:125, :276, :320).
        resTopic = 'Security/%s/mqtt_server/avilink/fmu_cmd/%s' % (droneSN, PKG_ID)

        # Reply on the broker that delivered the request, the way vio_mission.py
        # does -- a query has exactly one asker, and it is reachable on the link
        # it arrived by. upgrade.py fans its responses out to every broker;
        # that is right for an unsolicited progress event, not for an answer.
        client.publish(topic=resTopic, payload=respPayload, qos=1, retain=False)
        log('replied on %s (%d bytes)' % (resTopic, len(respPayload)))
    except Exception as e:
        log('on_message failed: %s' % e)


def start_clients(data):
    """Connect the primary broker, and the secondary if config.yaml names one.

    The dual-broker idiom, identical to vio_mission.py / upgrade.py /
    rtk_rover_correction.py. mqtt2 is skipped on three conditions -- no host,
    the same host as the primary (one broker twice is a no-op, not a second
    link), or enable explicitly falsy, defaulting to True when the key is
    absent to match the Go IsEnabled() semantics.

    Returns the list of connected clients. The primary connects unguarded so a
    broken config fails loudly and systemd restarts it; the secondary's connect
    is caught, because the secondary must never break the primary.
    """
    global cmd_topic

    mqtt_username = 'avicon' + data['fc_info']['displayserial36']
    pw = data['fc_info']['coreserial36']
    cmd_topic = 'Security/mqtt_server/%s/avilink/fmu_cmd/%s' % (mqtt_username, PKG_ID)

    server1 = data['mqtt']['host']
    port1 = data['mqtt']['port']
    log('primary broker %s:%s as %s' % (server1, port1, mqtt_username))

    client = mqtt.Client(mqtt_username + 'sw_version')
    client.username_pw_set(username=mqtt_username, password=pw)
    set_tls(client, data['mqtt'])
    client.on_message = on_message
    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.connect(server1, int(port1), keepalive=10)
    client.loop_start()

    clients = [client]

    # second mqtt service: broker from config.yaml mqtt2, skipped when absent,
    # disabled or same as server1
    mqtt2_config = data.get('mqtt2') or {}
    server2 = mqtt2_config.get('host')
    port2 = mqtt2_config.get('port', port1)
    if server2 and server2 != server1 and mqtt2_config.get('enable', True):
        client2 = mqtt.Client(mqtt_username + 'sw_version_2')
        client2.username_pw_set(username=mqtt_username, password=pw)
        set_tls(client2, mqtt2_config)
        client2.on_message = on_message
        client2.on_connect = on_connect
        client2.on_subscribe = on_subscribe
        try:
            log('secondary broker %s:%s' % (server2, port2))
            client2.connect(server2, int(port2), keepalive=10)
            client2.loop_start()
            clients.append(client2)
        except Exception as e:
            # The secondary must never break the primary.
            log('mqtt2 broker connection failed: %s' % e)

    return clients


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--status', default=STATUS_PATH)
    ap.add_argument('--config', default=CONFIG_PATH)
    ap.add_argument('--print', dest='print_only', action='store_true',
                    help='print the reply that would be sent, then exit')
    args = ap.parse_args()

    global reader
    reader = VersionStatusReader(args.status)

    if args.print_only:
        print(json.dumps(build_reply(reader), indent=2))
        if reader.last_error:
            log('note: %s' % reader.last_error)
        return 0

    log('status file %s' % args.status)
    with open(args.config, 'r') as f:
        data = yaml.safe_load(f)

    start_clients(data)

    while True:
        time.sleep(1)


if __name__ == '__main__':
    sys.exit(main())
