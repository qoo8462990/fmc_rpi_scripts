"""calibration_jobs: the depth/recording state machine against a fake clock,
process runner and publisher (no systemd, no MQTT)."""
import json
import os
import threading
import time

import pytest

from vio_lib import calibration_jobs as cj
from vio_lib.system_info import CapabilitiesCache

DRONE_ID = "a1b2c3"
CAMERA_SETTING_ALL = (
    "export down_front_camera_id='18443010A1'\n"
    "export right_left_camera_id=\"18443010B2\"\n"
    "export up_back_camera_id=18443010C3\n"
)


class FakeClock(object):
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


class FakeRunner(object):
    """Answers the commands calibration_jobs runs. `on_run[unit]` simulates the
    transient unit: it writes the log/exit files systemd-run would produce."""

    def __init__(self):
        self.calls = []
        self.arm = "disarmed"
        self.arm_code = 0
        self.units = {}
        self.on_run = {}
        self.systemd_run_code = 0
        self.restore_gate = None    # threading.Event: restore blocks until set
        self.lock = threading.Lock()

    def __call__(self, argv, timeout=None):
        with self.lock:
            self.calls.append(list(argv))
        if argv[:2] == ["systemctl", "is-active"]:
            return 0, self.units.get(argv[2], "inactive") + "\n"
        if argv[0] == "systemctl" and "stop" in argv:
            self.units[argv[-1]] = "inactive"
            return 0, ""
        if argv[0] == "systemd-run":
            unit = argv[1].split("=", 1)[1]
            if self.systemd_run_code != 0:
                return self.systemd_run_code, "Failed to start transient service unit"
            self.units[unit] = "active"
            if unit in self.on_run:
                self.on_run[unit](argv)
            return 0, "Running as unit: %s.service\n" % unit
        if argv[-1] == "arm-state":
            return self.arm_code, "waiting for /odom_manager/arm_state\n%s\n" % self.arm
        if argv[-1] == "restore":
            if self.restore_gate is not None:
                self.restore_gate.wait(10)
            return 0, "restored oak_ros_node\n"
        raise AssertionError("unexpected command %r" % argv)

    def ran(self, *needle):
        return [c for c in self.calls if all(n in c for n in needle)]


@pytest.fixture
def env(tmp_path):
    """A drone: profile flag on, dcl binary installed, all six sides."""
    root = tmp_path
    (root / "dynamic_env.conf").write_text("#[Warning] generated\nDRONE_ENV_TYPE=indoor\nOAK_EEPROM_CALIBRATION=1\n")
    (root / "oak_dcl_node").write_text("")
    (root / "serial_number").write_text(DRONE_ID + "\n")
    cfg = root / "individual_config" / DRONE_ID / "config" / "oak_config"
    cfg.mkdir(parents=True)
    (cfg / "camera_setting.sh").write_text(CAMERA_SETTING_ALL)
    (root / "results").mkdir()
    return root


