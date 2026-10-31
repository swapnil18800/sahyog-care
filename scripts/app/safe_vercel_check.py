"""Read-only account availability check; never print credentials or config files."""

import subprocess

r = subprocess.run(
    ["npx", "--yes", "vercel", "whoami", "--no-color"],
    capture_output=True,
    text=True,
    timeout=90,
)
text = (r.stdout + r.stderr).lower()
if r.returncode == 0:
    print("Vercel CLI has an authenticated account. Preview may be attempted.")
elif "login" in text or "token" in text or "credentials" in text:
    print(
        "BLOCKED: Vercel CLI has no usable account session. Human login required; no deployment attempted."
    )
else:
    print(
        "BLOCKED: Vercel account availability could not be established; no deployment attempted."
    )
