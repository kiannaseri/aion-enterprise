"""Safe tool selection and deterministic answer rendering for the local AION agent."""
from __future__ import annotations

from typing import Any

from app.ai.provider import AIProvider
from app.tools.registry import list_tools


def normalize_question(question: str) -> str:
    return " ".join(
        question.strip().lower().replace("ي", "ی").replace("ك", "ک")
        .replace("\u200c", " ").split()
    )


def deterministic_tool_name(question: str) -> str | None:
    q = normalize_question(question)
    if any(term in q for term in ("ضایعات", "پرت", "scrap", "waste")):
        return "scrap_by_product"
    if any(term in q for term in ("موجودی", "انبار", "inventory", "stock")):
        return "inventory_snapshot"
    if any(term in q for term in ("محصول پرفروش", "پرفروش ترین محصول", "پرفروش‌ترین محصول",
                                  "top product", "best product")):
        return "top_product"
    if any(term in q for term in ("منطقه", "ناحیه", "region")):
        return "region_performance"
    if any(term in q for term in ("روند", "روزانه", "trend", "daily")):
        return "daily_trend"
    if any(term in q for term in ("فروش", "درآمد", "revenue", "sales", "تولید", "production")):
        return "sales_summary"
    return None


def choose_tool(question: str, provider: AIProvider) -> tuple[str | None, str]:
    """Let local AI choose only from the fixed registry; fall back to deterministic routing."""
    catalog = list_tools()
    allowed = {item["name"] for item in catalog}
    if provider.name == "ollama-local":
        try:
            candidate = provider.select_tool(question, catalog)
        except Exception:
            candidate = None
        if isinstance(candidate, str) and candidate in allowed:
            return candidate, "ollama-tool-selection"
        fallback = deterministic_tool_name(question)
        return fallback, "deterministic-fallback"
    return deterministic_tool_name(question), "deterministic"


def render_answer(tool_name: str, data: Any) -> str | None:
    """Render a concise answer using only values returned by deterministic SQL."""
    if data is None or data == []:
        return None
    if tool_name == "sales_summary":
        return (
            f"فروش کل {int(data['revenue_irr']):,} ریال و تعداد فروش "
            f"{int(data['units_sold']):,} واحد است. تولید {int(data['production_units']):,} "
            f"واحد و نرخ ضایعات {float(data['scrap_rate_percent']):.2f}٪ است."
        )
    if tool_name == "top_product":
        return f"پرفروش‌ترین محصول {data['product']} با {int(data['units_sold']):,} واحد است."
    if tool_name == "region_performance":
        leader = data[0]
        return (
            f"منطقه {leader['region']} با درآمد {int(leader['revenue_irr']):,} ریال "
            f"و {int(leader['units_sold']):,} واحد فروش پیشتاز است."
        )
    if tool_name == "scrap_by_product":
        leader = max(data, key=lambda row: row["scrap_rate_percent"])
        return (
            f"بالاترین نرخ ضایعات مربوط به {leader['product']} با "
            f"{float(leader['scrap_rate_percent']):.2f}٪ است."
        )
    if tool_name == "inventory_snapshot":
        total = sum(int(row["inventory_units"]) for row in data)
        return f"موجودی ثبت‌شده در پایان بازه {total:,} واحد است."
    if tool_name == "daily_trend":
        revenue = sum(int(row["revenue_irr"]) for row in data)
        units = sum(int(row["units_sold"]) for row in data)
        return f"در {len(data)} روز، فروش {revenue:,} ریال و تعداد فروش {units:,} واحد بوده است."
    return None
