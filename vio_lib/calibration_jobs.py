"""App-driven OAK calibration jobs on the RB5: depth_calibration_cmd (DCL
check / apply / one-button auto) and camera_calibration_cmd (calibration bag
recording).

The wire is the RB3 contract, unchanged (mission_commander_rs
depth_calibration.rs / camera_calibration.rs):

    fmc_cmd  {"pkg_id":"depth_calibration_cmd",
              "action":"PREVIEW_START|PREVIEW_STOP|CHECK|APPLY|AUTO|CANCEL",
              "camera_side":"front|down|left|right|up|back", "job_id":"<str>"}
    fmc_cmd  {"pkg_id":"camera_calibration_cmd","action":"CAMERA_CALIBRATION",
              "camera_side":..., "enable":1|0, "calibration_type":"static|dynamic"}
    ack      {pkg_type:"res", pkg_id, action, camera_side, ack, error?, job_id?, timestamp}
    status   fmu_cmd/depth_calibration_status, fmu_cmd/calibration_status:
             1 Hz while a job runs, then one final active:0 packet.

One job at a time across both features. Every command is acked at once; the
long work runs in a transient unit (`systemd-run --unit=<name> --collect`),
watched by a worker thread, while a status thread publishes at 1 Hz.

AUTO (D1 dcl-auto A5-A8) is not an RB3 action: one job that checks, flashes
on grade `repair` and verifies with a second pass (`run_oak_calibration.sh dcl
<side> auto`, which prints `PHASE checking|applying|verifying`).

The scripts are multi_vio_v2_ws's `run_oak_calibration.sh` (dcl / arm-state /
restore, prints `RESULT <path>` last) and `record_calibration_session.sh`
(writes /tmp/calibration_session_status.json). VIO stays down after a job;
the app restarts it with vio_cmd.

Python 3.6 (Ubuntu 18.04 on the RB5): no dataclasses, no capture_output.
"""
import json
import os
import queue
import re
import subprocess
import threading
import time

DEPTH_PKG_ID = "depth_calibration_cmd"
CAMERA_PKG_ID = "camera_calibration_cmd"
CALIBRATION_PKG_IDS = (DEPTH_PKG_ID, CAMERA_PKG_ID)

DEPTH_STATUS_SUFFIX = "depth_calibration_status"
CAMERA_STATUS_SUFFIX = "calibration_status"

DEPTH_UNIT = "depth_calibration_job"
SESSION_UNIT = "calibration_session"

WS_ROOT = "/home/avilon/multi_vio_v2_ws"
WRAPPER = WS_ROOT + "/run_oak_calibration.sh"
SESSION_SCRIPT = WS_ROOT + "/record_calibration_session.sh"
DYNAMIC_ENV = WS_ROOT + "/services/config/dynamic_env.conf"
DCL_BINARY = WS_ROOT + "/install/lib/oak_cams/oak_dcl_node"
INDIVIDUAL_CONFIG = WS_ROOT + "/src/avilon_ros_launch/individual_config"
DRONE_ID_FILE = "/sys/bus/soc/devices/soc0/serial_number"  # get_DroneID.sh
PROGRESS_FILE = "/tmp/calibration_session_status.json"
RECT_STATUS_DIR = "/tmp"
LOG_DIR = "/tmp/fmc_calibration_jobs"

SIDES = ("front", "down", "left", "right", "up", "back")
# camera_setting.sh variable -> the sides of that SoM (run_oak_Navigation{,2,3}.sh)
SOM_SIDES = (
    ("down_front_camera_id", ("down", "front")),
    ("right_left_camera_id", ("right", "left")),
    ("up_back_camera_id", ("up", "back")),
)

APPLY_MAX_AGE_S = 10 * 60
DCL_TIMEOUT_S = 120
# The wrapper times DCL out itself; this only catches a hung unit.
DEPTH_UNIT_MAX_S = DCL_TIMEOUT_S + 180
# AUTO: two DCL passes and at most one flash (A8).
AUTO_UNIT_MAX_S = 2 * DCL_TIMEOUT_S + 120
SCRIPT_TIMEOUT_S = 180
ARM_STATE_TIMEOUT_S = 5
STOP_WAIT_S = 15
PROGRESS_MAX_AGE_S = 3.0
STATUS_PERIOD_S = 1.0
POLL_S = 0.5

# S15 refusals, verbatim.
ERR_ARMED = "drone is armed"
ERR_DEPTH_BUSY = "depth calibration in progress"
ERR_SESSION = "calibration session active: {type}/{side}"
ERR_DISABLED = "depth calibration disabled"
ERR_SIDE = "side not on this airframe"
ERR_STALE = "stale check, run CHECK again"
ERR_GRADE = "grade is {grade}, nothing to apply"
ERR_PREVIEW = "preview not supported on this drone"
ERR_FLASHING = "cannot cancel while flashing the EEPROM"
ERR_LOCKED = "calibration in progress"      # wrapper exit 75: lock held (A2)