class Harness(object):
    def __init__(self, root, inline=True):
        self.root = root
        self.clock = FakeClock()
        self.wall = FakeClock(1.7e9)
        self.runner = FakeRunner()
        self.published = []
        self.threads = []

        def spawn(fn):
            if inline:
                fn()
            else:
                t = threading.Thread(target=fn)
                t.daemon = True
                t.start()
                self.threads.append(t)

        def sleep(_dt):
            if not inline:
                time.sleep(0.002)

        self.jobs = cj.CalibrationJobs(
            publish=lambda suffix, p: self.published.append((self.clock(), suffix, json.loads(json.dumps(p)))),
            runner=self.runner, clock=self.clock, wall=self.wall, spawn=spawn, sleep=sleep,
            timestamp=lambda: 123, env_path=str(root / "dynamic_env.conf"),
            dcl_binary=str(root / "oak_dcl_node"), config_root=str(root / "individual_config"),
            id_file=str(root / "serial_number"), progress_file=str(root / "progress.json"),
            log_dir=str(root / "logs"), wrapper="/w/oak_calibration.sh", session_script="/w/record.sh")

    def depth(self, action, side="front", job_id=None):
        p = {"pkg_type": "cmd", "pkg_id": "depth_calibration_cmd", "action": action,
             "camera_side": side, "ack": 0}
        if job_id is not None:
            p["job_id"] = job_id
        return self.jobs.handle(p)

    def camera(self, side="front", enable=1, calib_type="static"):
        return self.jobs.handle({"pkg_type": "cmd", "pkg_id": "camera_calibration_cmd",
                                 "action": "CAMERA_CALIBRATION", "camera_side": side,
                                 "enable": enable, "calibration_type": calib_type})

    def statuses(self, suffix):
        return [p for (_, s, p) in self.published if s == suffix]

    def dcl_unit(self, mode_reports):
        """systemd-run of oak_calibration.sh dcl: writes the log with the
        coverage lines + RESULT line and the result JSON (S3/S9)."""
        def run(argv):
            log = argv[argv.index("-c") + 2]
            mode = argv[argv.index("dcl") + 2]
            report, exit_code = mode_reports[mode]
            lines = ["Stopping oak_ros_node oak_ros_node2 oak_ros_node3", "  coverage 45.0 %, data 63.6 %"]
            if report is not None:
                path = str(self.root / "results" / ("MX123_BC_20261005_120000_%s.json" % mode))
                with open(path, "w") as f:
                    json.dump(report, f)
                lines += ["  coverage 90.6 %, data 100.0 %", "RESULT " + path]
            else:
                lines += ["Error: device not found"]
            with open(log, "w") as f:
                f.write("\n".join(lines) + "\n")
            with open(log + ".exit", "w") as f:
                f.write("%d\n" % exit_code)
            self.runner.units["depth_calibration_job"] = "inactive"
        self.runner.on_run["depth_calibration_job"] = run


RESULT_REPAIR = {"grade": "repair", "rotation_change_deg": [0.039, 0.979, 0.003], "rotation_deg": 0.9798,
                 "sampson_current_px": 1.086, "sampson_achievable_px": 0.283,
                 "depth_error_pct": {"1": 1.0, "2": 2.0, "5": 5.0, "10": 10.0}}


def calibrate_report(grade="repair", status="calibrated"):
    result = dict(RESULT_REPAIR, grade=grade)
    return {"status": status, "grade": grade, "result": result, "coverage_pct": 90.6, "data_pct": 100.0,
            "new_calibration": "/r/MX123_BC_20261005_120000_new_calibration.json"}


def run_check(h, grade="repair", side="front"):
    h.dcl_unit({"calibrate": (calibrate_report(grade), 0), "apply": ({"status": "applied"}, 0)})
    ack = h.depth("CHECK", side)
    assert ack["ack"] == 1, ack
    h.jobs.tick()
    return ack


# ---------------------------------------------------------------------------
# Ack shape and refusals (S13 / S15)
# ---------------------------------------------------------------------------

def test_preview_is_refused_on_rb5(env):
    h = Harness(env)
    for action in ("PREVIEW_START", "PREVIEW_STOP"):
        ack = h.depth(action)
        assert ack == {"pkg_type": "res", "pkg_id": "depth_calibration_cmd", "action": action,
                       "camera_side": "front", "ack": 0, "timestamp": 123,
                       "error": "preview not supported on this drone"}


def test_flag_off_or_no_dcl_binary_is_disabled(env):
    h = Harness(env)
    (env / "dynamic_env.conf").write_text("DRONE_ENV_TYPE=indoor\n")
    assert h.depth("CHECK")["error"] == "depth calibration disabled"
    (env / "dynamic_env.conf").write_text("OAK_EEPROM_CALIBRATION=0\n")
    assert h.depth("CHECK")["error"] == "depth calibration disabled"
    (env / "dynamic_env.conf").write_text("OAK_EEPROM_CALIBRATION=1\n")
    os.remove(str(env / "oak_dcl_node"))
    assert h.depth("APPLY", job_id="x")["error"] == "depth calibration disabled"
    assert not h.runner.ran("systemd-run")


