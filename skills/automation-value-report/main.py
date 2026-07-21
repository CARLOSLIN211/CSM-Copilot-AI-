"""Generate customer-facing automation value HTML reports."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from html import escape
from pathlib import Path
from typing import Any

SKILL_NAME = "automation-value-report"
EFFICIENCY_MULTIPLIER = 5
WORK_HOURS_PER_DAY = 8
ANNUAL_WORK_DAYS = 250
LABOR_COST_PER_PERSON = 50000


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate automation value HTML reports.")
    parser.add_argument("--input", required=True, help="Path to input JSON.")
    parser.add_argument("--output", required=True, help="Path to output JSON.")
    parser.add_argument("--report-output-dir", help="Directory for generated HTML reports.")
    args = parser.parse_args()

    payload = load_payload(Path(args.input))
    output_dir = Path(args.report_output_dir or value(payload, "output_dir") or "outputs")
    output_dir.mkdir(parents=True, exist_ok=True)

    html, missing_fields, warnings = build_report(payload)
    enterprise_full_name = str(value(payload, "customer_name", "organization_name") or value(payload, "customer_short_name") or "customer")
    report_path = output_dir / f"【{safe_filename(enterprise_full_name)}】-自动化应用价值报告.html"
    report_path.write_text(html, encoding="utf-8")

    result = {
        "success": True,
        "skill_name": SKILL_NAME,
        "output_files": [str(report_path)],
        "report_path": str(report_path),
        "report_summary": "自动化应用价值报告已生成。",
        "html_text": html,
        "display_text": html,
        "missing_fields": missing_fields,
        "warnings": warnings,
    }
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_payload(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data[0] if data and isinstance(data[0], dict) else {}
    return data if isinstance(data, dict) else {}


def build_report(payload: dict[str, Any]) -> tuple[str, list[str], list[str]]:
    customer_name = display(value(payload, "customer_name", "organization_name"))
    customer_short_name = display(value(payload, "customer_short_name", "customer_name", "organization_name"))
    period = display(value(payload, "report_period", "data_period", "target_month", "period"), "数据周期待补充")
    report_month = display(value(payload, "report_month", "target_month", "period_label"), "自动化应用价值报告")
    industry = display(value(payload, "industry", "customer_industry"), "行业待补充")
    customer_type = display(value(payload, "customer_type", "customer_segment"), industry)
    generated_at = date.today().isoformat()

    total_runtime = number(value(payload, "total_runtime_hours", "half_year_total_runtime_hours", "half_year_total_run_hours"))
    formal_runtime = number(value(payload, "formal_runtime_hours", "half_year_formal_runtime_hours", "monthly_avg_formal_runtime_hours"))
    formal_ratio = ratio(value(payload, "formal_runtime_ratio", "formal_share"))
    run_count = number(value(payload, "total_run_count", "run_count"))
    normal_rate = ratio(value(payload, "normal_end_rate", "normal_finish_rate"))
    active_apps = number(value(payload, "active_app_count", "active_applications", "active_apps_current_period"))
    new_apps = number(value(payload, "new_app_count", "new_applications", "current_month_new_apps"))
    total_apps = number(value(payload, "total_app_count", "total_applications"))
    provided_person_days = number(value(payload, "automation_person_days"))
    provided_fte = number(value(payload, "fte", "productivity_improvement"))
    provided_value_amount = number(value(payload, "roi_value_amount", "value_amount"))
    cumulative_value_amount = number(value(payload, "cumulative_value_amount", "total_value_amount", "cumulative_roi_value_amount"))
    account_count = number(value(payload, "account_count", "total_advanced_accounts"))
    maturity = display(value(payload, "maturity_level", "maturity"), "待补充")
    top_app_runtime = number(value(payload, "top_app_runtime_hours", "top_apps_accumulated_hours"))

    person_days = (
        formal_runtime * EFFICIENCY_MULTIPLIER / WORK_HOURS_PER_DAY
        if formal_runtime is not None
        else provided_person_days
    )
    fte = person_days / ANNUAL_WORK_DAYS if person_days is not None else provided_fte
    value_amount = fte * LABOR_COST_PER_PERSON if fte is not None else provided_value_amount

    missing_fields = missing(payload, {
        "customer_name": ["customer_name", "organization_name"],
        "report_period": ["report_period", "data_period", "target_month", "period"],
        "total_runtime_hours": ["total_runtime_hours", "half_year_total_runtime_hours", "half_year_total_run_hours"],
        "formal_runtime_hours": ["formal_runtime_hours", "half_year_formal_runtime_hours", "monthly_avg_formal_runtime_hours"],
        "active_app_count": ["active_app_count", "active_applications", "active_apps_current_period"],
        "top_applications": ["top_applications", "top_apps", "top_app_runtime_hours", "top_apps_accumulated_hours"],
    })
    warnings = []
    if value_amount is None:
        warnings.append("未提供正式运行时长、自动化人天或提升人效，报告未生成金额类价值断言。")
    if not has_any(payload, ["top_applications", "top_apps"]) and top_app_runtime is None:
        warnings.append("未提供TOP应用明细，报告仅保留应用总览。")

    top_apps = top_application_rows(payload, top_app_runtime)
    trend_rows = monthly_trend_rows(payload)
    action_rows = action_priority_rows(payload, top_apps)
    focus_areas = infer_focus_areas(payload, top_apps)
    business_modules = business_module_rows(payload, top_apps, focus_areas)

    data_basis = "客户自动化生产力数据、已提供的应用运行数据与业务上下文"
    if value(payload, "public_context_used"):
        data_basis += "，并结合公开业务背景作定性解释"

    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{customer_name}｜{report_month}</title>
  <style>
    :root {{
      --bg:#f6f7fb; --card:#ffffff; --ink:#1f2937; --muted:#6b7280; --line:#e5e7eb;
      --blue:#2563eb; --cyan:#0891b2; --green:#059669; --orange:#ea580c; --purple:#7c3aed; --red:#dc2626;
      --soft-blue:#eff6ff; --soft-cyan:#ecfeff; --soft-green:#ecfdf5; --soft-orange:#fff7ed; --soft-purple:#f5f3ff;
    }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; background:var(--bg); color:var(--ink); font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",Arial,sans-serif; line-height:1.65; }}
    .wrap {{ max-width:1180px; margin:0 auto; padding:28px 22px 64px; }}
    .hero {{ position:relative; overflow:hidden; border-radius:28px; background:linear-gradient(135deg,#111827 0%,#b91c1c 52%,#f59e0b 100%); color:#fff; padding:42px 40px; margin-bottom:22px; box-shadow:0 18px 45px rgba(185,28,28,.22); }}
    .hero:after {{ content:""; position:absolute; right:-100px; top:-110px; width:360px; height:360px; background:rgba(255,255,255,.12); border-radius:50%; }}
    .eyebrow {{ letter-spacing:.12em; text-transform:uppercase; font-size:13px; opacity:.82; }}
    .hero h1 {{ margin:10px 0 10px; font-size:34px; line-height:1.18; letter-spacing:0; }}
    .hero p {{ max-width:850px; margin:0; color:#fff7ed; font-size:16px; }}
    .hero .meta {{ display:flex; gap:12px; flex-wrap:wrap; margin-top:24px; }}
    .pill {{ display:inline-flex; align-items:center; padding:7px 12px; border-radius:999px; background:rgba(255,255,255,.16); border:1px solid rgba(255,255,255,.22); font-size:13px; }}
    .grid {{ display:grid; gap:16px; }}
    .kpis {{ grid-template-columns:repeat(4,minmax(0,1fr)); margin-bottom:18px; }}
    .card {{ background:var(--card); border:1px solid var(--line); border-radius:22px; padding:22px; box-shadow:0 10px 30px rgba(15,23,42,.05); }}
    .kpi .label {{ color:var(--muted); font-size:13px; }}
    .kpi .value {{ font-size:30px; font-weight:800; margin-top:4px; letter-spacing:0; }}
    .kpi .note {{ font-size:12px; color:var(--muted); margin-top:6px; }}
    .section {{ margin-top:22px; }}
    .section h2 {{ font-size:24px; margin:0 0 12px; letter-spacing:0; }}
    .section .lead {{ margin:0 0 16px; color:var(--muted); }}
    .two {{ grid-template-columns:1.15fr .85fr; }}
    .three {{ grid-template-columns:repeat(3,minmax(0,1fr)); }}
    .tag {{ display:inline-block; padding:4px 9px; border-radius:999px; font-size:12px; background:var(--soft-blue); color:#1d4ed8; margin-right:6px; }}
    .tag.green {{ background:var(--soft-green); color:#047857; }}
    .tag.orange {{ background:var(--soft-orange); color:#c2410c; }}
    .tag.purple {{ background:var(--soft-purple); color:#6d28d9; }}
    .tag.cyan {{ background:var(--soft-cyan); color:#0e7490; }}
    .bar-row {{ margin:13px 0; }}
    .bar-head {{ display:flex; justify-content:space-between; gap:10px; font-size:13px; margin-bottom:6px; }}
    .bar {{ height:10px; background:#eef2ff; border-radius:999px; overflow:hidden; }}
    .bar span {{ display:block; height:100%; border-radius:999px; background:linear-gradient(90deg,var(--blue),var(--cyan)); }}
    .bar.green span {{ background:linear-gradient(90deg,var(--green),#34d399); }}
    .bar.orange span {{ background:linear-gradient(90deg,var(--orange),#fb923c); }}
    .bar.purple span {{ background:linear-gradient(90deg,var(--purple),#a78bfa); }}
    table {{ width:100%; border-collapse:collapse; font-size:13px; }}
    th,td {{ padding:11px 10px; border-bottom:1px solid var(--line); vertical-align:top; }}
    th {{ text-align:left; color:#475569; background:#f8fafc; font-weight:700; }}
    td.num {{ text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
    .chart-head {{ display:flex; align-items:baseline; justify-content:space-between; gap:12px; margin-bottom:8px; }}
    .chart-head h3 {{ margin:0; }}
    .chart-unit {{ color:var(--muted); font-size:12px; white-space:nowrap; }}
    .chart {{ height:250px; display:flex; align-items:stretch; gap:13px; padding:18px 10px 8px; border-bottom:1px solid #cbd5e1; border-radius:18px 18px 0 0; background:repeating-linear-gradient(to bottom,#f8fafc 0,#f8fafc 49px,#e5e7eb 50px); }}
    .col {{ flex:1; height:100%; display:flex; flex-direction:column; justify-content:flex-end; align-items:center; gap:5px; min-width:0; }}
    .col-value {{ color:#475569; font-size:11px; font-weight:700; white-space:nowrap; }}
    .colbar {{ width:100%; max-width:52px; border-radius:10px 10px 4px 4px; background:linear-gradient(180deg,#b91c1c,#f59e0b); min-height:12px; }}
    .col small {{ color:var(--muted); font-size:11px; text-align:center; white-space:nowrap; }}
    .chart-axis {{ margin-top:5px; color:var(--muted); font-size:11px; text-align:right; }}
    .chart-empty {{ height:250px; display:grid; place-items:center; border-radius:18px; background:#f8fafc; color:var(--muted); font-size:13px; }}
    .insight {{ border-left:4px solid #b91c1c; background:#fff7ed; padding:14px 16px; border-radius:14px; margin-top:12px; color:#334155; }}
    .matrix {{ display:grid; grid-template-columns:1fr 1fr 1fr; gap:14px; }}
    .matrix .cell {{ padding:16px; border-radius:18px; background:#f8fafc; border:1px solid var(--line); }}
    .matrix h3,.card h3 {{ margin:0 0 8px; font-size:17px; letter-spacing:0; }}
    .matrix p,.card p {{ margin:0; color:#4b5563; }}
    .list {{ padding-left:18px; margin:8px 0 0; }}
    .list li {{ margin:6px 0; }}
    .step {{ position:relative; padding-left:28px; margin:13px 0; }}
    .step:before {{ content:""; position:absolute; left:7px; top:8px; width:10px; height:10px; border-radius:50%; background:#b91c1c; }}
    .step:after {{ content:""; position:absolute; left:11px; top:22px; width:2px; height:calc(100% + 4px); background:#fee2e2; }}
    .step:last-child:after {{ display:none; }}
    .footer {{ margin-top:28px; color:#64748b; font-size:12px; text-align:center; }}
    .print {{ position:fixed; right:22px; bottom:22px; border:0; background:#111827; color:#fff; border-radius:999px; padding:12px 16px; box-shadow:0 12px 30px rgba(15,23,42,.25); cursor:pointer; }}
    @media(max-width:920px) {{ .kpis,.two,.three,.matrix {{ grid-template-columns:1fr; }} .hero {{ padding:30px 24px; }} .hero h1 {{ font-size:28px; }} .print {{ display:none; }} }}
    @media print {{ body {{ background:#fff; }} .wrap {{ max-width:none; padding:0; }} .card,.hero {{ box-shadow:none; }} .print {{ display:none; }} .section {{ break-inside:avoid; }} }}
  </style>
</head>
<body>
  <button class="print" onclick="window.print()">打印 / 另存 PDF</button>
  <main class="wrap">
    <section class="hero">
      <div class="eyebrow">Customer Application Value Report</div>
      <h1>{customer_name}<br>{report_month}</h1>
      <p>围绕自动化运行规模、核心应用、业务链路和下一阶段治理重点，输出一份可用于客户沟通的应用价值报告。</p>
      <div class="meta">
        <span class="pill">数据周期：{period}</span>
        <span class="pill">客户类型：{customer_type}</span>
        <span class="pill">重点：{escape(" × ".join(focus_areas))}</span>
        <span class="pill">客户：{customer_name}</span>
      </div>
    </section>

    <section class="grid kpis">
      {kpi_card("本周期正式运行时长", compact_hours(formal_runtime), f"总运行时长 {compact_hours(total_runtime)}，正式运行占比 {format_percent(formal_ratio)}")}
      {kpi_card("自动化节省人天", format_number(person_days, 2), "按正式运行时长 × 5 倍效率 ÷ 8h 估算")}
      {kpi_card("提升人效", format_number(fte, 2), f"相当于 {format_number(fte, 2)} 名全职员工年度产能")}
      {kpi_card("本周期增值金额", money(value_amount), cumulative_value_note(cumulative_value_amount))}
    </section>

    <section class="section card">
      <h2>一、报告驾驶舱与应用总览</h2>
      <p class="lead">{dashboard_lead(formal_runtime, person_days, total_apps, active_apps, new_apps)}</p>
      <div class="grid two">
        <div>
          {trend_chart(trend_rows, formal_runtime)}
          <div class="insight">{trend_insight(trend_rows, formal_runtime)}</div>
        </div>
        <div>
          <h3>数据判断</h3>
          <ul class="list">
            {data_judgment_items(total_apps, active_apps, new_apps, run_count, normal_rate, account_count, maturity, top_apps, focus_areas, missing_fields)}
          </ul>
        </div>
      </div>
    </section>

    <section class="section grid two">
      <div class="card">
        <h2>二、核心业务现状：{escape(focus_areas[0])}是主线</h2>
        <p class="lead">{business_status_lead(top_apps, focus_areas)}</p>
        {top_app_bars(top_apps)}
        <div class="insight">{business_status_conclusion(customer_short_name, focus_areas)}</div>
      </div>
      <div class="card">
        <h2>本期运行应用 TOP15</h2>
        {top_app_table(top_apps)}
      </div>
    </section>

    <section class="section card">
      <h2>三、独立标杆模块：自动化运营成熟度对比</h2>
      <p class="lead">成熟组织的自动化能力通常会经历“单点替代人工、流程批量运行、跨系统数据闭环、经营指标自动预警”四个阶段。当前报告根据已提供运行数据给出定性判断，不替代客户内部成熟度评估。</p>
      <div class="matrix">
        <div class="cell"><span class="tag green">当前优势</span><h3>高频流程已形成运行规模</h3><p>{benchmark_advantage(top_apps, formal_runtime)}</p></div>
        <div class="cell"><span class="tag orange">管理挑战</span><h3>应用资产需要分层治理</h3><p>{benchmark_challenge(total_apps, active_apps)}</p></div>
        <div class="cell"><span class="tag purple">升级方向</span><h3>从应用运行到经营闭环</h3><p>把自动化结果接入业务看板、异常提醒和责任人机制，让节省工时进一步转化为经营控制力。</p></div>
      </div>
    </section>

    <section class="section grid three">
      {''.join(module_card(index + 4, module) for index, module in enumerate(business_modules))}
    </section>

    <section class="section grid two">
      <div class="card">
        <h2>七、下一阶段升级路径</h2>
        {upgrade_steps(focus_areas, top_apps)}
      </div>
      <div class="card">
        <h2>八、行动建议与优先级</h2>
        {action_table(action_rows)}
        <div class="insight">建议先从“TOP 应用稳定性治理 + 核心业务链路闭环 + 应用资产治理”三个方向突破：既承接现有最高运行价值，也能把自动化价值从节省工时升级为经营控制力。</div>
      </div>
    </section>

    <div class="footer">报告基于{escape(data_basis)}整理；价值金额按提升人效 × 单人用工成本 50,000 元估算。缺失字段：{escape(", ".join(missing_fields) if missing_fields else "无")}。</div>
  </main>
</body>
</html>
"""
    return html, missing_fields, warnings


