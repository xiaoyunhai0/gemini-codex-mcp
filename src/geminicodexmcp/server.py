"""FastMCP server implementation for GeminiCodexMCP."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Annotated, Any, Dict, Generator, List, Literal, Optional

from mcp.server.fastmcp import FastMCP
from pydantic import Field

mcp = FastMCP("Gemini Codex MCP Server")


def run_codex_sync(cmd: List[str]) -> Generator[str, None, None]:
    """
    Execute subprocess synchronously and yield output lines.
    Simplifies the logic by removing unnecessary threads and queues.
    """
    # 1. 检查命令是否存在
    if not shutil.which(cmd[0]):
        yield json.dumps({
            "type": "error",
            "message": f"Command not found: {cmd[0]}. Please check your PATH."
        })
        return

    try:
        # 2. 使用上下文管理器 (with) 确保进程会被正确关闭
        # bufsize=1 表示行缓冲，确保实时性
        with subprocess.Popen(
            cmd,
            shell=False,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, # 将 stderr 合并到 stdout
            universal_newlines=True,
            encoding="utf-8",
            bufsize=1 
        ) as process:
            
            # 3. 直接遍历 stdout，无需额外的线程和队列
            if process.stdout:
                for line in process.stdout:
                    yield line.strip()

            # 检查退出码（可选）
            if process.returncode is not None and process.returncode != 0:
                # 可以在这里处理非零退出，或者依赖 codex 输出的 error json
                pass

    except Exception as e:
        yield json.dumps({
            "type": "error", 
            "message": f"Failed to execute process: {str(e)}"
        })


@mcp.tool(
    name="codex",
    description="""
    Call the Codex CLI through `codex exec` to complete coding tasks from Gemini CLI.
    The tool mirrors the upstream CodexMCP parameters.
    """,
    meta={"version": "0.1.2", "author": "xiaoyunhai0"},
)
def codex(
    PROMPT: Annotated[str, "English task description for Codex"],
    cd: Annotated[Path, "Workspace root passed to Codex"],
    sandbox: Annotated[
        Literal["read-only", "workspace-write", "danger-full-access"],
        Field(description="Sandbox mode forwarded to Codex"),
    ] = "read-only",
    SESSION_ID: Annotated[str, "Resume a previous Codex conversation"] = "",
    skip_git_repo_check: Annotated[
        bool,
        "Allow running outside Git repositories",
    ] = True,
    return_all_messages: Annotated[
        bool,
        "Return Codex event stream when True",
    ] = False,
    # ✅ 修复：使用 None 避免可变默认参数陷阱
    image: Annotated[
        Optional[List[Path]],
        Field(description="Attach one or more local image paths"),
    ] = None,
    model: Annotated[
        str,
        Field(description="Override Codex model only when user insists"),
    ] = "",
    yolo: Annotated[
        bool,
        Field(description="Skip approvals / sandbox. Use only with explicit consent."),
    ] = False,
    profile: Annotated[
        str,
        "Profile name from ~/.codex/config.toml",
    ] = "",
) -> Dict[str, Any]:
    """Main MCP tool: wrap `codex exec` and normalize its JSON event stream."""
    
    # 确保 codex 命令路径绝对化，防止环境差异
    codex_bin = shutil.which("codex") or "codex"

    cmd: List[str] = [
        codex_bin,
        "exec",
        "--sandbox", sandbox,
        "--cd", str(cd),
        "--json",
    ]

    # ✅ 修复：处理 image 列表
    if image:
        cmd.extend(["--image", ",".join(str(path) for path in image)])

    if model:
        cmd.extend(["--model", model])

    if profile:
        cmd.extend(["--profile", profile])

    # YOLO 安全检查
    if yolo:
        if os.getenv("CODEXMCP_ALLOW_YOLO") == "1":
            cmd.append("--yolo")
        else:
            return {
                "success": False,
                "error": "Security Error: YOLO mode is disabled. Set CODEXMCP_ALLOW_YOLO=1 to enable.",
            }

    if skip_git_repo_check:
        cmd.append("--skip-git-repo-check")

    if SESSION_ID:
        cmd.extend(["resume", str(SESSION_ID)])

    cmd += ["--", PROMPT]

    # --- 处理执行流 ---
    
    all_messages: List[Dict[str, Any]] = []
    agent_messages = ""
    success = True
    low_level_err_details = ""
    session_id: Optional[str] = None

    # 直接调用简化的同步生成器
    for line in run_codex_sync(cmd):
        try:
            # 尝试解析 JSON
            line_dict = json.loads(line)
        except json.JSONDecodeError:
            # 容错：有些工具可能在 crash 时打印非 JSON 堆栈
            if line.strip(): # 忽略空行
                low_level_err_details += f"\n[raw output] {line}"
            continue

        if return_all_messages:
            all_messages.append(line_dict)

        # 提取字段
        item = line_dict.get("item", {}) or {}
        msg_type = line_dict.get("type", "")

        if item.get("type") == "agent_message":
            agent_messages += item.get("text", "")

        if line_dict.get("thread_id"):
            session_id = line_dict.get("thread_id")

        # 错误处理逻辑
        if "fail" in msg_type:
            # Codex 明确报告失败
            error_text = line_dict.get("error", {}).get("message", "Unknown error")
            low_level_err_details += f"\n[codex fail] {error_text}"
            # 如果还没有生成任何回复，则判定为彻底失败
            if not agent_messages:
                success = False

        if "error" in msg_type:
            error_msg = line_dict.get("message", "")
            # 过滤掉重连信息
            if isinstance(error_msg, str) and not error_msg.startswith("Reconnecting"):
                low_level_err_details += f"\n[codex error] {error_msg}"
                if not agent_messages:
                    success = False

    # --- 最终结果汇总 ---
    
    # 如果没有 Session ID，说明根本没启动成功
    if not session_id and success:
        success = False
        low_level_err_details += "\nError: Process failed to initialize session."

    if not agent_messages and success:
        success = False
        low_level_err_details += "\nError: No response received from Codex."

    result: Dict[str, Any] = {
        "success": success,
        "SESSION_ID": session_id,
        "agent_messages": agent_messages,
    }

    if not success:
        result["error"] = low_level_err_details.strip()

    if return_all_messages:
        result["all_messages"] = all_messages

    return result


def run() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    run()