def test_armed_refuses_and_unknown_allows(env):
    h = Harness(env)
    h.runner.arm = "armed"
    assert h.depth("CHECK")["error"] == "drone is armed"
    assert h.camera()["error"] == "drone is armed"
    assert not h.runner.ran("systemd-run")
    # unknown arm state (no publisher / wrapper failed / timed out) -> allow
    for arm, code in (("unknown", 0), ("armed", None), ("garbage", 0)):
        h = Harness(env)
        h.runner.arm, h.runner.arm_code = arm, code
        ack = run_check(h)
        assert ack["ack"] == 1 and isinstance(ack["job_id"], str)


def test_side_not_on_this_airframe(env):
    cfg = env / "individual_config" / DRONE_ID / "config" / "oak_config" / "camera_setting.sh"
    cfg.write_text("export down_front_camera_id='18443010A1'\nexport right_left_camera_id=''\n")
    h = Harness(env)
    assert h.depth("CHECK", "left")["error"] == "side not on this airframe"
    assert h.camera("up")["error"] == "side not on this airframe"
    assert run_check(h, side="down")["ack"] == 1


def test_busy_refuses_everything_until_the_job_finishes(env):
    h = Harness(env, inline=False)
    h.runner.on_run["depth_calibration_job"] = lambda argv: None    # stays running
    ack = h.depth("CHECK", "front")
    assert ack["ack"] == 1
    _wait_for(lambda: h.runner.ran("systemd-run"))
    assert h.depth("CHECK", "down")["error"] == "depth calibration in progress"
    assert h.depth("APPLY", "front", job_id=ack["job_id"])["error"] == "depth calibration in progress"
    assert h.camera("down")["error"] == "depth calibration in progress"
    h.runner.units["depth_calibration_job"] = "inactive"
    for t in h.threads:
        t.join(5)
        assert not t.is_alive()
    h.jobs.tick()
    assert h.jobs.job is None, "final packet sent, no longer busy"


def test_session_blocks_depth_and_other_sessions(env):
    h = Harness(env)
    assert h.camera("front", 1, "static")["ack"] == 1
    assert h.depth("CHECK", "front")["error"] == "calibration session active: static/front"
    assert h.camera("left", 1, "static")["error"] == "calibration session active: static/front"
    assert h.camera("front", 1, "dynamic")["error"] == "calibration session active: static/front"


# ---------------------------------------------------------------------------
# CHECK -> APPLY
# ---------------------------------------------------------------------------

def test_check_runs_calibrate_in_transient_unit_and_reports_result(env):
    h = Harness(env)
    ack = run_check(h)
    assert ack["job_id"].startswith("dc-")
    assert {"pkg_type", "pkg_id", "action", "camera_side", "ack", "job_id", "timestamp"} == set(ack)
    run = h.runner.ran("systemd-run")[0]
    assert run[:3] == ["systemd-run", "--unit=depth_calibration_job", "--collect"]
    assert not any(a.startswith("--property") or a.startswith("-p") for a in run)
    assert run[-7:] == ["/bin/bash", "/w/oak_calibration.sh", "dcl", "front", "calibrate", "--timeout", "120"]
    assert h.runner.ran("/w/oak_calibration.sh", "restore")
    final = h.statuses("depth_calibration_status")[-1]
    assert final["active"] == 0 and final["phase"] == "done"
    assert final["job_id"] == ack["job_id"] and final["camera_side"] == "front"
    assert final["result"]["grade"] == "repair" and final["result"]["depth_error_pct"]["10"] == 10.0
    assert final["coverage_pct"] == 90.6 and final["data_pct"] == 100.0
    assert final["applied"] is False and "error" not in final
    rec = h.jobs.checks["front"]
    assert rec.check_json.endswith("_calibrate.json")
    assert rec.new_calibration == "/r/MX123_BC_20261005_120000_new_calibration.json"
    h.jobs.tick()
    assert len(h.statuses("depth_calibration_status")) == 1, "exactly one final packet"


