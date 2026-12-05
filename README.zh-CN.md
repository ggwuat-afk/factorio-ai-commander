<div align="center">

# Factorio AI Commander（Python 维护版）

**《异星工厂》里的 AI 工程师队友：自己算产线、自己动手建。**

[English](README.md) · **简体中文**

[![CI](https://img.shields.io/github/actions/workflow/status/saudademjj/factorio-ai-commander/ci.yml?branch=main&style=flat-square&label=CI&logo=githubactions&logoColor=fff&labelColor=0F172A)](https://github.com/saudademjj/factorio-ai-commander/actions/workflows/ci.yml)
[![Factorio 2.1 + Space Age](https://img.shields.io/badge/Factorio-2.1%20%2B%20Space%20Age-D97706?style=flat-square&labelColor=0F172A)](https://factorio.com)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=fff&labelColor=0F172A)](https://www.python.org)
[![Lua](https://img.shields.io/badge/Lua-2C2D72?style=flat-square&logo=lua&logoColor=fff)](mod/factorio_ai_bridge)
[![MCP](https://img.shields.io/badge/MCP-0F172A?style=flat-square)](https://modelcontextprotocol.io)
[![MIT](https://img.shields.io/badge/MIT-0F172A?style=flat-square)](LICENSE)
[![Development continues in Rust](https://img.shields.io/badge/Development-continues%20in%20Rust-D97706?style=flat-square&logo=rust&logoColor=fff&labelColor=0F172A)](https://github.com/saudademjj/factorio-ai-commander-space-age)

[Rust 主力新版](https://github.com/saudademjj/factorio-ai-commander-space-age) · [使用指南](docs/USER_GUIDE.md) · [Agent 指南](docs/AGENT_GUIDE.md) · [架构设计](docs/AXIOMATIC_DESIGN_BLUEPRINT.md) · [参与贡献](CONTRIBUTING.zh-CN.md)

</div>

> [!IMPORTANT]
> **新功能已经转到 Rust 版开发：[`factorio-ai-commander-space-age`](https://github.com/saudademjj/factorio-ai-commander-space-age)。**
> Rust 版包含了这里的所有工具，对比用例跑出来的结果也一致，而且打包成单个原生程序，不用装 Python。MCP 启动**快约 5.4 倍**，峰值内存**少约 86%**（[实测数据](https://github.com/saudademjj/factorio-ai-commander-space-age/blob/main/docs/BENCHMARKS.md)）。
>
> **这个 Python 仓库现在只做维护。** 依然欢迎修 Bug、补离线单元测试和改文档（已经认领的 Issue 照原计划推进），新功能统一去 Rust 仓库。

## 能做什么

`factorio-ai-commander` 由游戏里的 `factorio_ai_bridge` Lua 模组和 Python 服务端两部分组成，中间通过 RCON 通信。你可以在聊天框里直接 `@ai` 下任务，也可以接 Claude Code、Cursor 等 MCP 客户端来操作。

- 不走作弊指令：让获得授权的工程师角色亲手放建筑或铺蓝图虚影，联机时也会避开玩家划出的安全区。
- 提供 14 个 MCP 工具，涵盖看基地状态（`world_observe`、`world_events`、`world_context`）、算配比（`calc_ratio`）、规划产线与太空内容（`plan_factory`、`plan_logistics`、`plan_terrain`、`plan_defense`、`evolve_factory`、`space_ops`），以及执行和联机协作（`execute_plan`、`bootstrap_starter`、`manage_engineers`、`chat_player`）。
- 更细的用法和架构说明见 [docs/USER_GUIDE.md](docs/USER_GUIDE.md)、[docs/AGENT_GUIDE.md](docs/AGENT_GUIDE.md)、[docs/AXIOMATIC_DESIGN_BLUEPRINT.md](docs/AXIOMATIC_DESIGN_BLUEPRINT.md) 和 [docs/FEATURES.md](docs/FEATURES.md)。

## 快速上手（Python 版）

可以直接跑一键脚本（Windows 用 `scripts/setup_windows.bat`，Linux/macOS 用 `./scripts/setup.sh`），或者分两步手动装：

```bash
# 1. 克隆仓库并安装 Python 包和 CLI
git clone https://github.com/saudademjj/factorio-ai-commander.git && cd factorio-ai-commander
python -m venv .venv
.venv/bin/pip install -e .             # Windows: .venv\Scripts\pip install -e .

# 2. 装好模组、生成 RCON 和配置文件，再检查连接
.venv/bin/fai setup                    # 非交互写法：.venv/bin/fai setup -y --enable-client-rcon --write-mcp claude-desktop
.venv/bin/fai doctor                   # 主持游戏存档或启动专用服后跑一次自检
```

### 接入 MCP 客户端

在 Claude Code 里注册：

```bash
claude mcp add factorio --env FAI_RCON_PASSWORD_FILE=/path/to/factorio-ai-commander/server/rcon.pw -- /path/to/factorio-ai-commander/.venv/bin/fai-mcp
```

<details>
<summary>Claude Desktop / 手动 JSON 配置</summary>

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
<summary>手动安装、模组软链、开 RCON 与 <code>FAI_*</code> 环境变量</summary>

### 1. 安装开发依赖与配置模板

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"       # Windows: .venv\Scripts\pip install -e ".[dev]"
cp server/config.example.toml server/config.toml
```

### 2. 手动把模组链接到 `mods` 目录

- Windows：`mklink /J "D:\game\factorio\mods\factorio_ai_bridge" "C:\path\to\factorio-ai-commander\mod\factorio_ai_bridge"`
- Linux：`ln -s "$PWD/mod/factorio_ai_bridge" ~/.factorio/mods/factorio_ai_bridge`
- macOS：`ln -s "$PWD/mod/factorio_ai_bridge" ~/Library/Application\ Support/factorio/mods/factorio_ai_bridge`

### 3. 开启 RCON

- 专用服务器：运行 `scripts/start_factorio_rcon.sh ~/saves/my-world.zip 27015 34197`（Windows 用 `.bat`，客户端带 `--mod-directory ... --mp-connect SERVER_IP:34197` 连入）。
- 游戏客户端「主持游戏」：在 Factorio `config.ini` 的 `[other]` 下面加上 `local-rcon-socket=127.0.0.1:27015` 和 `local-rcon-password=your-password`。

### 4. `FAI_*` 环境变量

| 变量 | 默认值与说明 |
| :--- | :--- |
| `FAI_CONFIG` | `config.toml` 的路径 |
| `FAI_RCON_HOST` / `FAI_RCON_PORT` | 默认 `127.0.0.1` / `27015` |
| `FAI_RCON_PASSWORD_FILE` | 从文件读 RCON 密码（推荐优先于 `FAI_RCON_PASSWORD` 使用） |
| `FAI_BUILD_MODE` | 默认 `ghost`（可选 `ghost` / `character` / `instant`） |
| `FAI_TRANSPORT` | 默认 `fai-command`（可选 `fai-command` / `silent-command`） |
| `FAI_STATE_FILE` | 默认 `server/base_state.json`（`WorldStore` 会写到 `<state_root>/worlds/<surface>.world.json`） |
| `FAI_RAIL_FALLBACK` / `FAI_RAIL_ESCALATION_DIST` | 开关（`1` / `true` / `yes` / `on`）/ 默认 `500` 格 |
| `FAI_LOGISTICS` | 可选 `auto` / `bus` / `bot` |
| `FAI_MAX_ENGINEERS_PER_PLANET` | 默认每个星球最多 `8` 名工程师 |

</details>

## 离线测试

单元测试和 L0 到 L9 分层检查都可以离线跑，不用装游戏：

```bash
.venv/bin/python -m pytest -q
```

## 参与贡献

维护期间欢迎提 Bug 修复、离线单元测试和文档修改（见 [CONTRIBUTING.zh-CN.md](CONTRIBUTING.zh-CN.md)）。新功能请去 [`factorio-ai-commander-space-age`](https://github.com/saudademjj/factorio-ai-commander-space-age)。

<a href="https://github.com/saudademjj/factorio-ai-commander/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=saudademjj/factorio-ai-commander" alt="Contributors" />
</a>

## 许可证

[MIT](LICENSE) © saudademjj

Factorio 及其美术资产归 Wube Software 所有。本项目与 Wube Software 无关，运行需自备正版游戏。
