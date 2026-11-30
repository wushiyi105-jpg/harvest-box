"""CLI 入口：python -m harvest_box web / demo。"""
import json

import typer
import uvicorn

from harvest_box.adapters.db import init_db
from harvest_box.domain.allocate import build_report, export_markdown, seed_state

app = typer.Typer(help="Harvest Box：采购周箱分配")


@app.command()
def web(host: str = "127.0.0.1", port: int = 8000) -> None:
    """启动 Web 工作台。"""
    init_db()
    uvicorn.run("harvest_box.iface.web:app", host=host, port=port, reload=False)


@app.command()
def demo(json_out: bool = False) -> None:
    """用内置样例跑一次周箱分配，输出报告。"""
    report = build_report(seed_state())
    if json_out:
        typer.echo(json.dumps(report, ensure_ascii=False, indent=2))
        return
    typer.echo(export_markdown(report))


if __name__ == "__main__":
    app()
