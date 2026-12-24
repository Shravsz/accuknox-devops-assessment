"""Tests for system_health.py. All system metrics are fake, so results never vary."""

from __future__ import annotations

import time
from pathlib import Path
from types import SimpleNamespace

import psutil
import pytest

import system_health


class FakeProcess:
    """Like psutil: the first CPU reading is 0, the second is the real value."""

    def __init__(self, pid: int, cpu: float = 0.0, error: Exception | None = None) -> None:
        self.pid = pid
        self.cpu = cpu
        self.error = error
        self.readings = 0

    def name(self) -> str:
        return f"process-{self.pid}"

    def cpu_percent(self) -> float:
        self.readings += 1
        if self.readings == 1:
            return 0.0
        if self.error:
            raise self.error
        return self.cpu

    def memory_percent(self) -> float:
        return 1.0


@pytest.fixture
def system(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """A healthy fake machine with 4 cores. Tests change its values."""
    fake = SimpleNamespace(cpu=10.0, memory=20.0, disk=30.0, pids=100, processes=[])
    monkeypatch.setattr(psutil, "cpu_percent", lambda: fake.cpu)
    monkeypatch.setattr(psutil, "cpu_count", lambda: 4)
    monkeypatch.setattr(psutil, "virtual_memory", lambda: SimpleNamespace(percent=fake.memory))
    monkeypatch.setattr(psutil, "disk_usage", lambda path: SimpleNamespace(percent=fake.disk))
    monkeypatch.setattr(psutil, "pids", lambda: list(range(fake.pids)))
    monkeypatch.setattr(psutil, "process_iter", lambda: iter(fake.processes))
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    return fake


def run(tmp_path: Path, *options: str) -> tuple[int, str]:
    """Run the script and return its exit code and what it wrote to the log file."""
    log_file = tmp_path / "health.log"
    code = system_health.main(["--log-file", str(log_file), *options])
    return code, log_file.read_text()


def test_healthy_system_exits_0(system: SimpleNamespace, tmp_path: Path) -> None:
    code, output = run(tmp_path)
    assert code == 0
    assert "ALERT" not in output


@pytest.mark.parametrize(
    ("metric", "value", "message"),
    [
        ("cpu", 80.1, "ALERT CPU usage: 80.1% (limit 80%)"),
        ("memory", 95.0, "ALERT Memory usage: 95% (limit 90%)"),
        ("disk", 91.0, "ALERT Disk usage of /: 91% (limit 90%)"),
        ("pids", 1001, "ALERT Running processes: 1001 (limit 1000)"),
    ],
)
def test_each_metric_alerts_on_console_and_in_log(
    system: SimpleNamespace,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    metric: str,
    value: float,
    message: str,
) -> None:
    setattr(system, metric, value)
    code, output = run(tmp_path)
    assert code == 1
    assert message in output
    assert message in capsys.readouterr().out


def test_value_equal_to_the_limit_is_not_an_alert(system: SimpleNamespace, tmp_path: Path) -> None:
    system.cpu = 80.0
    assert run(tmp_path)[0] == 0


def test_process_cpu_uses_the_second_reading_and_all_cores(system: SimpleNamespace) -> None:
    system.processes = [FakeProcess(1, cpu=200.0)]
    _, usages = system_health.measure_cpu()
    assert usages[0].cpu_percent == 50.0  # 2 of 4 cores


def test_unreadable_processes_are_skipped(system: SimpleNamespace) -> None:
    system.processes = [
        FakeProcess(1, error=psutil.NoSuchProcess(1)),
        FakeProcess(2, error=psutil.AccessDenied(2)),
        FakeProcess(3, cpu=40.0),
    ]
    _, usages = system_health.measure_cpu()
    assert [usage.pid for usage in usages] == [3]


def test_top_processes_are_sorted_and_limited(system: SimpleNamespace, tmp_path: Path) -> None:
    system.processes = [FakeProcess(pid, cpu=pid * 10.0) for pid in range(1, 8)]
    _, output = run(tmp_path)
    by_cpu = output.split("by CPU:")[1].split("by memory:")[0]
    assert by_cpu.index("process-7") < by_cpu.index("process-3")
    assert "process-2" not in by_cpu


@pytest.mark.parametrize("log_file", ["/no-such-folder/health.log", "/dev/full"])
def test_unwritable_log_file_exits_2(
    system: SimpleNamespace, capsys: pytest.CaptureFixture[str], log_file: str
) -> None:
    # /dev/full opens normally, but every write fails with "No space left on device".
    assert system_health.main(["--log-file", log_file]) == 2
    assert "ERROR" in capsys.readouterr().err


@pytest.mark.parametrize(
    "options",
    [
        ["--cpu-threshold", "101"],
        ["--memory-threshold", "nan"],
        ["--disk-threshold", "high"],
        ["--process-threshold", "0"],
        ["--interval", "0"],
        ["--disk-path", "/no-such-folder"],
    ],
)
def test_invalid_options_exit_2(options: list[str]) -> None:
    with pytest.raises(SystemExit) as error:
        system_health.parse_args(options)
    assert error.value.code == 2


@pytest.mark.parametrize(("first_cpu", "expected_code"), [(10.0, 0), (99.0, 1)])
def test_continuous_mode_stops_on_ctrl_c_and_remembers_alerts(
    system: SimpleNamespace,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    first_cpu: float,
    expected_code: int,
) -> None:
    system.cpu = first_cpu
    waits = []

    def fake_sleep(seconds: float) -> None:
        if seconds != 60:
            return  # The CPU sample, not the wait between checks.
        waits.append(seconds)
        system.cpu = 10.0  # Healthy from the second check on.
        if len(waits) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(time, "sleep", fake_sleep)
    code, output = run(tmp_path, "--continuous", "--interval", "60")
    assert code == expected_code
    assert output.count("Result:") == 2
    assert "Stopped by Ctrl+C" in output
