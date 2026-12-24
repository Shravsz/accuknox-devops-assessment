# Monitoring scripts

AccuKnox DevOps Trainee Practical Assessment, Problem Statement 2. Two of its objectives, in Python 3:

| Objective | Script | Needs |
|---|---|---|
| System Health Monitoring | [system_health.py](system_health.py) | Linux and psutil |
| Application Health Checker | [app_health.py](app_health.py) | Python's standard library only |

Both use the same exit codes, so cron or another script can act on the result:

| Code | system_health.py | app_health.py |
|---|---|---|
| 0 | Healthy | All URLs are UP |
| 1 | A limit was exceeded | At least one URL is DOWN |
| 2 | Script error, such as an invalid option or a log file that can't be written | Script error, such as an invalid option or CA file |

## Setup

You need Python 3.10 or newer; the scripts are tested on 3.12. On Ubuntu and Debian, `venv` is a separate package: if creating the environment fails, run `sudo apt install python3-venv` first.

```bash
cd scripts/monitoring
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

## system_health.py

```bash
python system_health.py                                  # check once with the default limits
python system_health.py --cpu-threshold 70 --disk-path /home
python system_health.py --continuous --interval 30       # repeat until Ctrl+C
```

| Option | Default | Meaning |
|---|---|---|
| `--cpu-threshold` | 80 | Alert above this CPU percentage |
| `--memory-threshold` | 90 | Alert above this memory percentage |
| `--disk-threshold` | 90 | Alert above this disk percentage |
| `--process-threshold` | 1000 | Alert above this number of processes |
| `--disk-path` | `/` | Check the filesystem that holds this path |
| `--log-file` | `system_health.log` in the current folder | Results are added to the end of this file |
| `--continuous` | off | Repeat until Ctrl+C |
| `--interval` | 60 | Seconds between checks with `--continuous` |

**CPU is measured over one second**, because CPU usage is the time used between two readings. Process CPU is a share of the whole machine, so 100% means every core is busy.

### Sample output

These are real runs. Process IDs and names are replaced with `<pid>` and `<name>` for privacy, and only the first two of each top five are shown.

Healthy, exit code 0:

```text
$ python system_health.py
2026-12-24 19:20:42,401 INFO    OK    CPU usage: 8.7% (limit 80%)
2026-12-24 19:20:42,401 INFO    OK    Memory usage: 75.7% (limit 90%)
2026-12-24 19:20:42,401 INFO    OK    Disk usage of /: 19.6% (limit 90%)
2026-12-24 19:20:42,401 INFO    OK    Running processes: 442 (limit 1000)
2026-12-24 19:20:42,401 INFO    Top 5 processes by CPU:
2026-12-24 19:20:42,401 INFO      pid <pid>    cpu   1.6%  memory   2.1%  <name>
2026-12-24 19:20:42,401 INFO      pid <pid>    cpu   1.5%  memory   0.6%  <name>
2026-12-24 19:20:42,401 INFO    Top 5 processes by memory:
2026-12-24 19:20:42,402 INFO      pid <pid>    cpu   0.0%  memory   7.8%  <name>
2026-12-24 19:20:42,402 INFO      pid <pid>    cpu   0.2%  memory   5.1%  <name>
2026-12-24 19:20:42,402 INFO    Result: HEALTHY
```

An alert, forced with a low limit, exit code 1. The process list is left out here:

```text
$ python system_health.py --cpu-threshold 1
2026-12-24 19:20:43,610 WARNING ALERT CPU usage: 12.6% (limit 1%)
2026-12-24 19:20:43,610 INFO    OK    Memory usage: 76.2% (limit 90%)
2026-12-24 19:20:43,610 INFO    OK    Disk usage of /: 19.6% (limit 90%)
2026-12-24 19:20:43,610 INFO    OK    Running processes: 442 (limit 1000)
2026-12-24 19:20:43,611 INFO    Result: ALERT
```

The log file contains real process names, so check it before sharing it.

## app_health.py

```bash
python app_health.py https://example.com https://example.org
python app_health.py https://example.com --expected-status 200
python app_health.py https://example.com --continuous --interval 30    # also shows uptime
```

| Option | Default | Meaning |
|---|---|---|
| `--expected-status` | any 2xx or 3xx | Only this status is UP |
| `--timeout` | 10 | Longest wait, in seconds, at each network step |
| `--retries` | 2 | Extra attempts after a temporary failure |
| `--ca-file` | none | Also trust the CA certificates in this PEM file |
| `--resolve` | none | `HOST:PORT:ADDRESS`: connect to this address without DNS, like curl's option |
| `--continuous` | off | Repeat until Ctrl+C and show uptime |
| `--interval` | 60 | Seconds between checks with `--continuous` |

**UP or DOWN.** 2xx and 3xx are UP. Everything else is DOWN, including timeouts, DNS failures, refused connections, TLS errors, and empty or malformed responses.

**Redirects are not followed.** A 3xx means that the server answered, not that the final page works. To accept only a working page, use its final URL with `--expected-status 200`; a redirect is then DOWN.

**Retries.** Failures that can be temporary are retried after one second: timeout, DNS failure, connection refused or dropped, empty or malformed response, and 5xx. TLS errors, 4xx and other unexpected statuses are not. `attempts` counts every request, and `time` is for the last one.

**One GET per attempt, never a bare TCP connection.** Wisecow handles one connection at a time, so a connection that sends no request would use up a response meant for a real client.

### Check Wisecow

`wisecow.local` is not in DNS and its certificate comes from a private CA. `--resolve` and `--ca-file` handle both, without editing `/etc/hosts` or turning off certificate checks.

```bash
# Save the public CA certificate outside the repository
kubectl --context kind-wisecow -n wisecow get secret wisecow-tls \
  -o jsonpath='{.data.ca\.crt}' | base64 -d > /tmp/wisecow-ca.crt

