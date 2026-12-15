"""Typer command line for property_fee."""
from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console

from property_fee import __version__
from property_fee.domain import ai_settings, engine, spec
from property_fee.domain.agent import confirm_agent, run_agent_report
from property_fee.domain.engine import (
    CaseValidationError,
    ConfirmedVersionError,
    EditsRejected,
    FactsError,
    GateFailure,
    ReportNotFound,
    TamperError,
)
from property_fee.domain.model import (
    ModelConfigError,
    ModelHTTPError,
    ModelOutputError,
    ModelTimeout,
)
from property_fee.domain.plan import PlanError
from property_fee.domain.store import SheetStore

app = typer.Typer(help="物业测算：测算+解释，透明化")
console = Console()

INPUT_HELP = "案例 JSON 路径"
DB_HELP = "SQLite 路径，默认 build/property-fee.sqlite3"
REPORT_HELP = "报告编号，例如 PF-XXXX"


@app.command()
def intake(
    input_path: Path = typer.Option(
        ..., "--input", "-i", help=INPUT_HELP, exists=True, dir_okay=False
    ),
    out: Path = typer.Option(..., "--out", "-o", help="草稿输出路径", dir_okay=False),
) -> None:
    """Validate a case and write a model-pending draft."""
    try:
        case = engine.load_case(input_path)
        draft = engine.build_draft(case)
    except (CaseValidationError, json.JSONDecodeError, OSError) as exc:
        console.print(f"[red]输入无效：{exc}[/red]")
        raise typer.Exit(2) from exc
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    console.print(f"[green]已写出草稿：{out}[/green]")
    console.print("状态：model_pending（只有输入校验，尚未调用模型）")


@app.command()
def run(
    input_path: Path = typer.Option(
        ..., "--input", "-i", help=INPUT_HELP, exists=True, dir_okay=False
    ),
    db: Path = typer.Option(None, "--db", help=DB_HELP, dir_okay=False),
) -> None:
    """Compute the fee facts, call the runtime model and enforce 20 gates."""
    try:
        case = engine.load_case(input_path)
        record, gate = engine.run_report(case, store=SheetStore(db))
    except (CaseValidationError, FactsError, json.JSONDecodeError, OSError) as exc:
        console.print(f"[red]输入无效：{exc}[/red]")
        raise typer.Exit(2) from exc
    except ModelConfigError as exc:
        console.print(f"[red]模型未配置：{exc}[/red]")
        raise typer.Exit(3) from exc
    except GateFailure as exc:
        console.print(f"[red]门禁未通过：{exc.gate['failed']}[/red]")
        console.print(f"已保留失败版本：{exc.record['report_id']}")
        raise typer.Exit(4) from exc
    except (ModelTimeout, ModelHTTPError, ModelOutputError) as exc:
        console.print(f"[red]模型调用失败：{exc}[/red]")
        raise typer.Exit(5) from exc
    totals = record["facts"]["totals"]
    console.print(f"[green]门禁 {gate['checks_count']} 项全部通过[/green]")
    console.print(f"复核完成：{record['report_id']}（v{record['version']}）")
    console.print(
        f"申报 {totals['declared_text']}，应缴 {totals['expected_text']}，"
        f"超付 {totals['overpay_text']}（{totals['ratio_text']}），"
        f"疑点 {record['item_count']} 条，等级 {record['facts']['level']}"
    )


@app.command()
def agent(
    input_path: Path = typer.Option(
        ..., "--input", "-i", help=INPUT_HELP, exists=True, dir_okay=False
    ),
    db: Path = typer.Option(None, "--db", help=DB_HELP, dir_okay=False),
) -> None:
    """Let the runtime model read evidence via tools, then write and gate the sheet."""
    try:
        case = engine.load_case(input_path)
        record = run_agent_report(case, store=SheetStore(db))
    except (CaseValidationError, FactsError, PlanError, json.JSONDecodeError, OSError) as exc:
        console.print(f"[red]输入或计划无效：{exc}[/red]")
        raise typer.Exit(2) from exc
    except ModelConfigError as exc:
        console.print(f"[red]模型未配置：{exc}[/red]")
        raise typer.Exit(3) from exc
    except GateFailure as exc:
        console.print(f"[red]门禁未通过：{exc.gate['failed']}[/red]")
        raise typer.Exit(4) from exc
    except (ModelTimeout, ModelHTTPError, ModelOutputError) as exc:
        console.print(f"[red]模型调用失败：{exc}[/red]")
        raise typer.Exit(5) from exc
    plan = record.get("agent_plan") or {}
    console.print(f"[green]门禁 {record['marks']['checks_count']} 项全部通过[/green]")
    steps = plan.get("summary", {}).get("step_count", 0)
    calls = plan.get("summary", {}).get("tool_calls", 0)
    console.print(
        f"物业费说明完成：{record['report_id']} 步骤 {steps} 工具 {calls}"
    )


@app.command()
def show(
    report_id: str = typer.Option(..., "--report-id", "-r", help=REPORT_HELP),
    db: Path = typer.Option(None, "--db", help=DB_HELP, dir_okay=False),
) -> None:
    """Print the rendered markdown of one report."""
    row = SheetStore(db).get(report_id)
    if row is None:
        console.print(f"[red]未知报告：{report_id}[/red]")
        raise typer.Exit(2)
    console.print(row["markdown"], markup=False)


