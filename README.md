# GeminiCodexMCP 🌉

> **Gemini CLI × Codex CLI**：将最强的代码编写能力引入 Gemini 终端。

这是一个 **FastMCP** 服务器，作为桥梁连接 Google Gemini CLI 和 OpenAI Codex CLI (via `codex`)。它允许你在 Gemini 的会话中，安全、受控地调用 Codex 来生成 Diff、修复 Bug 或重构代码，同时享受 Gemini 的上下文理解能力。

## ✨ 核心特性
- **无缝集成**: 专为 Gemini CLI 设计，支持 `stdio` 传输。
- **完全兼容**: 完美映射 CodexMCP 的所有参数 (`cd`, `sandbox`, `image` 等)。
- **安全第一**: 默认 `read-only` 沙箱模式，支持 YOLO 模式（需显式开启）。
- **Windows 优化**: 内置路径转义和编码处理，解决 Windows 下的常见痛点。

## 🛠 环境准备
1. **Gemini CLI** 已安装并能正常运行 `/mcp`
2. **Codex CLI** 已登录，可执行 `codex --version`
3. **Python 3.12+** 与 **uv**（`curl -LsSf https://astral.sh/uv/install.sh | sh`）
4. 推荐在 Linux/macOS/WSL 运行，Windows 需确保 PowerShell UTF-8

## 🚀 快速安装 & 配置

### 1. 在 Gemini CLI 中挂载

在项目目录或 `~/.gemini/settings.json` 中加入（也可以直接拷贝 `docs/GEMINI_SETTINGS_TEMPLATE.jsonc`）：

```jsonc
{
  "mcp": { "allowed": ["codex"] },
  "mcpServers": {
    "codex": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/xiaoyunhai0/gemini-codex-mcp.git",
        "geminicodexmcp"
      ],
      "timeout": 600000,
      "trust": true
    }
  }
}
```

### 2. 验证安装
重新进入 `gemini`，运行 `/mcp` 或直接询问 “你能用哪些 MCP 工具？” 应该能看到 `codex`。

## ⚙️ 工具参数详解

| 参数 | 类型 | 默认 | 说明 |
| ---- | ---- | ---- | ---- |
| `PROMPT` | `str` | - | 发送给 Codex 的英文任务说明（**必须**） |
| `cd` | `Path` | - | Codex 工作目录根路径（**必须**） |
| `sandbox` | `Enum` | `read-only` | 权限控制: `read-only` \| `workspace-write` \| `danger-full-access` |
| `SESSION_ID` | `str` | `""` | 传入上次返回的 UUID 以保持多轮对话上下文 |
| `image` | `List[Path]` | `[]` | 附加图片路径（用于视觉识别/修复 UI） |
| `model` | `str` | `""` | 覆盖使用的 Codex 模型（一般不填） |
| `yolo` | `bool` | `false` | **危险**: 跳过所有确认。需设置 `CODEXMCP_ALLOW_YOLO=1` 环境变量。 |
| `profile` | `str` | `""` | 读取 `~/.codex/config.toml` 中的 profile |

## 🔄 推荐工作流 (Gemini 视角)

> 💡 **提示**: 详细的 Gemini 协作规范、Prompt 策略及多智能体交互指南，请务必阅读 [GEMINI.md](GEMINI.md)。(Codex的[AGENTS.md](AGENTS.md))

1. **分析与澄清**: 和用户用中文澄清需求，确定要修改的文件。
2. **调用 Codex**: 
   - 将需求翻译为清晰的 **英文 Prompt**。
   - 建议要求: `"Respond ONLY with a unified diff patch..."`。
3. **审查与应用**: 
   - 收到 Codex 的 diff 后，不要盲目应用。
   - 结合项目上下文，由 Gemini 亲自落地实现代码。
4. **复查 (Review)**: 
   - 修改完成后，可再次调用 Codex 进行代码审查。

## ❓ 常见问题 (Troubleshooting)

### 1. 找不到 `codex` 命令
- **现象**: 返回错误 `Command not found: codex`
- **解决**: 确保你已经安装了 Codex CLI 并且在系统 PATH 中。可以在终端运行 `codex --version` 验证。

### 2. YOLO 模式报错
- **现象**: 设置 `yolo=true` 后返回 `Security Error: YOLO mode is disabled`
- **解决**: 为了安全，必须显式设置环境变量 `CODEXMCP_ALLOW_YOLO=1` 才能启用此模式。

### 3. Windows 编码问题
- **现象**: 中文乱码或 JSON 解析错误
- **解决**: 确保 PowerShell 设置了 UTF-8 编码 (`$OutputEncoding = [Console]::InputEncoding = [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding`)。

## LICENSE
This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