python app_health.py https://wisecow.local/ \
  --ca-file /tmp/wisecow-ca.crt --resolve wisecow.local:443:127.0.0.1
```

### Sample output

Real runs against Wisecow on a local kind cluster.

```text
# 2 replicas running: exit code 0
2026-12-24 19:23:15,599 INFO    UP   https://wisecow.local/  HTTP 200  time=140ms  attempts=1

# Without --ca-file, the certificate is rejected: exit code 1
2026-12-24 19:23:15,717 WARNING DOWN https://wisecow.local/  TLS certificate not trusted: unable to get local issuer certificate  time=4ms  attempts=1

# Deployment scaled to 0, so Traefik answers with an error: exit code 1
2026-12-24 19:23:24,067 WARNING DOWN https://wisecow.local/  HTTP 503  time=51ms  attempts=3

# A port that nothing uses (http://127.0.0.1:9999/): exit code 1
2026-12-24 19:23:26,215 WARNING DOWN http://127.0.0.1:9999/  connection refused  time=0ms  attempts=3

# Scaled back to 2: exit code 0
2026-12-24 19:23:38,066 INFO    UP   https://wisecow.local/  HTTP 200  time=114ms  attempts=1
```

## Run them with cron

Cron starts in your home folder with a short `PATH`, so use full paths. Run `crontab -e`, add these lines, and replace `/path/to` with the folder where you cloned the repository:

```cron
# Every 5 minutes. Results go to log files in your home folder.
*/5 * * * * /path/to/accuknox-devops-assessment/scripts/monitoring/.venv/bin/python /path/to/accuknox-devops-assessment/scripts/monitoring/system_health.py --log-file "$HOME/system_health.log" > /dev/null
*/5 * * * * /path/to/accuknox-devops-assessment/scripts/monitoring/.venv/bin/python /path/to/accuknox-devops-assessment/scripts/monitoring/app_health.py https://example.com >> "$HOME/app_health.log" 2>&1
```

Don't add `--continuous` here, because cron already repeats the check. The log files grow forever unless you rotate them, for example with `logrotate`.

## Tests

```bash
pip install -r requirements-dev.txt
ruff check . && mypy . && pytest
```

The system metrics in the tests are fake, so results don't depend on the machine. The URL tests use real HTTP servers on localhost and need the `openssl` command. [monitoring.yml](../../.github/workflows/monitoring.yml) runs the same checks on GitHub when these files change.

## Known limitations

- An alert is a console and log message. Nothing sends an email or a chat message.
- `--timeout` applies to each network step, not to the whole request, so a server that sends its headers very slowly can take longer.
- Proxy environment variables such as `https_proxy` are ignored; connections are always direct.
