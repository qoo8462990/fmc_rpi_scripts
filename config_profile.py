"""Server profiles for provisioning.

A profile describes one MQTT/media server: where it is and how to trust it. The
selected profile becomes the primary broker (`mqtt`), which keeps hosts and CA
paths out of the provisioning scripts.

`mqtt2` is deliberately absent here. Provisioning never writes it -- the second
broker is whatever an operator put in config.yaml by hand, and re-running
provisioning must not touch it. A unit with no `mqtt2` block simply runs one
broker; the runtime scripts skip a `mqtt2` whose host is missing or matches
`mqtt`.

Profiles live in config_templates/servers/*.yaml and carry:

    host                        broker hostname or IP
    port                        broker port, string to match fmu-core's schema
    self_sign_certificate       true when the server presents its own CA
    self_sign_certificate_path  the CA to trust, when self-signed
    media_host                  janus/media host for this deployment
    site_specific               true when host/CA differ at every install, so
                                the file holds an example and fmu_init.py must
                                prompt for the real values

`site_specific` is metadata, not config: it is absent from _BROKER_KEYS and so
never reaches config.yaml. Set it on any profile whose address is per-install --
a site local server, not a named global region.

The keys mirror fmu-core's MQTTOptions (cmd/rb5/options.go) because config.yaml
is rewritten from that struct on any FCU packet-28: a key the struct does not
declare is silently dropped, so a profile may only project fields it knows.
"""

import os
import yaml

SERVERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           'config_templates', 'servers')

# The unit's global server when nothing selects one. Hardcoded on purpose:
# config.ini holds no server settings, so provisioning has to know a default
# region rather than read one. It supplies the media host for wwan/wifi units
# (the p2p primary has no route to a public media server) and the auth-DB host.
# Change it here, or per-run with fmu_init.py -s.
DEFAULT_REGION = 'tw2'

# Fields copied straight into the config.yaml broker block.
_BROKER_KEYS = ('host', 'port', 'self_sign_certificate', 'self_sign_certificate_path')


def list_profiles(servers_dir=SERVERS_DIR):
	"""Profile names available on disk, sorted."""
	if not os.path.isdir(servers_dir):
		return []
	return sorted(f[:-5] for f in os.listdir(servers_dir) if f.endswith('.yaml'))


def load_profile(name, servers_dir=SERVERS_DIR):
	"""Read one profile by name. Raises with the available names on a miss."""
	path = os.path.join(servers_dir, name + '.yaml')
	if not os.path.isfile(path):
		raise ValueError('unknown server profile %r; available: %s'
		                 % (name, ', '.join(list_profiles(servers_dir)) or '(none)'))
	with open(path, 'r') as f:
		profile = yaml.safe_load(f) or {}
	if not profile.get('host'):
		raise ValueError('server profile %r has no host' % name)
	return profile


def _apply_broker(block, profile):
	"""Patch one broker block in place, leaving keys the profile does not own."""
	for key in _BROKER_KEYS:
		if key in profile:
			block[key] = profile[key]
	# A profile that names no CA must not leave the previous one behind: on a
	# self-signed server the stale file would be enforced and fail the
	# handshake, and on a public one it would be trusted the moment someone
	# flips the boolean. Dropping it means "encrypted, unverified" -- which is
	# what p2p wants, and what fmu-core does with an unreadable path.
	if not profile.get('self_sign_certificate_path'):
		block.pop('self_sign_certificate_path', None)
	return block


def apply_primary(data, profile):
	"""Project a profile onto `mqtt` in a loaded config.yaml dict.

	Only `mqtt` is touched. `mqtt2` is the operator's, and media tracks the
	interface rather than the broker -- see apply_media().
	"""
	# `or {}` rather than setdefault: a bare `mqtt:` line in config.yaml parses
	# to None, and setdefault would hand that None straight to _apply_broker.
	# Every runtime reader guards the same way.
	if not data.get('mqtt'):
		data['mqtt'] = {}
	_apply_broker(data['mqtt'], profile)
	data['mqtt']['enable'] = True
	return data


def apply_secondary(data, profile):
	"""Project a profile onto `mqtt2`, the second broker.

	Reached by the deployment menu's "p2p + external", and by fmu_init.py's -2
	flag, which is that same answer said out loud for a caller with no terminal
	-- the update service running service/deploy_with_p2p_init.sh. The rule was
	always "no broker the operator did not ask for", and both of those *are*
	asking; a run passing neither still never writes `mqtt2`.
	"""
	if not data.get('mqtt2'):
		data['mqtt2'] = {}
	_apply_broker(data['mqtt2'], profile)
	data['mqtt2']['enable'] = True
	return data


def disable_secondary(data):
	"""Turn `mqtt2` off without forgetting where it pointed.

	Chosen over deleting the block because the host in there is a hand edit
	someone made deliberately: flipping `enable` is reversible with one word,
	and every runtime reader already honours it. A unit with no `mqtt2` at all
	is left alone -- there is nothing to disable.
	"""
	if data.get('mqtt2'):
		data['mqtt2']['enable'] = False
	return data


def apply_media(data, host):
	"""Point media/janus at a host.

	Kept separate from the brokers because media follows the interface: a p2p
	unit streams to the on-aircraft local server, a wwan/wifi unit to the
	region's global media host, regardless of which broker carries telemetry.
	This value also lands in the camera-app configs, so it decides where video
	goes.
	"""
	if host:
		data.setdefault('media', {})['host'] = host
	return data