def test_apply_needs_same_job_id_and_fresh_check(env):
    h = Harness(env)
    job_id = run_check(h)["job_id"]
    assert h.depth("APPLY", "front", job_id="dc-other")["error"] == "stale check, run CHECK again"
    assert h.depth("APPLY", "front")["error"] == "stale check, run CHECK again"
    assert h.depth("APPLY", "down", job_id=job_id)["error"] == "stale check, run CHECK again"
    h.clock.t += cj.APPLY_MAX_AGE_S + 1
    assert h.depth("APPLY", "front", job_id=job_id)["error"] == "stale check, run CHECK again"
    assert len(h.runner.ran("systemd-run")) == 1


def test_apply_flashes_the_checked_files_and_reports_applied(env):
    h = Harness(env)
    job_id = run_check(h)["job_id"]
    h.clock.t += 9 * 60
    ack = h.depth("APPLY", "front", job_id=job_id)
    assert ack["ack"] == 1 and ack["job_id"] == job_id
    run = h.runner.ran("systemd-run")[-1]
    assert run[-9:] == ["/w/oak_calibration.sh", "dcl", "front", "apply", "--calibration",
                        "/r/MX123_BC_20261005_120000_new_calibration.json", "--check-json",
                        str(env / "results" / "MX123_BC_20261005_120000_calibrate.json"), "--yes"]
    h.jobs.tick()
    final = h.statuses("depth_calibration_status")[-1]
    assert (final["active"], final["phase"], final["applied"], final["job_id"]) == (0, "done", True, job_id)
    assert final["warning"] == "camera–IMU calibration may need re-verification"
    assert "front" not in h.jobs.checks, "one APPLY per CHECK"
    assert h.depth("APPLY", "front", job_id=job_id)["error"] == "stale check, run CHECK again"


def test_apply_refused_unless_grade_is_repair(env):
    for grade in ("ok", "factory", "insufficient"):
        h = Harness(env)
        job_id = run_check(h, grade=grade)["job_id"]
        assert h.statuses("depth_calibration_status")[-1]["result"]["grade"] == grade
        assert h.depth("APPLY", "front", job_id=job_id)["error"] == "grade is %s, nothing to apply" % grade


def test_apply_failure_is_an_error_packet(env):
    h = Harness(env)
    job_id = run_check(h)["job_id"]
    h.dcl_unit({"apply": ({"status": "refused", "refused": ["EEPROM extrinsic changed since the check"]}, 1)})
    assert h.depth("APPLY", "front", job_id=job_id)["ack"] == 1
    h.jobs.tick()
    final = h.statuses("depth_calibration_status")[-1]
    assert (final["phase"], final["applied"], final["error"]) == \
        ("error", False, "EEPROM extrinsic changed since the check")


def test_check_without_result_line_or_timeout_is_an_error(env):
    h = Harness(env)
    h.dcl_unit({"calibrate": (None, 1)})
    h.depth("CHECK")
    h.jobs.tick()
    final = h.statuses("depth_calibration_status")[-1]
    assert (final["active"], final["phase"], final["error"]) == (0, "error", "Error: device not found")
    assert "front" not in h.jobs.checks
    assert h.runner.ran("restore")

    h = Harness(env)
    h.dcl_unit({"calibrate": ({"status": "timeout", "grade": "insufficient", "data_pct": 63.6}, 0)})
    h.depth("CHECK")
    h.jobs.tick()
    final = h.statuses("depth_calibration_status")[-1]
    assert final["phase"] == "error" and final["error"].startswith("no DCL result in time")
    assert final["data_pct"] == 63.6


