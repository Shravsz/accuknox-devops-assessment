#!/usr/bin/env python3
"""Report whether each URL is UP or DOWN, based on its HTTP status code.

Each attempt sends exactly one GET and never opens a connection without using
it, because a simple server like Wisecow handles one connection at a time.
Exit codes: 0 all up, 1 any down, 2 script error.
"""

from __future__ import annotations

import argparse
import http.client
import ipaddress
import logging
import socket
import ssl
import sys
import time
from collections import Counter
from dataclasses import dataclass
from urllib.parse import urlsplit

EXIT_ALL_UP = 0
EXIT_ANY_DOWN = 1
EXIT_ERROR = 2

RETRY_WAIT_SECONDS = 1.0

EPILOG = """\
Status codes: 2xx and 3xx are UP, everything else is DOWN. Redirects are not
followed, so a 3xx means that the server answered, not that the final page
works. Use --expected-status 200 to accept only a 200.

Retried, because they can be temporary: timeout, DNS failure, connection
refused or dropped, empty or malformed response, and 5xx.
Not retried: TLS errors, 4xx and any other unexpected status.

Exit codes: 0 all up, 1 any down, 2 script error. With --continuous, 1 means
at least one check found a URL down.
"""

log = logging.getLogger("app_health")


@dataclass(frozen=True)
class Attempt:
    """The result of one GET request."""

    up: bool
    detail: str
    can_retry: bool = False
    seconds: float = 0.0


def send_get(url: str, args: argparse.Namespace) -> int:
    """Send one GET and return the HTTP status code."""
    parts = urlsplit(url)
    host = parts.hostname or ""
    port = parts.port or (443 if parts.scheme == "https" else 80)
    # Like curl --resolve: connect to another address, but keep the real host
    # name for the certificate check and the Host header.
    address = dict(args.resolve).get((host, port), host)

    sock = socket.create_connection((address, port), timeout=args.timeout)
    if parts.scheme == "https":
        sock = args.tls.wrap_socket(sock, server_hostname=host)
    connection = http.client.HTTPConnection(host, port)
    connection.sock = sock  # Already connected, so http.client opens no other.
    try:
        path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        connection.request("GET", path, headers={"Host": parts.netloc, "Connection": "close"})
        return connection.getresponse().status
    finally:
        connection.close()


def judge_status(status: int, expected: int | None) -> Attempt:
    """Decide whether a status code means UP or DOWN."""
    up = status == expected if expected else 200 <= status <= 399
    detail = f"HTTP {status}"
    if 300 <= status <= 399:
        detail += " (redirect, not followed)"
    if expected and not up:
        detail += f" (expected {expected})"
    return Attempt(up, detail, can_retry=status >= 500)


def try_once(url: str, args: argparse.Namespace) -> Attempt:
    """Send one GET and turn every possible failure into a clear reason."""
    # Order matters: specific errors come before the general ones they belong to.
    try:
        return judge_status(send_get(url, args), args.expected_status)
    except TimeoutError:
        return Attempt(False, f"timed out after {args.timeout:g}s", can_retry=True)
    except socket.gaierror as error:
        return Attempt(False, f"DNS lookup failed: {error.strerror}", can_retry=True)
    except ConnectionRefusedError:
        return Attempt(False, "connection refused", can_retry=True)
    except ssl.SSLCertVerificationError as error:
        return Attempt(False, f"TLS certificate not trusted: {error.verify_message}")
    except ssl.SSLError as error:
        return Attempt(False, f"TLS error: {error.reason or error}")
    except http.client.RemoteDisconnected:
        return Attempt(False, "empty response: server closed the connection", can_retry=True)
    except http.client.HTTPException as error:
        reason = f"malformed HTTP response ({type(error).__name__})"
        return Attempt(False, reason, can_retry=True)
    except OSError as error:
        return Attempt(False, f"connection failed: {error.strerror or error}", can_retry=True)


def check_url(url: str, args: argparse.Namespace) -> tuple[Attempt, int]:
    """Try until UP, a permanent failure, or no retries are left."""
    number = 0
    while True:
        number += 1
        start = time.perf_counter()
        attempt = try_once(url, args)
        seconds = time.perf_counter() - start
        if attempt.up or not attempt.can_retry or number > args.retries:
            return Attempt(attempt.up, attempt.detail, attempt.can_retry, seconds), number
        time.sleep(RETRY_WAIT_SECONDS)