def value(payload: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in payload and payload[key] not in (None, ""):
            return payload[key]
    return None


def has_any(payload: dict[str, Any], keys: list[str]) -> bool:
    return any(value(payload, key) is not None for key in keys)


def missing(payload: dict[str, Any], groups: dict[str, list[str]]) -> list[str]:
    return [name for name, keys in groups.items() if not has_any(payload, keys)]


def display(raw: Any, default: str = "待补充") -> str:
    if raw is None or raw == "":
        return default
    return escape(str(raw))


def number(raw: Any) -> float | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).replace(",", "").strip()
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    return float(match.group(0)) if match else None


def ratio(raw: Any) -> float | None:
    numeric = number(raw)
    if numeric is None:
        return None
    return numeric / 100 if numeric > 1 else numeric


def format_number(raw: float | None, digits: int = 1) -> str:
    if raw is None:
        return "待补充"
    if abs(raw - round(raw)) < 0.05:
        return f"{round(raw):,}"
    return f"{raw:,.{digits}f}"


def format_percent(raw: float | None) -> str:
    return "待补充" if raw is None else f"{raw * 100:.1f}%"


def compact_hours(raw: float | None) -> str:
    return "待补充" if raw is None else f"{format_number(raw)}h"


def hours(raw: float | None) -> str:
    return "待补充" if raw is None else f"{format_number(raw)} 小时"


