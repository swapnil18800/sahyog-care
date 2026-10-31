"""Development diagnostic: redact potential credentials before showing service logs."""

import re, subprocess, sys

r = subprocess.run(
    [
        "docker",
        "compose",
        "--env-file",
        "docker/compose.defaults",
        "logs",
        "--no-color",
        "--tail=60",
        *sys.argv[1:],
    ],
    capture_output=True,
    text=True,
)
s = r.stdout + r.stderr
s = re.sub(r"(postgres(?:ql)?://[^: /]+:)[^@\s]+@", r"\1[REDACTED]@", s)
s = re.sub(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", "[REDACTED_TOKEN]", s)
s = re.sub(
    r'(?i)((?:password|jwt_secret|service_key|anon_key)["\s:=]+)[^\s,}]+',
    r"\1[REDACTED]",
    s,
)
print(s[-18000:])