def test_systemd_run_failure_is_an_error_packet(env):
    h = Harness(env)
    h.runner.systemd_run_code = 1
    assert h.depth("CHECK")["ack"] == 1
    h.jobs.tick()
    final = h.statuses("depth_calibration_status")[-1]
    assert final["phase"] == "error" and final["error"].startswith("cannot start depth_calibration_job")


# ---------------------------------------------------------------------------
# CANCEL
# ---------------------------------------------------------------------------

def test_cancel_stops_the_unit_restores_and_ends_in_error(env):
    h = Harness(env, inline=False)
    h.runner.on_run["depth_calibration_job"] = lambda argv: None   # runs until stopped
    ack = h.depth("CHECK")
    assert h.depth("CANCEL", job_id="dc-wrong")["error"] == "job_id does not match the active job"
    c = h.depth("CANCEL", "front")
    assert (c["ack"], c["job_id"]) == (1, ack["job_id"])
    for t in h.threads:
        t.join(5)
    assert h.runner.ran("systemctl", "stop", "depth_calibration_job")
    assert h.runner.ran("restore")
    h.jobs.tick()
    final = h.statuses("depth_calibration_status")[-1]
    assert (final["active"], final["phase"], final["error"]) == (0, "error", "cancelled")
    assert "front" not in h.jobs.checks
    assert h.depth("CANCEL")["error"] == "no active job"


def test_cancel_refused_while_applying(env):
    h = Harness(env)
    job_id = run_check(h)["job_id"]
    h.jobs.job = cj.DepthJob(job_id, "front", "apply", h.clock())   # APPLY in flight
    assert h.depth("CANCEL")["error"] == "cannot cancel while flashing the EEPROM"


# ---------------------------------------------------------------------------
# Status timing: 1 Hz, no gap > 5 s, including stop/restore
# ---------------------------------------------------------------------------

def _wait_for(cond, limit=5.0):
    t0 = time.time()
    while not cond():
        assert time.time() - t0 < limit, "condition not reached"
        time.sleep(0.005)


def test_status_has_no_gap_over_5s_across_the_whole_job(env):
    h = Harness(env, inline=False)
    h.runner.on_run["depth_calibration_job"] = lambda argv: None
    gate = threading.Event()
    h.runner.restore_gate = gate
    report_path = str(env / "results" / "MX_AD_1_calibrate.json")
    with open(report_path, "w") as f:
        json.dump(calibrate_report("ok"), f)

    ack = h.depth("CHECK", "down")
    _wait_for(lambda: h.runner.ran("systemd-run"))
    log = os.path.join(str(env / "logs"), ack["job_id"] + "_check.log")
    t_start = h.clock()
    for step in range(200):                       # 100 s of fake time, 0.5 s steps
        h.clock.t += 0.5
        elapsed = h.clock() - t_start
        if step == 20:                            # live progress from the unit's log
            with open(log, "w") as f:
                f.write("  coverage 45.0 %, data 63.6 %\n")
        if step == 120:                           # DCL done: RESULT line, unit exits
            with open(log, "a") as f:
                f.write("RESULT %s\n" % report_path)
            h.runner.units["depth_calibration_job"] = "inactive"
            _wait_for(lambda: h.jobs.job.phase == "result")
        if step == 180:                           # restore finishes
            gate.set()
            _wait_for(lambda: h.jobs.job is None or h.jobs.job.finished)
        if step == 40:
            _wait_for(lambda: h.jobs.job.data_pct == 63.6)
        h.jobs.tick()
        if h.jobs.job is None:
            break
    times = [t for (t, s, _) in h.published if s == "depth_calibration_status"]
    packets = h.statuses("depth_calibration_status")
    gaps = [b - a for a, b in zip(times, times[1:])]
    assert max(gaps) <= 1.0 and max(gaps) < 5.0
    assert times[0] - t_start <= 1.0
    phases = [p["phase"] for p in packets]
    assert phases[0] == "checking" and "result" in phases and phases[-1] == "done"
    assert [p["active"] for p in packets].count(0) == 1 and packets[-1]["active"] == 0
    assert any(p["data_pct"] == 63.6 for p in packets if p["phase"] == "checking")
    assert all(p["job_id"] == ack["job_id"] for p in packets if "result" in p)
    assert packets[-1]["elapsed_s"] >= 90