WRAPPER_BUSY_EXIT = 75
AUTO_PHASES = ("checking", "applying", "verifying")
AUTO_OUTCOMES = ("ok", "repaired", "repaired_unverified", "factory", "insufficient", "apply_failed")

WARN_APPLIED = "camera–IMU calibration may need re-verification"

_COVERAGE_RE = re.compile(r"coverage\s+([0-9.]+)\s*%,\s*data\s+([0-9.]+)\s*%")
_PHASE_RE = re.compile(r"^PHASE\s+(\S+)\s*$", re.M)
_ERROR_PREFIXES = ("Error:", "ERROR:", "REFUSED:", "Timeout:", "READ-BACK")


# ---------------------------------------------------------------------------
# Drone facts: profile flag, airframe sides, rectification source
# ---------------------------------------------------------------------------

def parse_env_text(text):
    """KEY=VALUE lines of a shell/EnvironmentFile (comments, `export` and one
    level of quotes stripped)."""
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        out[key.strip()] = value
    return out


def _read_text(path):
    try:
        with open(path, "r") as f:
            return f.read()
    except (IOError, OSError, UnicodeDecodeError):
        return None


def read_flag(env_path=DYNAMIC_ENV):
    """OAK_EEPROM_CALIBRATION == 1 in dynamic_env.conf (absent = 0)."""
    text = _read_text(env_path)
    return text is not None and parse_env_text(text).get("OAK_EEPROM_CALIBRATION") == "1"


def depth_enabled(env_path=DYNAMIC_ENV, dcl_binary=DCL_BINARY):
    return read_flag(env_path) and os.path.isfile(dcl_binary)


def drone_id(id_file=DRONE_ID_FILE):
    text = _read_text(id_file)
    return text.strip() if text else None


def camera_setting_path(config_root=INDIVIDUAL_CONFIG, id_file=DRONE_ID_FILE):
    did = drone_id(id_file)
    if not did:
        return None
    return os.path.join(config_root, did, "config", "oak_config", "camera_setting.sh")


def sides_from_camera_setting(text):
    """Sides whose SoM id is set in camera_setting.sh, in SIDES order.

    A single-OAK unit names its down/front board only front_camera_ID (the
    variable the -f launch paths use); run_oak_calibration.sh maps down/front to it
    when down_front_camera_id is unset, and so does this."""
    env = parse_env_text(text or "")
    present = set()
    for var, sides in SOM_SIDES:
        if env.get(var, "").strip():
            present.update(sides)
    if not env.get("down_front_camera_id", "").strip() and env.get("front_camera_ID", "").strip():
        present.update(("down", "front"))
    return [s for s in SIDES if s in present]


def read_sides(config_root=INDIVIDUAL_CONFIG, id_file=DRONE_ID_FILE):
    path = camera_setting_path(config_root, id_file)
    return sides_from_camera_setting(_read_text(path)) if path else []


def read_rectification_values(directory=RECT_STATUS_DIR):
    """AD/BC values of every /tmp/oak_rectification_<mxid>.json."""
    values = []
    try:
        names = os.listdir(directory)
    except OSError:
        return values
    for name in sorted(names):
        if not (name.startswith("oak_rectification_") and name.endswith(".json")):
            continue
        try:
            data = json.loads(_read_text(os.path.join(directory, name)) or "")
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        for pair in ("AD", "BC"):
            if isinstance(data.get(pair), str):
                values.append(data[pair])
    return values


def rectification_source(values):
    """eeprom / mesh_file / mixed over the pairs that rectify (`off` pairs
    ignored, as on RB3); None when no oak node has reported."""
    eeprom = sum(1 for v in values if v == "eeprom")
    mesh = sum(1 for v in values if v == "mesh_file")
    if eeprom == 0 and mesh == 0:
        return None
    if mesh == 0:
        return "eeprom"
    if eeprom == 0:
        return "mesh_file"
    return "mixed"


def capabilities(flag_and_dcl, sides, rect_values):
    """system_info.capabilities (S14). depth_calibration is omitted, not 0,
    when the profile does not enable it (RB3: absent = hidden)."""
    caps = {"calibration_record": 1, "depth_preview": 0, "sides": list(sides)}
    if flag_and_dcl:
        caps["depth_calibration"] = 1
    source = rectification_source(rect_values)
    if source:
        caps["rectification_source"] = source
    return caps


def current_capabilities():
    return capabilities(depth_enabled(), read_sides(), read_rectification_values())


# ---------------------------------------------------------------------------
# Script output
# ---------------------------------------------------------------------------

def parse_coverage(text):
    """Last `coverage X %, data Y %` line of oak_dcl_node output."""
    found = None
    for m in _COVERAGE_RE.finditer(text or ""):
        found = (float(m.group(1)), float(m.group(2)))
    return found


