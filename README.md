# dash-cli

A CLI dashboard built with Python and Textual.

## Features

- System stats (CPU, RAM, disk, network)
- Weather information
- Todo/task list
- Time and calendar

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
```