# ---------------------------------------------------------------------------
# Recording sessions (camera_calibration_cmd)
# ---------------------------------------------------------------------------

def write_progress(env, ts, **over):
    p = {"mode": "static", "side": "front", "frames": 120, "tags": None, "coverage_pct": None,
         "complete": 0, "motion": None, "ended": 0,
         "bag": "/home/avilon/multi_vio_v2_ws/Runtime_Log/calibration_bags/front_static_20261005_120000.bag",
         "bytes": 52428800, "duration_s": 12.4, "ts": ts}
    p.update(over)
    (env / "progress.json").write_text(json.dumps(p))


def test_recording_start_status_idempotent_and_stop(env):
    h = Harness(env)
    ack = h.camera("front", 1, "static")
    assert ack == {"pkg_type": "res", "pkg_id": "camera_calibration_cmd", "action": "CAMERA_CALIBRATION",
                   "camera_side": "front", "ack": 1, "timestamp": 123, "enable": 1,
                   "calibration_type": "static"}
    run = h.runner.ran("systemd-run")[0]
    assert run == ["systemd-run", "--unit=calibration_session", "--collect", "/bin/bash", "/w/record.sh",
                   "front", "static"]
    assert h.camera("front", 1, "static")["ack"] == 1, "same side+type is idempotent"
    assert len(h.runner.ran("systemd-run")) == 1

    h.wall.t += 1.0
    write_progress(env, h.wall() - 0.5)
    h.jobs.tick()
    p = h.statuses("calibration_status")[-1]
    assert p["active"] == 1 and p["camera_side"] == "front" and p["calibration_type"] == "static"
    assert p["services"] == {"session": "active", "capture": None}
    assert p["preview_track"] is None
    assert p["recording"] == {"file": "front_static_20261005_120000.bag", "bytes": 52428800, "duration_s": 12}
    assert "ts" not in p["progress"] and p["progress"]["frames"] == 120

    h.wall.t += 10                                   # progress file now stale
    h.clock.t += 1
    h.jobs.tick()
    assert h.statuses("calibration_status")[-1]["progress"] is None

    stop = h.camera("front", 0, "static")
    assert stop["ack"] == 1 and stop["enable"] == 0
    assert h.runner.ran("systemctl", "--no-block", "stop", "calibration_session")
    h.clock.t += 1
    h.jobs.tick()
    final = h.statuses("calibration_status")[-1]
    assert final["active"] == 0 and final["end_reason"] == "stopped"
    assert final["recording"]["file"] == "front_static_20261005_120000.bag"
    assert final["progress"]["frames"] == 120, "last progress, staleness ignored"
    h.clock.t += 1
    h.jobs.tick()
    assert [p["active"] for p in h.statuses("calibration_status")].count(0) == 1
    assert h.jobs.session is None
    assert h.camera("front", 0)["ack"] == 1, "stop with nothing running is idempotent"


def test_recording_unit_failure_ends_with_error_and_never_complete(env):
    h = Harness(env)
    h.camera("back", 1, "dynamic")
    write_progress(env, h.wall(), complete=1, ended=1)
    h.runner.units["calibration_session"] = "failed"
    h.jobs.tick()
    final = h.statuses("calibration_status")[-1]
    assert final["active"] == 0 and final["end_reason"] == "error"

    h = Harness(env)
    h.runner.systemd_run_code = 1
    h.camera("back", 1, "dynamic")
    h.jobs.tick()
    assert h.statuses("calibration_status")[-1]["end_reason"] == "error"