def parse_result_path(text):
    """Path from the last `RESULT <path>` line of run_oak_calibration.sh."""
    path = None
    for line in (text or "").splitlines():
        line = line.strip()
        if line.startswith("RESULT "):
            path = line[len("RESULT "):].strip() or None
    return path


def parse_phase(text):
    """(phase, text after that PHASE line) for the last `PHASE <p>` line of
    `dcl auto` output with a known phase; (None, text) when there is none."""
    phase, start = None, 0
    for m in _PHASE_RE.finditer(text or ""):
        if m.group(1) in AUTO_PHASES:
            phase, start = m.group(1), m.end()
    return phase, (text or "")[start:]


def auto_outcome(report):
    """(outcome, applied, check, verify, error) of a `dcl auto` result JSON
    (A4); outcome None when the JSON is not an A4 result."""
    outcome = report.get("outcome")
    if outcome not in AUTO_OUTCOMES:
        return None, False, None, None, report.get("error") or "unexpected auto result (outcome %r)" % outcome
    check = report.get("check") if isinstance(report.get("check"), dict) else None
    verify = report.get("verify") if isinstance(report.get("verify"), dict) else None
    error = report.get("error") if isinstance(report.get("error"), str) and report.get("error") else None
    return outcome, report.get("applied") is True, check, verify, error


def last_error_line(text):
    err = None
    for line in (text or "").splitlines():
        line = line.strip()
        if line.startswith(_ERROR_PREFIXES):
            err = line
    return err


def _read_json(path):
    try:
        data = json.loads(_read_text(path) or "")
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _first_refusal(report):
    refused = report.get("refused")
    if isinstance(refused, list) and refused and isinstance(refused[0], str):
        return refused[0]
    return None


def _num(report, key):
    v = report.get(key)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def new_calibration_path(report, json_path):
    path = report.get("new_calibration")
    if isinstance(path, str) and path:
        return path
    if json_path.endswith("_calibrate.json"):
        return json_path[:-len("_calibrate.json")] + "_new_calibration.json"
    return None


def check_outcome(report, json_path):
    """(result, grade, new_calibration, error) of a `dcl calibrate` result JSON
    (S3). An `insufficient` grade is still a result: the app shows retry."""
    status = report.get("status", "")
    grade = report.get("grade") or ""
    result = report.get("result")
    if not isinstance(result, dict) and grade and "rotation_deg" in report:
        # Flat layout: the result fields at top level.
        keys = ("grade", "rotation_change_deg", "rotation_deg", "sampson_current_px",
                "sampson_achievable_px", "depth_error_pct")
        result = {k: report.get(k) for k in keys}
    new_cal = new_calibration_path(report, json_path)
    if status == "calibrated" and grade and isinstance(result, dict) and new_cal:
        return result, grade, new_cal, None
    if status == "timeout":
        return None, None, None, "no DCL result in time: move the drone slowly, add texture, retry"
    return None, None, None, _first_refusal(report) or "DCL check failed (status '%s')" % status


def apply_outcome(report, exit_ok, last_error):
    """None when applied, else the error string."""
    status = (report or {}).get("status", "")
    if exit_ok and status == "applied":
        return None
    if report and _first_refusal(report):
        return _first_refusal(report)
    if status == "readback-mismatch":
        return "EEPROM read-back mismatch; restore the backup"
    return last_error or "APPLY failed (status '%s')" % status


def progress_from_text(text, session_start_unix, now_unix, max_age_s):
    """S11 progress minus `ts`; None when unparsable, older than the session,
    or (max_age_s set) stale."""
    try:
        data = json.loads(text or "")
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    ts = data.pop("ts", None)
    if not isinstance(ts, (int, float)) or ts < session_start_unix:
        return None
    if max_age_s is not None and now_unix - ts > max_age_s:
        return None
    return data


def unit_alive(state):
    return state in ("active", "activating", "deactivating", "reloading")


# ---------------------------------------------------------------------------
# Process runner (injected in tests)
# ---------------------------------------------------------------------------

def default_runner(argv, timeout=None):
    """(returncode, merged stdout+stderr); returncode None when the command
    could not run or timed out."""
    try:
        p = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           universal_newlines=True, timeout=timeout)
        return p.returncode, p.stdout
    except subprocess.TimeoutExpired:
        return None, ""
    except OSError as e:
        return None, str(e)


def _spawn_thread(fn):
    t = threading.Thread(target=fn)
    t.daemon = True
    t.start()
    return t


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