@app.command()
def export(
    report_id: str = typer.Option(..., "--report-id", "-r", help=REPORT_HELP),
    out: Path = typer.Option(..., "--out", "-o", help="导出路径", dir_okay=False),
    db: Path = typer.Option(None, "--db", help=DB_HELP, dir_okay=False),
) -> None:
    """Write the rendered markdown to a file."""
    row = SheetStore(db).get(report_id)
    if row is None:
        console.print(f"[red]未知报告：{report_id}[/red]")
        raise typer.Exit(2)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(row["markdown"], encoding="utf-8")
    size = len(row["markdown"].encode("utf-8"))
    console.print(f"[green]已导出：{out}（{size} 字节）[/green]")


@app.command()
def revise(
    report_id: str = typer.Option(..., "--report-id", "-r", help=REPORT_HELP),
    patch: str = typer.Option(..., "--patch", help="JSON 补丁，只允许 output 五个键"),
    db: Path = typer.Option(None, "--db", help=DB_HELP, dir_okay=False),
) -> None:
    """Apply a text patch, re-run the gates and bump the version."""
    try:
        payload = json.loads(patch)
    except json.JSONDecodeError as exc:
        console.print(f"[red]补丁不是合法 JSON：{exc}[/red]")
        raise typer.Exit(2) from exc
    try:
        record = engine.apply_edits(report_id, payload, store=SheetStore(db))
    except ReportNotFound:
        console.print(f"[red]未知报告：{report_id}[/red]")
        raise typer.Exit(2) from None
    except ConfirmedVersionError as exc:
        console.print(f"[red]已确认版本不可修改：{exc}[/red]")
        raise typer.Exit(4) from exc
    except TamperError as exc:
        console.print(f"[red]存储完整性校验失败：{exc}[/red]")
        raise typer.Exit(5) from exc
    except EditsRejected as exc:
        console.print(f"[red]补丁未通过门禁：{exc}[/red]")
        raise typer.Exit(4) from exc
    console.print(f"[green]已升版：{record['report_id']}（v{record['version']}）[/green]")


@app.command()
def confirm(
    report_id: str = typer.Option(..., "--report-id", "-r", help=REPORT_HELP),
    db: Path = typer.Option(None, "--db", help=DB_HELP, dir_okay=False),
) -> None:
    """Verify the proof digest and confirm the sheet."""
    try:
        record = engine.confirm_report(report_id, store=SheetStore(db))
    except ReportNotFound:
        console.print(f"[red]未知报告：{report_id}[/red]")
        raise typer.Exit(2) from None
    except TamperError as exc:
        console.print(f"[red]摘要校验失败：{exc}[/red]")
        raise typer.Exit(4) from exc
    console.print(f"[green]已确认：{record['report_id']}（v{record['version']}）[/green]")


@app.command()
def confirm_agent_plan(
    report_id: str = typer.Option(..., "--report-id", "-r", help=REPORT_HELP),
    db: Path = typer.Option(None, "--db", help=DB_HELP, dir_okay=False),
) -> None:
    """Confirm an agent sheet after replaying every tool observation."""
    try:
        row = confirm_agent(report_id, store=SheetStore(db))
    except ReportNotFound:
        console.print(f"[red]未知报告：{report_id}[/red]")
        raise typer.Exit(2) from None
    except TamperError as exc:
        console.print(f"[red]复核失败：{exc}[/red]")
        raise typer.Exit(4) from exc
    console.print(f"[green]已确认：{row['report_id']} 状态 {row['status']}[/green]")


@app.command()
def history(
    limit: int = typer.Option(10, "--limit", "-n", min=1, max=50, help="返回条数"),
    db: Path = typer.Option(None, "--db", help=DB_HELP, dir_okay=False),
) -> None:
    """List recent sheets."""
    rows = SheetStore(db).list()[:limit]
    if not rows:
        console.print("暂无记录")
        return
    for row in rows:
        console.print(
            f"{row['report_id']} v{row['version']} {row['status']} "
            f"疑点 {row['item_count']} 阻断 {row['blocking']} {row['updated_at']}"
        )


@app.command()
def doctor() -> None:
    """Report package and sample availability."""
    sample = Path(__file__).resolve().parents[2] / "examples" / "property-fee-case.json"
    console.print(f"package=property_fee version={__version__} gates={spec.GATE_CHECKS}")
    console.print(f"sample={'ok' if sample.exists() else 'missing'} path={sample}")
    console.print("model env: LLM_BASE_URL / LLM_API_KEY / LLM_MODEL / LLM_TIMEOUT_SECONDS")
    console.print("兼容旧名: PROPERTY_FEE_MODEL_BASE_URL / _API_KEY / _NAME / _TIMEOUT")
    console.print("解析顺序：非空外部环境字段优先，其次 SQLite 保存值；每次调用重新解析")
    if not sample.exists():
        raise typer.Exit(1)


settings_app = typer.Typer(help="BYOK 模型设置")


@settings_app.command("show")
def settings_show() -> None:
    console.print(json.dumps(ai_settings.settings_view(), ensure_ascii=False, indent=2))


@settings_app.command("set")
def settings_set(
    base_url: str = typer.Option(..., "--base-url"),
    model: str = typer.Option(..., "--model"),
    api_key: str = typer.Option("", "--api-key"),
) -> None:
    console.print(
        json.dumps(
            ai_settings.save_settings(base_url, model, api_key or None),
            ensure_ascii=False,
            indent=2,
        )
    )


@settings_app.command("clear")
def settings_clear() -> None:
    console.print(json.dumps(ai_settings.clear_key(), ensure_ascii=False, indent=2))


@settings_app.command("probe")
def settings_probe() -> None:
    console.print(json.dumps(ai_settings.probe_saved(), ensure_ascii=False, indent=2))


app.add_typer(settings_app, name="settings")

if __name__ == "__main__":
    app()