def money(raw: float | None) -> str:
    return "待补充" if raw is None else f"¥{format_number(raw, 0)}"


def kpi_card(label: str, value_text: str, note: str) -> str:
    return f'<div class="card kpi"><div class="label">{escape(label)}</div><div class="value">{escape(value_text)}</div><div class="note">{escape(note)}</div></div>'


def cumulative_value_note(raw: float | None) -> str:
    return f"累计增值金额 {money(raw)}" if raw is not None else "按提升人效 × 50,000 元估算"


def top_application_rows(payload: dict[str, Any], top_app_runtime: float | None) -> list[dict[str, Any]]:
    raw_apps = value(payload, "top_applications", "top_apps")
    rows: list[dict[str, Any]] = []
    if isinstance(raw_apps, list):
        for index, item in enumerate(raw_apps[:15], start=1):
            if isinstance(item, dict):
                name = display(value(item, "name", "application_name", "app_name"), f"TOP应用{index}")
                runner = display(value(item, "runner", "operator", "owner", "user_name"), "待补充")
                runtime_num = number(value(item, "runtime_hours", "hours", "current_period_runtime_hours", "current_runtime_hours"))
                cumulative_num = number(value(item, "cumulative_runtime_hours", "total_runtime_hours"))
                increment_num = number(value(item, "increment", "increment_hours", "new_runtime_hours"))
            else:
                name, runner = display(item), "待补充"
                runtime_num, cumulative_num, increment_num = None, None, None
            rows.append({
                "name": name,
                "runner": runner,
                "runtime": runtime_num,
                "cumulative": cumulative_num,
                "increment": increment_num,
                "runtime_text": compact_hours(runtime_num) if runtime_num is not None else "待补充",
                "cumulative_text": compact_hours(cumulative_num) if cumulative_num is not None else "待补充",
                "increment_text": compact_hours(increment_num) if increment_num is not None else "待补充",
            })
    if not rows and top_app_runtime is not None:
        rows.append({
            "name": "TOP应用累计",
            "runner": "待补充",
            "runtime": None,
            "cumulative": top_app_runtime,
            "increment": None,
            "runtime_text": "待补充",
            "cumulative_text": compact_hours(top_app_runtime),
            "increment_text": "待补充",
        })
    return rows