class DepthJob(object):
    def __init__(self, job_id, side, kind, started):
        self.job_id = job_id
        self.side = side
        self.kind = kind            # "check" | "apply" | "auto"
        self.phase = "applying" if kind == "apply" else "checking"
        self.started = started
        self.coverage_pct = None
        self.data_pct = None
        self.result = None
        self.applied = False
        self.warning = None
        self.error = None
        self.cancel = False
        self.finished = False       # next tick sends the final packet
        self.outcome = None         # AUTO only: A4 outcome
        self.verify = None          # AUTO only: pass-2 result
        self.log_path = None        # AUTO: read by CANCEL for the current phase

    def payload(self, now):
        p = {
            "active": 0 if self.finished else 1,
            "job_id": self.job_id,
            "camera_side": self.side,
            "phase": self.phase,
            "elapsed_s": int(max(0.0, now - self.started)),
            "coverage_pct": self.coverage_pct,
            "data_pct": self.data_pct,
            "applied": self.applied,
        }
        if self.result is not None:
            p["result"] = self.result
        if self.kind == "auto" and self.finished and self.outcome is not None:
            p["outcome"] = self.outcome
            p["verify"] = self.verify
        if self.warning:
            p["warning"] = self.warning
        if self.error:
            p["error"] = self.error
        return p


class CheckRecord(object):
    def __init__(self, job_id, at, grade, result, check_json, new_calibration):
        self.job_id = job_id
        self.at = at
        self.grade = grade
        self.result = result
        self.check_json = check_json
        self.new_calibration = new_calibration


class Session(object):
    def __init__(self, side, calib_type, started, started_unix):
        self.side = side
        self.calib_type = calib_type
        self.started = started
        self.started_unix = started_unix
        self.launch = "pending"     # pending | running | failed
        self.stop_requested = False
        self.last_progress = None


# ---------------------------------------------------------------------------
# The job manager
# ---------------------------------------------------------------------------

