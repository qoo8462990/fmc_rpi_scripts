"""Server profiles for provisioning.

A profile describes one MQTT/media server: where it is and how to trust it. The
selected profile becomes the primary broker (`mqtt`), which keeps hosts and CA
paths out of the provisioning scripts.

`mqtt2` is not selected here: it is provisioned with the unit's global server so
the aircraft always reports somewhere, and retargeting it -- at a site-local
server, say -- is a hand edit of config.yaml on the device.

Profiles live in config_templates/servers/*.yaml and carry:

    host                        broker hostname or IP
    port                        broker port, string to match fmu-core's schema
    self_sign_certificate       true when the server presents its own CA
    self_sign_certificate_path  the CA to trust, when self-signed
    media_host                  janus/media host for this deployment

The keys mirror fmu-core's MQTTOptions (cmd/rb5/options.go) because config.yaml
is rewritten from that struct on any FCU packet-28: a key the struct does not
declare is silently dropped, so a profile may only project fields it knows.
"""

import os
import yaml

SERVERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           'config_templates', 'servers')

SYSTEM_CA = '/usr/lib/ssl/certs/ca-certificates.crt'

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


def has_secondary(data):
	"""True when config.yaml already carries a usable mqtt2 block.

	`host` is the test rather than `enable`: an operator who disabled mqtt2 by
	hand meant that, and re-provisioning should not quietly turn it back on.
	"""
	block = data.get('mqtt2')
	return isinstance(block, dict) and bool(block.get('host'))


def apply_profiles(data, primary, secondary=None, keep_secondary=False):
	"""Project the selected profiles onto a loaded config.yaml dict.

	`primary` becomes `mqtt`. `secondary`, when given, becomes `mqtt2` and is
	enabled; when omitted, an existing `mqtt2` block is disabled rather than
	deleted so the operator can see what it used to be and re-enable it by hand.

	`keep_secondary` leaves an existing `mqtt2` untouched. Retargeting mqtt2 at a
	site-local server is a hand edit of config.yaml, and re-running provisioning
	must not silently revert it. Only the primary is re-projected.

	Media is not touched here -- it tracks the interface rather than the broker.
	See apply_media().
	"""
	data.setdefault('mqtt', {})
	_apply_broker(data['mqtt'], primary)
	data['mqtt']['enable'] = True

	if keep_secondary:
		pass
	elif secondary is not None:
		data.setdefault('mqtt2', {})
		_apply_broker(data['mqtt2'], secondary)
		data['mqtt2']['enable'] = True
	elif isinstance(data.get('mqtt2'), dict):
		data['mqtt2']['enable'] = False

	return data


def global_profile_from_ini(server_section):
	"""The unit's global server, as recorded in config.ini's [server] section.

	This is the secondary broker: an aircraft whose primary is p2p or a
	site-local server still reports to the region's global server. Public CA, so
	the path is the system bundle -- written out rather than omitted so an
	operator can point mqtt2 at a local server by editing config.yaml in place
	(both self_sign_certificate and self_sign_certificate_path, since the path is
	only consulted when the flag is set -- see fmu-core cmd/rb5/tls.go).
	Retires with [server]; after that the default is a named profile.
	"""
	host = server_section.get('dronenet')
	if not host:
		return None
	return {
		'host': host,
		'port': server_section.get('dronenet-port', '8883'),
		'self_sign_certificate': False,
		'self_sign_certificate_path': SYSTEM_CA,
		'media_host': server_section.get('media-dronenet'),
	}


def apply_media(data, profile):
	"""Point media/janus at a profile's media host.

	Kept separate from the brokers because media follows the interface: a p2p
	unit streams to the local server, a wwan/wifi unit to the global media host,
	regardless of which broker carries telemetry. This value also lands in the
	camera-app configs, so it decides where video goes.
	"""
	if profile and profile.get('media_host'):
		data.setdefault('media', {})['host'] = profile['media_host']
	return data


def resolve(primary_name, default_secondary=None, servers_dir=SERVERS_DIR):
	"""Load the primary profile and pair it with the default secondary.

	A secondary that duplicates the primary is dropped: "the primary already is
	the global server" is a normal single-broker deployment, and the scripts
	skip a mqtt2 whose host matches mqtt anyway.
	"""
	primary = load_profile(primary_name, servers_dir)
	secondary = default_secondary
	if secondary and secondary.get('host') == primary['host']:
		secondary = None
	return primary, secondary