def top_app_table(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return '<p class="lead">暂未提供 TOP 应用明细。建议补充应用名称、运行者、周期运行时长与累计运行时长，用于形成客户可读的价值复盘。</p>'
    body = "".join(
        f"<tr><td>{row['name']}</td><td>{row['runner']}</td><td class=\"num\">{row['runtime_text']}</td></tr>"
        for row in rows[:15]
    )
    return f"<table><thead><tr><th>应用</th><th>运行者</th><th class=\"num\">本期时长</th></tr></thead><tbody>{body}</tbody></table>"


def top_app_bars(rows: list[dict[str, Any]]) -> str:
    ranked = [row for row in rows if row.get("cumulative") is not None or row.get("runtime") is not None][:5]
    if not ranked:
        return '<p class="lead">当前缺少可用于累计价值排序的 TOP 应用时长。建议补充累计运行时长后生成条形对比。</p>'
    max_value = max(float(row.get("cumulative") or row.get("runtime") or 0) for row in ranked) or 1
    colors = ["orange", "green", "purple", "", "green"]
    html = []
    for index, row in enumerate(ranked):
        metric = float(row.get("cumulative") or row.get("runtime") or 0)
        width = max(6, min(100, round(metric / max_value * 100)))
        color = colors[index % len(colors)]
        label = row["cumulative_text"] if row.get("cumulative") is not None else row["runtime_text"]
        html.append(
            f'<div class="bar-row"><div class="bar-head"><span>{row["name"]}</span><b>{label}</b></div><div class="bar {color}"><span style="width:{width}%"></span></div></div>'
        )
    return "".join(html)


def monthly_trend_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    raw = value(payload, "monthly_trend", "trend_data", "runtime_trend")
    rows: list[dict[str, Any]] = []
    if isinstance(raw, list):
        for item in raw[-12:]:
            if isinstance(item, dict):
                label = month_label(value(item, "month", "period", "date", "label"))
                hours_value = number(value(item, "formal_runtime_hours", "runtime_hours", "hours", "value"))
            else:
                label, hours_value = month_label(item), None
            if label:
                rows.append({"label": label, "hours": hours_value})
    return rows


def trend_chart(rows: list[dict[str, Any]], fallback_hours: float | None) -> str:
    if not rows:
        return (
            '<div class="chart-head"><h3>月度正式运行时长</h3><span class="chart-unit">单位：小时</span></div>'
            '<div class="chart-empty">暂无月度运行时长明细，请按月份补充数据。</div>'
            '<div class="chart-axis">横轴：月份</div>'
        )
    max_hours = max(float(row.get("hours") or 0) for row in rows) or 1
    cols = []
    for row in rows:
        raw_hours = row.get("hours")
        height = max(12, min(172, round(float(raw_hours or 0) / max_hours * 172)))
        value_text = format_number(raw_hours, 1)
        cols.append(
            f'<div class="col" title="{row["label"]}：{value_text} 小时">'
            f'<span class="col-value">{value_text}</span>'
            f'<div class="colbar" style="height:{height}px"></div>'
            f'<small>{row["label"]}</small></div>'
        )
    return (
        '<div class="chart-head"><h3>月度正式运行时长</h3><span class="chart-unit">单位：小时</span></div>'
        f'<div class="chart" aria-label="横轴为月份、数据为正式运行时长的柱状图">{"".join(cols)}</div>'
        '<div class="chart-axis">横轴：月份</div>'
    )


def trend_insight(rows: list[dict[str, Any]], fallback_hours: float | None) -> str:
    numeric = [float(row["hours"]) for row in rows if row.get("hours") is not None]
    if len(numeric) >= 2:
        avg = sum(numeric) / len(numeric)
        peak = max(numeric)
        return f"观察：近 {len(numeric)} 个月平均正式运行 {compact_hours(avg)}，峰值达到 {compact_hours(peak)}，可用于判断自动化运行是否进入稳定高位区间。"
    return f"观察：本周期已提供正式运行时长 {compact_hours(fallback_hours)}。建议补充连续月度趋势，用于判断自动化价值是否稳定释放。"


def month_label(raw: Any) -> str:
    text = display(raw, "").strip()
    if not text:
        return ""
    compact = re.fullmatch(r"(\d{4})(\d{2})", text)
    if compact:
        return f"{compact.group(1)}-{compact.group(2)}"
    separated = re.match(r"^(\d{4})[-/.年](\d{1,2})(?:[-/.月].*)?$", text)
    if separated:
        return f"{separated.group(1)}-{int(separated.group(2)):02d}"
    return text


def data_judgment_items(
    total_apps: float | None,
    active_apps: float | None,
    new_apps: float | None,
    run_count: float | None,
    normal_rate: float | None,
    account_count: float | None,
    maturity: str,
    top_apps: list[dict[str, Any]],
    focus_areas: list[str],
    missing_fields: list[str],
) -> str:
    top_names = "、".join(str(row["name"]) for row in top_apps[:3]) if top_apps else "TOP 应用待补充"
    items = [
        f"<li>应用规模：总应用 {format_number(total_apps, 0)} 个，活跃应用 {format_number(active_apps, 0)} 个，新增应用 {format_number(new_apps, 0)} 个。</li>",
        f"<li>运行质量：累计运行次数 {format_number(run_count, 0)}，正常结束率 {format_percent(normal_rate)}，账号规模 {format_number(account_count, 0)}。</li>",
        f"<li>价值中心：TOP 应用集中在 {top_names}，建议重点映射到 {'、'.join(focus_areas)} 等业务链路。</li>",
        f"<li>成熟度：当前成熟度为 {maturity}，下一阶段应从运行规模转向稳定性、责任人和业务闭环治理。</li>",
    ]
    if missing_fields:
        items.append(f"<li>数据补充：建议补齐 {escape('、'.join(missing_fields))}，用于提升报告置信度。</li>")
    return "".join(items)


def dashboard_lead(
    formal_runtime: float | None,
    person_days: float | None,
    total_apps: float | None,
    active_apps: float | None,
    new_apps: float | None,
) -> str:
    return (
        f"本周期自动化已经具备可量化经营价值：正式运行 {hours(formal_runtime)}，"
        f"折算节省 {format_number(person_days, 2)} 人天。应用数量达到 {format_number(total_apps, 0)} 个，"
        f"本期活跃 {format_number(active_apps, 0)} 个，本期新增 {format_number(new_apps, 0)} 个。"
        "报告优先基于可测量数据解释业务价值，对缺失字段仅提出补充建议。"
    )


def business_status_lead(top_apps: list[dict[str, Any]], focus_areas: list[str]) -> str:
    top_names = "、".join(str(row["name"]) for row in top_apps[:5]) if top_apps else "已上线自动化应用"
    return f"从 TOP 应用看，当前高价值链路集中在 {top_names}。建议把这些应用归并到 {'、'.join(focus_areas)}，再按负责人、稳定性、产出物和 ROI 做分层复盘。"


def business_status_conclusion(customer_short_name: str, focus_areas: list[str]) -> str:
    return f"结论：{customer_short_name} 当前自动化价值主线是“{' + '.join(focus_areas[:3])}”。优先把这些高频应用做稳定性治理和指标化复盘。"


def benchmark_advantage(top_apps: list[dict[str, Any]], formal_runtime: float | None) -> str:
    if top_apps:
        return f"{top_apps[0]['name']} 等高频应用贡献了主要运行时长，正式运行规模达到 {compact_hours(formal_runtime)}，适合沉淀为标准自动化资产。"
    return f"正式运行规模达到 {compact_hours(formal_runtime)}，但仍需补齐 TOP 应用明细后才能判断标杆流程。"


def benchmark_challenge(total_apps: float | None, active_apps: float | None) -> str:
    return f"应用总量 {format_number(total_apps, 0)}、活跃应用 {format_number(active_apps, 0)}，后续需要按业务链路、负责人、稳定性和 ROI 做分层治理。"


def infer_focus_areas(payload: dict[str, Any], top_apps: list[dict[str, Any]]) -> list[str]:
    text = " ".join([
        str(value(payload, "industry", "customer_industry") or ""),
        " ".join(str(row["name"]) for row in top_apps),
    ]).lower()
    if any(token in text for token in ["餐饮", "门店", "srm", "汇联易", "库存", "美团", "外卖", "团购"]):
        return ["财务共享", "供应链库存", "平台账单", "经营报表"]
    if any(token in text for token in ["电商", "sku", "履约", "订单", "销售", "bi", "平台"]):
        return ["电商数据", "库存履约", "平台账单", "经营报表"]
    if any(token in text for token in ["财务", "发票", "报销", "结算", "账单"]):
        return ["财务共享", "结算对账", "经营报表", "应用治理"]
    return ["核心高频流程", "数据处理", "经营报表", "应用治理"]


def business_module_rows(
    payload: dict[str, Any],
    top_apps: list[dict[str, Any]],
    focus_areas: list[str],
) -> list[dict[str, str]]:
    top_names = "、".join(str(row["name"]) for row in top_apps[:3]) if top_apps else "TOP 应用"
    current_status = strip_terminal_punctuation(display(value(payload, "customer_current_status"), "当前业务状态待补充"))
    modules = [
        {
            "title": f"{focus_areas[0]}自动化深化",
            "tag": "核心业务模块一",
            "tag_class": "cyan",
            "body": f"{top_names} 是当前最直接的价值入口。建议围绕这些应用补齐负责人、输入系统、输出表单和异常处理机制，形成可复盘的自动化资产。",
            "items": [
                "建立核心应用的成功率、失败原因和重跑机制。",
                "按业务链路沉淀标准作业说明，减少单点人员依赖。",
                "把节省工时与业务产出绑定，形成月度价值复盘口径。",
            ],
        },
        {
            "title": f"{focus_areas[1]}协同",
            "tag": "核心业务模块二",
            "tag_class": "orange",
            "body": f"{current_status}。下一阶段建议把高频应用从单点运行推进到跨系统数据协同，优先识别上下游系统、数据源和责任部门。",
            "items": [
                "补齐 TOP 应用的部门归属、系统来源和产出物。",
                "把人工核对、下载、汇总类流程升级为异常提醒。",
                "优先选择高运行时长、重复性强、跨部门协同明显的场景复制。",
            ],
        },
        {
            "title": f"{focus_areas[2]}与价值看板",
            "tag": "核心业务模块三",
            "tag_class": "purple",
            "body": "建议把自动化运行结果与业务指标放到同一张复盘视图中，让管理层同时看到节省工时、流程稳定性、异常闭环和可复制机会。",
            "items": [
                "以月度为单位输出运行价值、失败治理和新增场景。",
                "把 TOP 应用沉淀为标杆案例，用于跨部门推广。",
                "对低频、重复、无人维护应用建立清理和治理机制。",
            ],
        },
    ]
    return modules


def module_card(section_number: int, module: dict[str, str]) -> str:
    items = "".join(f"<li>{escape(item)}</li>" for item in module["items"])
    return (
        f'<div class="card"><h2>{chinese_section_number(section_number)}、{escape(module["title"])}</h2>'
        f'<p><span class="tag {module["tag_class"]}">{escape(module["tag"])}</span></p>'
        f'<p>{module["body"]}</p><ul class="list">{items}</ul></div>'
    )


def chinese_section_number(value_num: int) -> str:
    return {4: "四", 5: "五", 6: "六"}.get(value_num, str(value_num))


def upgrade_steps(focus_areas: list[str], top_apps: list[dict[str, Any]]) -> str:
    top_name = str(top_apps[0]["name"]) if top_apps else "TOP 应用"
    steps = [
        ("阶段 1：高价值应用稳定性治理", f"优先治理 {top_name} 等 TOP 应用，建立成功率、失败原因、重跑机制和责任人。"),
        ("阶段 2：应用资产分层管理", "按高频生产、低频生产、调试验证、待下线四类分层，减少重复应用和无人维护应用。"),
        ("阶段 3：打通核心业务数据", f"围绕 {'、'.join(focus_areas[:3])} 沉淀统一数据表，为异常预警和经营复盘提供看板基础。"),
        ("阶段 4：形成自动化价值驾驶舱", "面向管理层输出节省工时、人效提升、异常闭环、应用健康度和业务指标联动效果。"),
    ]
    return "".join(f'<div class="step"><h3>{escape(title)}</h3><p>{escape(body)}</p></div>' for title, body in steps)


def action_priority_rows(payload: dict[str, Any], top_apps: list[dict[str, Any]]) -> list[dict[str, str]]:
    raw_actions = value(payload, "recommended_actions", "action_priorities", "service_suggestions")
    rows: list[dict[str, str]] = []
    if isinstance(raw_actions, list):
        for item in raw_actions[:5]:
            if isinstance(item, dict):
                priority = display(value(item, "priority"), "P1")
                action = display(value(item, "action", "action_name", "recommendation"), "待补充")
                reason = display(value(item, "reason", "expected_output", "summary"), "基于已提供服务建议")
            else:
                priority, action, reason = "P1", display(item), "基于已提供服务建议"
            rows.append({"priority": priority, "action": action, "reason": reason})
    top_name = str(top_apps[0]["name"]) if top_apps else "TOP 应用"
    defaults = [
        {"priority": "P0", "action": "TOP 应用稳定性治理", "reason": f"保护 {top_name} 等核心流程已经产生的运行价值"},
        {"priority": "P0", "action": "核心业务链路闭环", "reason": "把高运行应用从单点执行升级为可追踪、可复盘的业务闭环"},
        {"priority": "P1", "action": "业务数据看板", "reason": "将自动化输出沉淀为经营复盘、异常提醒和管理视图"},
        {"priority": "P1", "action": "相邻场景复制", "reason": "选择同类高频流程扩展，提升自动化覆盖面"},
        {"priority": "P2", "action": "应用资产治理机制", "reason": "让应用可分层、可维护、可复盘、可持续增长"},
    ]
    existing = {row["action"] for row in rows}
    for item in defaults:
        if len(rows) >= 5:
            break
        if item["action"] not in existing:
            rows.append(item)
    return rows


def action_table(rows: list[dict[str, str]]) -> str:
    body = "".join(
        f'<tr><td><span class="tag {priority_class(row["priority"])}">{row["priority"]}</span></td><td>{row["action"]}</td><td>{row["reason"]}</td></tr>'
        for row in rows
    )
    return f"<table><thead><tr><th>优先级</th><th>行动建议</th><th>依据</th></tr></thead><tbody>{body}</tbody></table>"


def priority_class(priority: str) -> str:
    if priority.upper().startswith("P0"):
        return "orange"
    if priority.upper().startswith("P1"):
        return "green"
    return "cyan"


def strip_terminal_punctuation(text: str) -> str:
    return text.rstrip("。.!！?？；;")


def safe_filename(value_text: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "-", value_text, flags=re.UNICODE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .-_")
    return cleaned or "automation-value-report"


if __name__ == "__main__":
    main()
