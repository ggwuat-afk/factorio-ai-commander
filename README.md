<div align="center">

# Factorio AI Commander (Python Legacy)

**An AI engineer teammate in *Factorio* that plans your factory and builds it by hand.**

**English** · [简体中文](README.zh-CN.md)

[![CI](https://img.shields.io/github/actions/workflow/status/saudademjj/factorio-ai-commander/ci.yml?branch=main&style=flat-square&label=CI&logo=githubactions&logoColor=fff&labelColor=0F172A)](https://github.com/saudademjj/factorio-ai-commander/actions/workflows/ci.yml)
[![Factorio 2.1 + Space Age](https://img.shields.io/badge/Factorio-2.1%20%2B%20Space%20Age-D97706?style=flat-square&labelColor=0F172A)](https://factorio.com)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=fff&labelColor=0F172A)](https://www.python.org)
[![Lua](https://img.shields.io/badge/Lua-2C2D72?style=flat-square&logo=lua&logoColor=fff)](mod/factorio_ai_bridge)
[![MCP](https://img.shields.io/badge/MCP-0F172A?style=flat-square)](https://modelcontextprotocol.io)
[![MIT](https://img.shields.io/badge/MIT-0F172A?style=flat-square)](LICENSE)
[![Development continues in Rust](https://img.shields.io/badge/Development-continues%20in%20Rust-D97706?style=flat-square&logo=rust&logoColor=fff&labelColor=0F172A)](https://github.com/saudademjj/factorio-ai-commander-space-age)

[Rust Edition (Active)](https://github.com/saudademjj/factorio-ai-commander-space-age) · [User Guide](docs/en/USER_GUIDE.md) · [Agent Guide](docs/en/AGENT_GUIDE.md) · [Architecture](docs/AXIOMATIC_DESIGN_BLUEPRINT.md) · [Contributing](CONTRIBUTING.md)

</div>

> [!IMPORTANT]
> **Active development has moved to the Rust edition: [`factorio-ai-commander-space-age`](https://github.com/saudademjj/factorio-ai-commander-space-age).**
> It covers every tool here, matches outputs on the comparison cases, and ships as a single native executable with no Python install needed. MCP startup is about **5.4× faster** and peak memory is **86% lower** ([benchmarks](https://github.com/saudademjj/factorio-ai-commander-space-age/blob/main/docs/BENCHMARKS.md)).
>
> **This Python repository is in maintenance mode.** Bug fixes, offline unit tests, and doc fixes are still welcome, and already-claimed issues proceed as planned. New features go to the Rust repo.

## What it does

`factorio-ai-commander` connects a small Lua mod (`factorio_ai_bridge`) inside Factorio to a Python server over RCON. You can give tasks in game chat with `@ai`, or connect any MCP client.

- Walks an authorized engineer character to place entities or ghosts without console cheats, respecting multiplayer safety zones.
- Exposes 14 MCP tools covering base inspection (`world_observe`, `world_events`, `world_context`), ratios (`calc_ratio`), factory and space planning (`plan_factory`, `plan_logistics`, `plan_terrain`, `plan_defense`, `evolve_factory`, `space_ops`), and execution (`execute_plan`, `bootstrap_starter`, `manage_engineers`, `chat_player`).
- Full guides and design docs live in [docs/en/USER_GUIDE.md](docs/en/USER_GUIDE.md), [docs/en/AGENT_GUIDE.md](docs/en/AGENT_GUIDE.md), [docs/AXIOMATIC_DESIGN_BLUEPRINT.md](docs/AXIOMATIC_DESIGN_BLUEPRINT.md), and [docs/FEATURES.md](docs/FEATURES.md).

## Quick start (Python edition)

Run the helper script (`scripts/setup_windows.bat` on Windows or `./scripts/setup.sh` on Linux/macOS), or set it up manually in two steps:

```bash
# 1. Install the Python package and CLI
git clone https://github.com/saudademjj/factorio-ai-commander.git && cd factorio-ai-commander
python -m venv .venv
.venv/bin/pip install -e .             # Windows: .venv\Scripts\pip install -e .

# 2. Install the mod, generate RCON and config files, and check the connection
.venv/bin/fai setup                    # Non-interactive: .venv/bin/fai setup -y --enable-client-rcon --write-mcp claude-desktop
.venv/bin/fai doctor                   # Run after hosting a saved game or starting a dedicated server
```

### Connect an MCP client

Register with Claude Code:

```bash
claude mcp add factorio --env FAI_RCON_PASSWORD_FILE=/path/to/factorio-ai-commander/server/rcon.pw -- /path/to/factorio-ai-commander/.venv/bin/fai-mcp
```

<details>
<summary>Claude Desktop / manual JSON config</summary>

```json
{
  "mcpServers": {
    "factorio": {
      "command": "C:\\path\\to\\factorio-ai-commander\\.venv\\Scripts\\python.exe",
      "args": ["-m", "server.interface.mcp_server"],
      "env": {
        "FAI_CONFIG": "C:\\path\\to\\factorio-ai-commander\\server\\config.toml",
        "FAI_RCON_PASSWORD_FILE": "C:\\path\\to\\factorio-ai-commander\\server\\rcon.pw"
      }
    }
  }
}
```

</details>

<details>
<summary>Manual setup, mod linking, RCON, and <code>FAI_*</code> environment variables</summary>

### 1. Dev install and config template

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"       # Windows: .venv\Scripts\pip install -e ".[dev]"
cp server/config.example.toml server/config.toml
```

### 2. Link the Lua mod manually

- Windows: `mklink /J "D:\game\factorio\mods\factorio_ai_bridge" "C:\path\to\factorio-ai-commander\mod\factorio_ai_bridge"`
- Linux: `ln -s "$PWD/mod/factorio_ai_bridge" ~/.factorio/mods/factorio_ai_bridge`
- macOS: `ln -s "$PWD/mod/factorio_ai_bridge" ~/Library/Application\ Support/factorio/mods/factorio_ai_bridge`

### 3. Enable RCON

- Dedicated server: run `scripts/start_factorio_rcon.sh ~/saves/my-world.zip 27015 34197` (or `.bat` on Windows; connect with `--mod-directory ... --mp-connect SERVER_IP:34197`).
- Client "Host game": under `[other]` in Factorio's `config.ini`, add `local-rcon-socket=127.0.0.1:27015` and `local-rcon-password=your-password`.

### 4. Environment variables (`FAI_*`)

| Variable | Default / Notes |
| :--- | :--- |
| `FAI_CONFIG` | Path to `config.toml` |
| `FAI_RCON_HOST` / `FAI_RCON_PORT` | `127.0.0.1` / `27015` |
| `FAI_RCON_PASSWORD_FILE` | Path to the RCON password file (preferred over `FAI_RCON_PASSWORD`) |
| `FAI_BUILD_MODE` | `ghost` (`ghost` / `character` / `instant`) |
| `FAI_TRANSPORT` | `fai-command` (`fai-command` / `silent-command`) |
| `FAI_STATE_FILE` | `server/base_state.json` (`WorldStore` writes `<state_root>/worlds/<surface>.world.json`) |
| `FAI_RAIL_FALLBACK` / `FAI_RAIL_ESCALATION_DIST` | On/off (`1` / `true` / `yes` / `on`) / `500` tiles |
| `FAI_LOGISTICS` | `auto` / `bus` / `bot` |
| `FAI_MAX_ENGINEERS_PER_PLANET` | `8` |

</details>

## Offline tests

Unit tests and the L0 to L9 layering checks run offline without Factorio installed:

```bash
.venv/bin/python -m pytest -q
```

## Contributing

While this repo is in maintenance mode, bug fixes, offline unit tests, and doc fixes are welcome (see [CONTRIBUTING.md](CONTRIBUTING.md)). For new gameplay features, head to [`factorio-ai-commander-space-age`](https://github.com/saudademjj/factorio-ai-commander-space-age).

<a href="https://github.com/saudademjj/factorio-ai-commander/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=saudademjj/factorio-ai-commander" alt="Contributors" />
</a>

## License

[MIT](LICENSE) © saudademjj

Factorio and its assets belong to Wube Software. This project is not affiliated with Wube Software, and you need your own copy of the game.