def test_progress_from_an_older_session_is_ignored(env):
    h = Harness(env)
    write_progress(env, h.wall() - 100)
    h.camera("front", 1, "static")
    h.jobs.tick()
    p = h.statuses("calibration_status")[-1]
    assert p["progress"] is None and p["recording"]["file"] is None


def test_invalid_camera_command(env):
    h = Harness(env)
    assert h.camera("sideways")["ack"] == 0
    assert h.camera("front", 1, "fast")["error"] == "invalid calibration_type (expected static|dynamic)"


# ---------------------------------------------------------------------------
# Parsing and capabilities (S7, S9, S14)
# ---------------------------------------------------------------------------

def test_result_and_coverage_parsing():
    log = "Stopping units\n  coverage 45.2 %, data 63.6 %\nRESULT /a/x_calibrate.json\nRESULT /b/y_calibrate.json\n"
    assert cj.parse_result_path(log) == "/b/y_calibrate.json"
    assert cj.parse_result_path("no result\n") is None
    assert cj.parse_coverage(log) == (45.2, 63.6)
    assert cj.parse_coverage("  DCL: Not enough data") is None
    report = {"status": "calibrated", "grade": "repair", "result": RESULT_REPAIR}
    assert cj.check_outcome(report, "/d/M_AD_1_calibrate.json")[2] == "/d/M_AD_1_new_calibration.json"


def test_sides_from_camera_setting():
    assert cj.sides_from_camera_setting(CAMERA_SETTING_ALL) == ["front", "down", "left", "right", "up", "back"]
    two = "export down_front_camera_id='X'\n#export up_back_camera_id='Y'\nexport right_left_camera_id=\n"
    assert cj.sides_from_camera_setting(two) == ["front", "down"]
    assert cj.sides_from_camera_setting(None) == []


def test_rectification_source():
    assert cj.rectification_source(["eeprom", "eeprom"]) == "eeprom"
    assert cj.rectification_source(["mesh_file", "off"]) == "mesh_file"
    assert cj.rectification_source(["eeprom", "mesh_file"]) == "mixed"
    assert cj.rectification_source(["eeprom", "off"]) == "eeprom"
    assert cj.rectification_source(["off"]) is None
    assert cj.rectification_source([]) is None


def test_capabilities_read_from_the_drone(env, monkeypatch):
    rect = env / "rect"
    rect.mkdir()
    (rect / "oak_rectification_MX1.json").write_text('{"AD":"eeprom","BC":"eeprom"}')
    (rect / "oak_rectification_MX2.json").write_text('{"AD":"mesh_file","BC":"off"}')
    (rect / "other.json").write_text('{"AD":"mesh_file"}')
    values = cj.read_rectification_values(str(rect))
    sides = cj.read_sides(str(env / "individual_config"), str(env / "serial_number"))
    on = cj.depth_enabled(str(env / "dynamic_env.conf"), str(env / "oak_dcl_node"))
    assert cj.capabilities(on, sides, values) == {
        "depth_calibration": 1, "calibration_record": 1, "depth_preview": 0,
        "rectification_source": "mixed", "sides": ["front", "down", "left", "right", "up", "back"]}
    (env / "dynamic_env.conf").write_text("OAK_EEPROM_CALIBRATION=0\n")
    on = cj.depth_enabled(str(env / "dynamic_env.conf"), str(env / "oak_dcl_node"))
    caps = cj.capabilities(on, [], [])
    assert caps == {"calibration_record": 1, "depth_preview": 0, "sides": []}
    assert cj.read_sides(str(env / "individual_config"), str(env / "missing")) == []


def test_capabilities_cache_reads_at_most_every_5s():
    clock = FakeClock(0.0)
    reads = []
    cache = CapabilitiesCache(ttl_s=5.0, read=lambda: reads.append(1) or {"n": len(reads)}, clock=clock)
    for _ in range(10):                  # 10 s at 1 Hz
        cache.get()
        clock.t += 1.0
    assert len(reads) == 2
