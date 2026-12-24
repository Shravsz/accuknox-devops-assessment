"""Tests for app_health.py. They use real HTTP servers on this machine only."""

from __future__ import annotations

import http.server
import socket
import ssl
import subprocess
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

import app_health


class Handler(http.server.BaseHTTPRequestHandler):
    """/404 answers 404, /500 answers 500, and so on. /slow answers too late."""

    paths: list[str] = []
    failures_left = 0

    def do_GET(self) -> None:
        self.paths.append(self.path)
        if self.path == "/slow":
            time.sleep(0.5)
            return
        if self.path == "/recovers":
            status = 503 if Handler.failures_left > 0 else 200
            Handler.failures_left -= 1
        else:
            status = int(self.path[1:])
        self.send_response(status)
        self.send_header("Location", "/200")  # Only matters for a 3xx.
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        pass  # Keep the test output quiet.


@pytest.fixture
def server() -> Iterator[http.server.ThreadingHTTPServer]:
    Handler.paths = []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    # Check for shutdown every 0.01s; the default of 0.5s makes the tests slow.
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def base_url(server: http.server.ThreadingHTTPServer) -> str:
    return f"http://127.0.0.1:{server.server_port}"


@pytest.fixture(autouse=True)
def no_retry_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app_health, "RETRY_WAIT_SECONDS", 0)


@pytest.mark.parametrize(
    ("status", "options", "code", "message"),
    [
        (200, [], 0, "HTTP 200"),
        (301, [], 0, "HTTP 301 (redirect, not followed)"),
        (404, [], 1, "HTTP 404"),
        (500, [], 1, "HTTP 500"),
        (404, ["--expected-status", "404"], 0, "HTTP 404"),
        (301, ["--expected-status", "200"], 1, "(expected 200)"),
    ],
)
def test_status_codes(
    base_url: str,
    capsys: pytest.CaptureFixture[str],
    status: int,
    options: list[str],
    code: int,
    message: str,
) -> None:
    assert app_health.main([f"{base_url}/{status}", *options]) == code
    output = capsys.readouterr().out
    assert ("DOWN" if code else "UP") in output
    assert message in output


def test_redirect_sends_only_one_request(base_url: str) -> None:
    app_health.main([f"{base_url}/301"])
    assert Handler.paths == ["/301"]


@pytest.mark.parametrize(("status", "requests"), [(500, 3), (404, 1)])
def test_5xx_is_retried_but_4xx_is_not(
    base_url: str, capsys: pytest.CaptureFixture[str], status: int, requests: int
) -> None:
    app_health.main([f"{base_url}/{status}", "--retries", "2"])
    assert len(Handler.paths) == requests
    assert f"attempts={requests}" in capsys.readouterr().out


def test_success_after_a_retry_is_up(base_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    Handler.failures_left = 1
    assert app_health.main([f"{base_url}/recovers"]) == 0
    assert "attempts=2" in capsys.readouterr().out


def test_one_down_url_exits_1_and_all_are_reported(
    base_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert app_health.main([f"{base_url}/404", f"{base_url}/200"]) == 1
    assert len(capsys.readouterr().out.splitlines()) == 2


def test_timeout_is_down(base_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert app_health.main([f"{base_url}/slow", "--timeout", "0.1", "--retries", "0"]) == 1
    assert "timed out after 0.1s" in capsys.readouterr().out


def test_connection_refused_is_down(capsys: pytest.CaptureFixture[str]) -> None:
    with socket.create_server(("127.0.0.1", 0)) as unused:
        port = unused.getsockname()[1]  # Free again once this block ends.
    assert app_health.main([f"http://127.0.0.1:{port}/"]) == 1
    assert "connection refused" in capsys.readouterr().out


def test_dns_failure_is_down(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")

    monkeypatch.setattr(socket, "getaddrinfo", fail)
    assert app_health.main(["http://example.invalid/"]) == 1
    assert "DNS lookup failed: Name or service not known" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("answer", "message"),
    [(b"", "empty response"), (b"this is not HTTP\r\n\r\n", "malformed HTTP response")],
)
def test_empty_or_malformed_response_is_down(
    capsys: pytest.CaptureFixture[str], answer: bytes, message: str
) -> None:
    def answer_once(listener: socket.socket) -> None:
        client, _ = listener.accept()
        with client:
            client.recv(4096)
            client.sendall(answer)

    with socket.create_server(("127.0.0.1", 0)) as listener:
        thread = threading.Thread(target=answer_once, args=(listener,))
        thread.start()
        url = f"http://127.0.0.1:{listener.getsockname()[1]}/"
        assert app_health.main([url, "--retries", "0"]) == 1
        thread.join()
    assert message in capsys.readouterr().out


def test_tls_needs_the_ca_file(
    server: http.server.ThreadingHTTPServer, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Also tests --resolve: app.test does not exist in DNS."""
    cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
         "-subj", "/CN=app.test", "-addext", "subjectAltName=DNS:app.test",
         "-keyout", str(key), "-out", str(cert)],
        check=True,
        capture_output=True,
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    port = server.server_port
    command = [f"https://app.test:{port}/200", "--resolve", f"app.test:{port}:127.0.0.1"]

    assert app_health.main(command) == 1
    output = capsys.readouterr().out
    assert "TLS certificate not trusted" in output
    assert "attempts=1" in output
    assert app_health.main([*command, "--ca-file", str(cert)]) == 0


@pytest.mark.parametrize("content", [None, "not a certificate"])
def test_bad_ca_file_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: str | None
) -> None:
    ca_file = tmp_path / "ca.pem"
    if content:
        ca_file.write_text(content)
    assert app_health.main(["https://app.test/", "--ca-file", str(ca_file)]) == 2
    assert "ERROR: cannot use CA file" in capsys.readouterr().err


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["wisecow.local"],
        ["ftp://app.test/"],
        ["http://app.test:99999/"],
        ["http://user:secret@app.test/"],
        ["http://app.test/a b"],
        ["http://app.test/", "--timeout", "0"],
        ["http://app.test/", "--retries", "-1"],
        ["http://app.test/", "--expected-status", "999"],
        ["http://app.test/", "--resolve", "app.test:127.0.0.1"],
    ],
)
def test_invalid_arguments_exit_2(arguments: list[str]) -> None:
    with pytest.raises(SystemExit) as error:
        app_health.parse_args(arguments)
    assert error.value.code == 2


def test_continuous_mode_shows_uptime_and_stops_on_ctrl_c(
    base_url: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    Handler.failures_left = 1
    waits = []

    def fake_sleep(seconds: float) -> None:
        waits.append(seconds)
        if len(waits) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(time, "sleep", fake_sleep)
    code = app_health.main([f"{base_url}/recovers", "--continuous", "--retries", "0"])
    output = capsys.readouterr().out
    assert code == 1  # The first check failed.
    assert "uptime=0.0% (0/1)" in output
    assert "uptime=50.0% (1/2)" in output
    assert "Stopped by Ctrl+C" in output
