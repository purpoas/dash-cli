# dash-cli

A CLI dashboard built with Python and Textual.

## Features

- System stats (CPU, RAM, disk, network)
- Weather information
- Todo/task list
- Time and calendar
- Token Plan credits gauge (Aliyun Bailian, optional setup below)

## Installation

This project uses [uv](https://github.com/astral-sh/uv) for dependency management.

```bash
# Install uv if you haven't already
pip install uv

# Sync dependencies
uv sync
```

## Usage

```bash
# Run the dashboard
uv run python -m dash_cli.app
```

## Development

```bash
# Add new dependencies
uv add <package-name>

# Run the dashboard
uv run python -m dash_cli.app

# Run the tests
.venv/Scripts/python.exe -m unittest discover -s tests -v
```

## Token Plan setup (optional)

The Token Plan panel shows your Aliyun Bailian monthly credits. Aliyun has no
public quota API, so the widget reads the console's internal usage API using
your own logged-in session cookies. Until you provide them it shows
"not configured" — the rest of the dashboard works regardless.

1. Log in to <https://bailian.console.aliyun.com> in your browser and open the
   Token Plan subscription page.
2. Open DevTools (F12) → Network tab, refresh, and click any request to
   `bailian-cs.console.aliyun.com/data/api.json`.
3. Right-click that request → Copy → "Copy as cURL (bash)".
4. Paste the whole command into a file at:

   `%LOCALAPPDATA%\dash-cli\aliyun_cookies.txt`

   (only the `Cookie:` header is used; a raw cookie string also works).
5. Restart dash-cli. The panel refreshes every 5 minutes.

Notes:
- The cookie file is a live session credential — keep it private, never commit
  it. It lives outside the repo on purpose.
- Sessions last ~48h. When the panel says "session expired", repeat steps 1–4.
- Bar color: green >50% left, yellow 20–50%, red <20%.