def check_all(args: argparse.Namespace, checks: Counter[str], ups: Counter[str]) -> bool:
    """Check every URL once. Return True if all of them are UP."""
    all_up = True
    for url in args.urls:
        result, attempts = check_url(url, args)
        checks[url] += 1
        ups[url] += result.up
        all_up = all_up and result.up

        line = (f"{'UP' if result.up else 'DOWN':<4} {url}  {result.detail}  "
                f"time={result.seconds * 1000:.0f}ms  attempts={attempts}")
        if args.continuous:
            line += f"  uptime={ups[url] / checks[url]:.1%} ({ups[url]}/{checks[url]})"
        log.log(logging.INFO if result.up else logging.WARNING, line)
    return all_up


def monitor(args: argparse.Namespace) -> int:
    """Run once, or repeat until Ctrl+C. Return the exit code."""
    checks: Counter[str] = Counter()
    ups: Counter[str] = Counter()
    exit_code = EXIT_ERROR  # Nothing has been checked yet.
    try:
        while True:
            if not check_all(args, checks, ups):
                exit_code = EXIT_ANY_DOWN
            elif exit_code != EXIT_ANY_DOWN:  # One failure is remembered until the end.
                exit_code = EXIT_ALL_UP
            if not args.continuous:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        log.info("Stopped by Ctrl+C")
    return exit_code


def http_url(text: str) -> str:
    parts = urlsplit(text)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise argparse.ArgumentTypeError(f"{text!r} is not an http:// or https:// URL")
    if not text.isascii() or not text.isprintable() or " " in text:
        raise argparse.ArgumentTypeError(f"{text!r} has characters that must be percent-encoded")
    if parts.username is not None:
        raise argparse.ArgumentTypeError("a URL must not contain a username or password")
    # Both lines raise ValueError, which argparse reports, if the value is invalid.
    parts.hostname.encode("idna")
    _ = parts.port
    return text


def resolve_rule(text: str) -> tuple[tuple[str, int], str]:
    """Turn HOST:PORT:ADDRESS into ((host, port), address)."""
    host, port, address = text.split(":", 2)
    return (host.lower(), int(port)), str(ipaddress.ip_address(address.strip("[]")))


def status_code(text: str) -> int:
    value = int(text)
    if not 100 <= value <= 599:
        raise argparse.ArgumentTypeError(f"{text} is not between 100 and 599")
    return value


def timeout_seconds(text: str) -> float:
    value = float(text)
    if not 0.1 <= value <= 300:
        raise argparse.ArgumentTypeError(f"{text} is not between 0.1 and 300 seconds")
    return value


def retry_count(text: str) -> int:
    value = int(text)
    if not 0 <= value <= 10:
        raise argparse.ArgumentTypeError(f"{text} is not between 0 and 10")
    return value


def interval_seconds(text: str) -> float:
    value = float(text)
    if not 1 <= value <= 86400:
        raise argparse.ArgumentTypeError(f"{text} is not between 1 and 86400 seconds")
    return value


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Report whether each URL is UP or DOWN.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("urls", nargs="+", type=http_url, metavar="URL",
                        help="http:// or https:// address to check")
    parser.add_argument("--expected-status", type=status_code, metavar="CODE",
                        help="only this status is UP (default: any 2xx or 3xx)")
    parser.add_argument("--timeout", type=timeout_seconds, default=10, metavar="SECONDS",
                        help="longest wait for the server at each network step (default: 10)")
    parser.add_argument("--retries", type=retry_count, default=2, metavar="COUNT",
                        help="extra attempts after a temporary failure (default: 2)")
    parser.add_argument("--ca-file", metavar="FILE",
                        help="also trust the CA certificates in this PEM file")
    parser.add_argument("--resolve", type=resolve_rule, action="append", default=[],
                        metavar="HOST:PORT:ADDRESS",
                        help="connect to ADDRESS for this host and port, without DNS")
    parser.add_argument("--continuous", action="store_true",
                        help="keep checking until Ctrl+C and show uptime")
    parser.add_argument("--interval", type=interval_seconds, default=60, metavar="SECONDS",
                        help="wait between checks with --continuous (default: 60)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s"))
    log.handlers = [handler]
    log.setLevel(logging.INFO)

    args.tls = ssl.create_default_context()  # Verifies certificates and host names.
    if args.ca_file:
        try:
            args.tls.load_verify_locations(args.ca_file)
        except OSError as error:  # Includes ssl.SSLError, for a file that is not PEM.
            print(f"ERROR: cannot use CA file {args.ca_file}: {error}", file=sys.stderr)
            return EXIT_ERROR
    return monitor(args)


if __name__ == "__main__":
    sys.exit(main())