class CalibrationJobs(object):
    """`handle(payload)` returns the ack (fast; may wait up to
    ARM_STATE_TIMEOUT_S for the arm state). `submit()` runs it on the command
    thread so the MQTT callback never blocks. `tick()` publishes status."""

    def __init__(self, publish, runner=None, clock=None, wall=None, spawn=None,
                 sleep=None, timestamp=None, env_path=DYNAMIC_ENV, dcl_binary=DCL_BINARY,
                 config_root=INDIVIDUAL_CONFIG, id_file=DRONE_ID_FILE,
                 progress_file=PROGRESS_FILE, log_dir=LOG_DIR, wrapper=WRAPPER,
                 session_script=SESSION_SCRIPT):
        self._publish = publish
        self._run = runner or default_runner
        self._clock = clock or time.monotonic
        self._wall = wall or time.time
        self._spawn = spawn or _spawn_thread
        self._sleep = sleep or time.sleep
        self._timestamp = timestamp or (lambda: int(time.time() * 10000))
        self.env_path = env_path
        self.dcl_binary = dcl_binary
        self.config_root = config_root
        self.id_file = id_file
        self.progress_file = progress_file
        self.log_dir = log_dir
        self.wrapper = wrapper
        self.session_script = session_script

        self._lock = threading.RLock()
        self.job = None             # DepthJob
        self.checks = {}            # side -> CheckRecord
        self.session = None         # Session
        self._seq = 0
        self._last_depth_pub = None
        self._last_session_pub = None
        self._commands = queue.Queue()

    # -- threads ------------------------------------------------------------

    def start(self):
        """Command thread + 1 Hz status thread (daemon)."""
        self._spawn(self._command_loop)
        self._spawn(self._status_loop)

    def submit(self, payload, reply):
        """Queue a command; `reply(ack_dict)` is called from the command thread."""
        self._commands.put((payload, reply))

    def _command_loop(self):
        while True:
            payload, reply = self._commands.get()
            try:
                ack = self.handle(payload)
            except Exception as e:  # never kill the command thread
                print("[calibration] command failed:", e)
                ack = self._ack(payload, 0, error="internal error: %s" % e)
            try:
                reply(ack)
            except Exception as e:
                print("[calibration] ack publish failed:", e)

    def _status_loop(self):
        while True:
            try:
                self.tick()
            except Exception as e:
                print("[calibration] status tick failed:", e)
            self._sleep(0.2)

    # -- helpers ------------------------------------------------------------

    def _systemctl_state(self, unit):
        code, out = self._run(["systemctl", "is-active", unit], timeout=10)
        lines = (out or "").strip().splitlines()
        return lines[-1].strip() if lines else "unknown"

    def _arm_state(self):
        code, out = self._run(["/bin/bash", self.wrapper, "arm-state"], timeout=ARM_STATE_TIMEOUT_S)
        lines = (out or "").strip().splitlines()
        state = lines[-1].strip() if lines and code == 0 else "unknown"
        return state if state in ("armed", "disarmed") else "unknown"

    def _depth_busy(self):
        return self.job is not None and not self.job.finished

    def _session_label(self):
        return ERR_SESSION.format(type=self.session.calib_type, side=self.session.side)

    def _ack(self, payload, ack, error=None, **extra):
        resp = {
            "pkg_type": "res",
            "pkg_id": payload.get("pkg_id"),
            "action": payload.get("action"),
            "camera_side": payload.get("camera_side"),
            "ack": ack,
            "timestamp": self._timestamp(),
        }
        resp.update(extra)
        if error:
            resp["error"] = error
        return resp

    def _new_job_id(self):
        self._seq += 1
        return "dc-%d-%d" % (int(self._wall() * 1000), self._seq)

    # -- commands -----------------------------------------------------------

    def handle(self, payload):
        if payload.get("pkg_id") == DEPTH_PKG_ID:
            return self._handle_depth(payload)
        if payload.get("pkg_id") == CAMERA_PKG_ID:
            return self._handle_camera(payload)
        return self._ack(payload, 0, error="unknown pkg_id")

    def _handle_depth(self, payload):
        action = payload.get("action") or ""
        side = payload.get("camera_side") or ""
        req_job_id = payload.get("job_id")
        if req_job_id is not None and not isinstance(req_job_id, str):
            req_job_id = str(req_job_id)

        def refuse(error):
            extra = {"job_id": req_job_id} if req_job_id else {}
            print("[calibration] %s %s %s refused: %s" % (DEPTH_PKG_ID, action, side, error))
            return self._ack(payload, 0, error=error, **extra)

        if action in ("PREVIEW_START", "PREVIEW_STOP"):
            return refuse(ERR_PREVIEW)
        if action not in ("CHECK", "APPLY", "AUTO", "CANCEL"):
            return refuse("invalid action (expected CHECK|APPLY|AUTO|CANCEL)")
        if action == "CANCEL":
            return self._cancel_depth(payload, req_job_id, refuse)

        if not depth_enabled(self.env_path, self.dcl_binary):
            return refuse(ERR_DISABLED)
        if self._arm_state() == "armed":
            return refuse(ERR_ARMED)
        with self._lock:
            if self._depth_busy():
                return refuse(ERR_DEPTH_BUSY)
            if self.session is not None:
                return refuse(self._session_label())
            if side not in read_sides(self.config_root, self.id_file):
                return refuse(ERR_SIDE)
            now = self._clock()
            if action == "CHECK":
                job_id = self._new_job_id()
                self.checks.pop(side, None)  # a new CHECK supersedes the old one
                job = DepthJob(job_id, side, "check", now)
                self.job = job
                self._last_depth_pub = None
                self._spawn(lambda: self._run_depth(job, None))
            elif action == "AUTO":
                job_id = self._new_job_id()
                self.checks.pop(side, None)  # the EEPROM may change under it
                job = DepthJob(job_id, side, "auto", now)
                self.job = job
                self._last_depth_pub = None
                self._spawn(lambda: self._run_depth(job, None))
            else:
                rec = self.checks.get(side)
                if (rec is None or rec.job_id != req_job_id
                        or now - rec.at > APPLY_MAX_AGE_S):
                    return refuse(ERR_STALE)
                if rec.grade != "repair":
                    return refuse(ERR_GRADE.format(grade=rec.grade))
                job_id = rec.job_id
                job = DepthJob(job_id, side, "apply", now)
                job.result = rec.result
                self.job = job
                self._last_depth_pub = None
                self._spawn(lambda: self._run_depth(job, rec))
        print("[calibration] %s %s %s started job %s" % (DEPTH_PKG_ID, action, side, job_id))
        return self._ack(payload, 1, job_id=job_id)

    def _cancel_depth(self, payload, req_job_id, refuse):
        with self._lock:
            job = self.job
            if job is None or job.finished:
                return refuse("no active job")
            if req_job_id and req_job_id != job.job_id:
                return refuse("job_id does not match the active job")
            if job.kind == "auto" and job.log_path:
                # The worker polls the log every POLL_S; read the phase now so a
                # flash that just started is not stopped half-written.
                phase, _ = parse_phase(_read_text(job.log_path))
                if phase:
                    job.phase = phase
            if job.kind == "apply" or job.phase == "applying":
                return refuse(ERR_FLASHING)
            job.cancel = True
            job_id = job.job_id
        self._spawn(lambda: self._run(["systemctl", "stop", DEPTH_UNIT], timeout=60))
        print("[calibration] %s CANCEL job %s" % (DEPTH_PKG_ID, job_id))
        return self._ack(payload, 1, job_id=job_id)

    def _handle_camera(self, payload):
        action = payload.get("action") or ""
        side = payload.get("camera_side") or ""
        enable = 1 if payload.get("enable") == 1 else 0
        calib_type = payload.get("calibration_type") or "dynamic"
        extra = {"enable": enable, "calibration_type": calib_type}

        def refuse(error):
            print("[calibration] %s %s/%s refused: %s" % (CAMERA_PKG_ID, calib_type, side, error))
            return self._ack(payload, 0, error=error, **extra)

        if action != "CAMERA_CALIBRATION":
            return refuse("invalid action (expected CAMERA_CALIBRATION)")
        if calib_type not in ("static", "dynamic"):
            return refuse("invalid calibration_type (expected static|dynamic)")

        if not enable:
            with self._lock:
                session = self.session
                if session is not None:
                    session.stop_requested = True
            self._spawn(self._stop_session)
            print("[calibration] %s stop (session=%s)" % (CAMERA_PKG_ID, session is not None))
            return self._ack(payload, 1, **extra)

        if side not in SIDES:
            return refuse("invalid camera_side (expected front|down|left|right|up|back)")
        if self._arm_state() == "armed":
            return refuse(ERR_ARMED)
        with self._lock:
            if self._depth_busy():
                return refuse(ERR_DEPTH_BUSY)
            s = self.session
            if s is not None:
                if s.side == side and s.calib_type == calib_type and not s.stop_requested:
                    return self._ack(payload, 1, **extra)  # idempotent
                return refuse(self._session_label())
            if side not in read_sides(self.config_root, self.id_file):
                return refuse(ERR_SIDE)
            session = Session(side, calib_type, self._clock(), self._wall())
            self.session = session
            self._last_session_pub = None
            self._spawn(lambda: self._launch_session(session))
        print("[calibration] %s start %s/%s" % (CAMERA_PKG_ID, calib_type, side))
        return self._ack(payload, 1, **extra)

    # -- depth worker -------------------------------------------------------

    def _set(self, job, **fields):
        with self._lock:
            for k, v in fields.items():
                setattr(job, k, v)

    def _finish(self, job, phase, error=None, applied=False, warning=None, outcome=None, verify=None):
        with self._lock:
            job.phase = phase
            job.error = error
            job.applied = applied
            job.warning = warning
            job.outcome = outcome
            job.verify = verify
            job.finished = True
            if job.kind == "apply" and applied:
                self.checks.pop(job.side, None)  # one APPLY per CHECK
        print("[calibration] depth job %s %s finished: phase=%s applied=%s error=%s"
              % (job.job_id, job.side, phase, applied, error))

    def _start_unit(self, unit, log_path, argv):
        """systemd-run the command, output to log_path, exit code to
        log_path.exit. Returns an error string or None."""
        if unit_alive(self._systemctl_state(unit)):
            print("[calibration] stopping leftover unit", unit)
            self._run(["systemctl", "stop", unit], timeout=60)
        script = 'exec >"$0" 2>&1; "$@"; echo $? >"$0.exit"'
        cmd = ["systemd-run", "--unit=" + unit, "--collect", "/bin/bash", "-c", script, log_path] + argv
        code, out = self._run(cmd, timeout=30)
        if code != 0:
            return "cannot start %s: %s" % (unit, (out or "").strip() or "systemd-run failed")
        return None

    def _wait_unit(self, job, unit, log_path, max_s=DEPTH_UNIT_MAX_S, phases=False):
        """Poll until the unit is gone; live coverage (and, for AUTO, the
        PHASE lines) from the log. Returns the log text and whether the
        watchdog stopped it."""
        t0 = self._clock()
        timed_out = False
        cancel_sent = False
        while unit_alive(self._systemctl_state(unit)):
            if job.cancel and not cancel_sent:
                # CANCEL may have raced systemd-run; stop whatever is running now.
                cancel_sent = True
                self._run(["systemctl", "stop", unit], timeout=60)
                continue
            text = _read_text(log_path)
            if phases:
                self._follow_phase(job, text)
            else:
                cov = parse_coverage(text)
                if cov:
                    self._set(job, coverage_pct=cov[0], data_pct=cov[1])
            if self._clock() - t0 > max_s:
                timed_out = True
                self._run(["systemctl", "stop", unit], timeout=60)
                break
            self._sleep(POLL_S)
        return _read_text(log_path) or "", timed_out

    def _follow_phase(self, job, text):
        """AUTO: phase from the last PHASE line; coverage from that pass only
        (verifying starts at null, applying keeps the check's values)."""
        phase, tail = parse_phase(text)
        # Only pass 2 follows a PHASE line that resets coverage; before it the
        # last line of the whole log is pass 1's, even if PHASE applying came
        # in the same poll.
        cov = parse_coverage(tail if phase == "verifying" else text)
        with self._lock:
            if phase and phase != job.phase and not job.finished:
                job.phase = phase
                if phase == "verifying":
                    job.coverage_pct = job.data_pct = None
            if cov:
                job.coverage_pct, job.data_pct = cov

    def _restore(self):
        code, out = self._run(["/bin/bash", self.wrapper, "restore"], timeout=SCRIPT_TIMEOUT_S)
        if code != 0:
            print("[calibration] run_oak_calibration.sh restore failed:", code, (out or "").strip()[-300:])

    def _run_depth(self, job, rec):
        try:
            if job.kind == "check":
                self._run_check(job)
            elif job.kind == "auto":
                self._run_auto(job)
            else:
                self._run_apply(job, rec)
        except Exception as e:
            print("[calibration] depth job crashed:", e)
            if not job.finished:
                self._restore()
                self._finish(job, "error", error="internal error: %s" % e)

    def _run_check(self, job):
        try:
            os.makedirs(self.log_dir, exist_ok=True)
        except OSError:
            pass
        log_path = os.path.join(self.log_dir, job.job_id + "_check.log")
        argv = ["/bin/bash", self.wrapper, "dcl", job.side, "calibrate", "--timeout", str(DCL_TIMEOUT_S)]
        err = self._start_unit(DEPTH_UNIT, log_path, argv)
        if err:
            self._restore()
            self._finish(job, "error", error=err)
            return
        log, timed_out = self._wait_unit(job, DEPTH_UNIT, log_path)
        cov = parse_coverage(log)
        if cov:
            self._set(job, coverage_pct=cov[0], data_pct=cov[1])
        if job.cancel:
            self._restore()
            self._finish(job, "error", error="cancelled")
            return
        if timed_out:
            self._restore()
            self._finish(job, "error", error="DCL did not finish in time")
            return
        path = parse_result_path(log)
        report = _read_json(path) if path else None
        if report is None:
            self._restore()
            error = ("unreadable %s" % path) if path else (last_error_line(log) or "DCL produced no result")
            self._finish(job, "error", error=error)
            return
        result, grade, new_cal, error = check_outcome(report, path)
        cov_pct, data_pct = _num(report, "coverage_pct"), _num(report, "data_pct")
        with self._lock:
            if cov_pct is not None:
                job.coverage_pct = cov_pct
            if data_pct is not None:
                job.data_pct = data_pct
            if error is None:
                job.result = result
                job.phase = "result"
                self.checks[job.side] = CheckRecord(job.job_id, self._clock(), grade, result, path, new_cal)
        self._restore()
        if error is None:
            self._finish(job, "done")
        else:
            self._finish(job, "error", error=error)

    def _run_apply(self, job, rec):
        try:
            os.makedirs(self.log_dir, exist_ok=True)
        except OSError:
            pass
        log_path = os.path.join(self.log_dir, job.job_id + "_apply.log")
        argv = ["/bin/bash", self.wrapper, "dcl", job.side, "apply",
                "--calibration", rec.new_calibration, "--check-json", rec.check_json, "--yes"]
        err = self._start_unit(DEPTH_UNIT, log_path, argv)
        if err:
            self._restore()
            self._finish(job, "error", error=err)
            return
        log, timed_out = self._wait_unit(job, DEPTH_UNIT, log_path)
        exit_text = _read_text(log_path + ".exit")
        exit_ok = (exit_text or "").strip() == "0" and not timed_out
        path = parse_result_path(log)
        report = _read_json(path) if path else None
        error = apply_outcome(report, exit_ok, last_error_line(log))
        self._restore()
        if error is None:
            self._finish(job, "done", applied=True, warning=WARN_APPLIED)
        else:
            self._finish(job, "error", error=error)

    def _run_auto(self, job):
        """dcl auto: check, flash on grade repair, verify (A1-A8)."""
        try:
            os.makedirs(self.log_dir, exist_ok=True)
        except OSError:
            pass
        log_path = os.path.join(self.log_dir, job.job_id + "_auto.log")
        # --no-restore: the wrapper's auto restores by default; this job restores itself after.
        argv = ["/bin/bash", self.wrapper, "dcl", job.side, "auto", "--timeout", str(DCL_TIMEOUT_S),
                "--no-restore"]
        err = self._start_unit(DEPTH_UNIT, log_path, argv)
        if err:
            self._restore()
            self._finish(job, "error", error=err)
            return
        self._set(job, log_path=log_path)
        log, timed_out = self._wait_unit(job, DEPTH_UNIT, log_path, max_s=AUTO_UNIT_MAX_S, phases=True)
        self._follow_phase(job, log)
        exit_text = (_read_text(log_path + ".exit") or "").strip()
        # Past the flash once verifying started: the EEPROM is written even if
        # the run ends without a result.
        flashed = job.phase == "verifying"
        warning = WARN_APPLIED if flashed else None
        path = parse_result_path(log)
        report = _read_json(path) if path else None
        error = None
        if exit_text == str(WRAPPER_BUSY_EXIT):
            error = ERR_LOCKED
        elif job.cancel:
            error = "cancelled"
        elif timed_out:
            error = "DCL did not finish in time"
        elif report is None:
            error = ("unreadable %s" % path) if path else (last_error_line(log) or "DCL produced no result")
        if error is not None:
            self._restore()
            self._finish(job, "error", error=error, applied=flashed, warning=warning)
            return
        outcome, applied, check, verify, error = auto_outcome(report)
        if outcome is None:
            self._restore()
            self._finish(job, "error", error=error, applied=flashed, warning=warning)
            return
        last = verify if verify is not None else check
        with self._lock:
            job.result = check
            if last is not None:
                cov_pct, data_pct = _num(last, "coverage_pct"), _num(last, "data_pct")
                if cov_pct is not None:
                    job.coverage_pct = cov_pct
                if data_pct is not None:
                    job.data_pct = data_pct
        self._restore()
        self._finish(job, "done", error=error, applied=applied,
                     warning=WARN_APPLIED if applied else None, outcome=outcome, verify=verify)

    # -- recording session --------------------------------------------------

    def _launch_session(self, session):
        if unit_alive(self._systemctl_state(SESSION_UNIT)):
            print("[calibration] stopping a session this process did not start")
            self._stop_unit_wait(SESSION_UNIT)
        with self._lock:
            if session.stop_requested:  # enable=0 before the launch ran
                session.launch = "failed"
                return
        cmd = ["systemd-run", "--unit=" + SESSION_UNIT, "--collect",
               "/bin/bash", self.session_script, session.side, session.calib_type]
        code, out = self._run(cmd, timeout=30)
        with self._lock:
            session.launch = "running" if code == 0 else "failed"
            stop_now = code == 0 and session.stop_requested
        if code != 0:
            print("[calibration] systemd-run calibration_session failed:", code, (out or "").strip())
        if stop_now:  # enable=0 raced the launch
            self._stop_unit_wait(SESSION_UNIT)

    def _stop_unit_wait(self, unit):
        self._run(["systemctl", "--no-block", "stop", unit], timeout=10)
        t0 = self._clock()
        while unit_alive(self._systemctl_state(unit)):
            if self._clock() - t0 >= STOP_WAIT_S:
                print("[calibration] %s still stopping after %d s" % (unit, STOP_WAIT_S))
                return
            self._sleep(0.25)

    def _stop_session(self):
        """enable=0: SIGTERM -> the script closes the bag and restores (S10).
        Also stops a session left over from a previous process."""
        if unit_alive(self._systemctl_state(SESSION_UNIT)):
            self._stop_unit_wait(SESSION_UNIT)

    def _read_progress(self, session, max_age_s):
        return progress_from_text(_read_text(self.progress_file), session.started_unix,
                                  self._wall(), max_age_s)

    @staticmethod
    def _recording(progress, duration_s):
        bag = (progress or {}).get("bag")
        rec_bytes = (progress or {}).get("bytes")
        rec_duration = (progress or {}).get("duration_s")
        return {
            "file": os.path.basename(bag) if isinstance(bag, str) and bag else None,
            "bytes": rec_bytes if isinstance(rec_bytes, int) else None,
            "duration_s": int(round(rec_duration)) if isinstance(rec_duration, (int, float)) else duration_s,
        }

    def _session_packet(self, now):
        """This tick's calibration_status packet, or None."""
        with self._lock:
            s = self.session
            if s is None:
                return None
            launch, stop_requested = s.launch, s.stop_requested
        duration_s = int(max(0.0, now - s.started))
        state = self._systemctl_state(SESSION_UNIT) if launch == "running" else launch
        ended = launch == "failed" or (launch == "running" and not unit_alive(state))
        if not ended:
            progress = self._read_progress(s, PROGRESS_MAX_AGE_S)
            fresh = self._read_progress(s, None)
            if fresh is not None:
                s.last_progress = fresh
            return {
                "active": 1,
                "camera_side": s.side,
                "calibration_type": s.calib_type,
                "recording": self._recording(fresh or s.last_progress, duration_s),
                "services": {"session": state, "capture": None},
                "progress": progress,
                "preview_track": None,
            }
        with self._lock:
            if self.session is not s:
                return None
            self.session = None
        progress = self._read_progress(s, None) or s.last_progress
        end_reason = "stopped" if stop_requested else "error"
        print("[calibration] session %s/%s ended: %s" % (s.calib_type, s.side, end_reason))
        return {
            "active": 0,
            "camera_side": s.side,
            "calibration_type": s.calib_type,
            "recording": self._recording(progress, duration_s),
            "progress": progress,
            "end_reason": end_reason,
        }

    # -- status -------------------------------------------------------------

    def tick(self):
        """Publish what is due: 1 Hz while a job is active, the final packet
        as soon as the work is over."""
        now = self._clock()
        depth_payload = None
        with self._lock:
            job = self.job
            if job is not None and (job.finished or self._last_depth_pub is None
                                    or now - self._last_depth_pub >= STATUS_PERIOD_S):
                depth_payload = job.payload(now)
                self._last_depth_pub = now
                if job.finished:
                    self.job = None
            session_due = self.session is not None and (
                self._last_session_pub is None or now - self._last_session_pub >= STATUS_PERIOD_S)
        if depth_payload is not None:
            self._publish(DEPTH_STATUS_SUFFIX, depth_payload)
        if session_due:
            packet = self._session_packet(now)
            self._last_session_pub = now
            if packet is not None:
                self._publish(CAMERA_STATUS_SUFFIX, packet)
