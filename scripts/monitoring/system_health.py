#!/usr/bin/env python3
"""Check CPU, memory, disk space and running processes on a Linux machine.

Every result goes to the console and to a log file. A value above its limit is
an ALERT. Exit codes: 0 healthy, 1 alert, 2 script error.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from dataclasses import dataclass

try:
    import psutil
except ImportError:
    print("ERROR: psutil is missing. Run: pip install -r requirements.txt", file=sys.stderr)
    sys.exit(2)

EXIT_HEALTHY = 0
EXIT_ALERT = 1
EXIT_ERROR = 2

CPU_SAMPLE_SECONDS = 1.0
TOP_COUNT = 5

log = logging.getLogger("system_health")


@dataclass(frozen=True)
class Metric:
    """One measured value and the limit it must not exceed."""

    name: str
    value: float
    limit: float
    unit: str = "%"

    @property
    def exceeded(self) -> bool:
        return self.value > self.limit


@dataclass(frozen=True)
class ProcessUsage:
    pid: int
    name: str
    cpu_percent: float
    memory_percent: float


def measure_cpu() -> tuple[float, list[ProcessUsage]]:
    """Measure total and per-process CPU over the same short interval.

    CPU usage is "time used between two readings", so psutil needs a first
    reading to compare with. The first call always returns 0 and is ignored.
    """
    processes = list(psutil.process_iter())
    for process in processes:
        try:
            process.cpu_percent()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass  # The second reading skips this process too.
    psutil.cpu_percent()

    time.sleep(CPU_SAMPLE_SECONDS)

    total = psutil.cpu_percent()
    # psutil reports 100% per core. Divide by the number of cores, so that 100%
    # means the whole machine, as it does for the total.
    cores = psutil.cpu_count() or 1
    usages = []
    for process in processes:
        try:
            usages.append(
                ProcessUsage(
                    pid=process.pid,
                    name=process.name(),
                    cpu_percent=process.cpu_percent() / cores,
                    memory_percent=process.memory_percent(),
                )
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue  # It exited, or we may not read it. Skip only this one.
    return total, usages


def log_top_processes(usages: list[ProcessUsage]) -> None:
    by_cpu = sorted(usages, key=lambda usage: usage.cpu_percent, reverse=True)
    by_memory = sorted(usages, key=lambda usage: usage.memory_percent, reverse=True)
    for title, ranking in (("CPU", by_cpu), ("memory", by_memory)):
        log.info("Top %d processes by %s:", TOP_COUNT, title)
        for usage in ranking[:TOP_COUNT]:
            log.info(
                "  pid %-8d cpu %5.1f%%  memory %5.1f%%  %s",
                usage.pid,
                usage.cpu_percent,
                usage.memory_percent,
                usage.name,
            )


def run_check(args: argparse.Namespace) -> bool:
    """Check everything once. Return True if any limit was exceeded."""
    cpu_total, usages = measure_cpu()
    metrics = [
        Metric("CPU usage", cpu_total, args.cpu_threshold),
        Metric("Memory usage", psutil.virtual_memory().percent, args.memory_threshold),
        Metric(f"Disk usage of {args.disk_path}", psutil.disk_usage(args.disk_path).percent,
               args.disk_threshold),
        Metric("Running processes", len(psutil.pids()), args.process_threshold, unit=""),
    ]
    for metric in metrics:
        level, status = (logging.WARNING, "ALERT") if metric.exceeded else (logging.INFO, "OK")
        log.log(level, "%-5s %s: %g%s (limit %g%s)", status, metric.name,
                metric.value, metric.unit, metric.limit, metric.unit)
    log_top_processes(usages)

    alert = any(metric.exceeded for metric in metrics)
    log.info("Result: %s", "ALERT" if alert else "HEALTHY")
    return alert


def monitor(args: argparse.Namespace) -> int:
    """Run once, or repeat until Ctrl+C. Return the exit code."""
    exit_code = EXIT_ERROR  # Nothing has been checked yet.
    try:
        while True:
            if run_check(args):
                exit_code = EXIT_ALERT
            elif exit_code != EXIT_ALERT:  # One alert is remembered until the end.
                exit_code = EXIT_HEALTHY
            if not args.continuous:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        log.info("Stopped by Ctrl+C")
    return exit_code


class StrictFileHandler(logging.FileHandler):
    """Stop on a write error, such as a full disk, instead of carrying on."""

    def handleError(self, record: logging.LogRecord) -> None:
        # logging calls this while it is handling the write error; raise it again.
        raise


def set_up_logging(log_file: str) -> None:
    """Send every message to the console and to the log file."""
    handlers: list[logging.Handler] = [
        logging.StreamHandler(sys.stdout),
        StrictFileHandler(log_file, encoding="utf-8"),
    ]
    for handler in handlers:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s"))
    log.handlers = handlers
    log.setLevel(logging.INFO)


def percentage(text: str) -> float:
    value = float(text)
    if not 0 <= value <= 100:
        raise argparse.ArgumentTypeError(f"{text} is not between 0 and 100")
    return value


def process_limit(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError(f"{text} is not 1 or more")
    return value


def interval_seconds(text: str) -> float:
    value = float(text)
    if not 1 <= value <= 86400:
        raise argparse.ArgumentTypeError(f"{text} is not between 1 and 86400 seconds")
    return value


def existing_path(text: str) -> str:
    if not os.path.exists(text):
        raise argparse.ArgumentTypeError(f"{text} does not exist")
    return text


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check CPU, memory, disk space and running processes on Linux.",
        epilog="Exit codes: 0 healthy, 1 a limit was exceeded, 2 script error. "
        "With --continuous, 1 means at least one check raised an alert.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--cpu-threshold", type=percentage, default=80, metavar="PERCENT",
                        help="alert when total CPU usage is above this")
    parser.add_argument("--memory-threshold", type=percentage, default=90, metavar="PERCENT",
                        help="alert when memory usage is above this")
    parser.add_argument("--disk-threshold", type=percentage, default=90, metavar="PERCENT",
                        help="alert when disk usage is above this")
    parser.add_argument("--process-threshold", type=process_limit, default=1000, metavar="COUNT",
                        help="alert when more processes than this are running")
    parser.add_argument("--disk-path", type=existing_path, default="/", metavar="PATH",
                        help="check the filesystem that holds this path")
    parser.add_argument("--log-file", default="system_health.log", metavar="FILE",
                        help="add results to this file")
    parser.add_argument("--continuous", action="store_true",
                        help="keep checking until Ctrl+C")
    parser.add_argument("--interval", type=interval_seconds, default=60, metavar="SECONDS",
                        help="wait between checks with --continuous")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        set_up_logging(args.log_file)
    except OSError as error:
        print(f"ERROR: cannot open log file: {error}", file=sys.stderr)
        return EXIT_ERROR
    try:
        return monitor(args)
    except (OSError, psutil.Error) as error:
        # Printed, not logged, because the log file may be what failed.
        print(f"ERROR: check failed: {error}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
