"""Local tools for the customer-support demo. All records are fictional."""
from __future__ import annotations

import json
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


def _load_orders() -> dict:
    with (DATA_DIR / "orders.json").open("r", encoding="utf-8") as file:
        return json.load(file)


def _load_faq() -> list[dict]:
    with (DATA_DIR / "faq.json").open("r", encoding="utf-8") as file:
        return json.load(file)


def order_lookup_key(order_id: str) -> str:
    """Use the same fixture key for tool calls and evaluation checks."""
    return (order_id or "").strip().upper().replace(" ", "-")


def lookup_order(order_id: str) -> dict:
    """Return a minimal safe view of a demo order."""
    order_id = order_lookup_key(order_id)
    try:
        orders = _load_orders()
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        orders = None
    if not isinstance(orders, dict):
        return {
            "ok": False,
            "code": "order_data_unavailable",
            "error": "Demo order data is unavailable. Contact support to verify the order.",
        }
    if order_id not in orders:
        return {"ok": False, "error": "Order not found in fictional demo data."}
    order = orders[order_id]
    status = order.get("status") if isinstance(order, dict) else None
    if not isinstance(status, str) or not status.strip():
        return {
            "ok": False,
            "code": "invalid_order_status",
            "error": "Order status is missing or invalid. Contact support to verify the order.",
        }
    estimate = order.get("estimated_delivery")
    estimate = estimate.strip() if isinstance(estimate, str) else None
    return {
        "ok": True,
        "order_id": order_id,
        "status": status.strip(),
        "estimated_delivery": estimate or None,
        "days_since_delivery": order.get("days_since_delivery"),
    }


def check_refund_eligibility(order_id: str) -> dict:
    """Check demo return-window eligibility; this never issues a refund."""
    order = lookup_order(order_id)
    if not order["ok"]:
        return order
    days = order.get("days_since_delivery")
    if order["status"].lower() != "delivered":
        return {
            "ok": True,
            "order_id": order["order_id"],
            "eligible": False,
            "reason": "The demo order must be delivered before its return window can be checked.",
            "policy_days": 30,
        }
    if type(days) is not int or days < 0:
        return {
            "ok": False,
            "code": "invalid_delivery_age",
            "error": "Delivery age is missing or invalid. Contact support to verify eligibility.",
        }
    eligible = days <= 30
    reason = (
        f"Delivered {days} days ago, within the 30-day demo return window."
        if eligible else
        f"Delivered {days} days ago, outside the 30-day demo return window."
    )
    return {"ok": True, "order_id": order["order_id"], "eligible": eligible, "reason": reason, "days_since_delivery": days, "policy_days": 30}


def normalise_words(text: str) -> str:
    """Prepare text for intent and FAQ matching, never for parsing identifiers."""
    text = re.sub(r"[\u0640\u064b-\u065f\u0670]", "", text.casefold())
    return " ".join(re.findall(r"\w+", text))


def _valid_faq_item(item: object) -> bool:
    if not isinstance(item, dict):
        return False
    keywords = item.get("keywords")
    if not isinstance(keywords, list) or not keywords:
        return False
    fields = [item.get("topic"), item.get("answer"), *keywords]
    fields.extend(item[key] for key in ("topic_ar", "answer_ar") if key in item)
    return all(isinstance(value, str) and value.strip() for value in fields)


def search_faq(question: str) -> dict:
    """Prefer a unique multi-word phrase over a generic single keyword."""
    q = f" {normalise_words(question or '')} "
    best_item = None
    best_score = (0, 0)
    try:
        items = _load_faq()
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        items = None
    # Skipping broken entries could change which policy wins a close match.
    if not isinstance(items, list) or not all(_valid_faq_item(item) for item in items):
        return {
            "ok": False,
            "code": "faq_data_unavailable",
            "answer": None,
            "answer_ar": None,
            "error": "The demo FAQ is unavailable.",
        }
    for item in items:
        phrases = {normalise_words(keyword) for keyword in item["keywords"]}
        hits = [phrase for phrase in phrases if phrase and f" {phrase} " in q]
        if not hits:
            continue
        score = (max(len(hit.split()) for hit in hits), len(hits))
        if score == best_score:
            best_item = None
        elif score > best_score:
            best_item, best_score = item, score
    if best_item is None:
        return {"ok": False, "answer": None, "answer_ar": None, "error": "No matching FAQ found in demo data."}
    return {
        "ok": True,
        "topic": best_item["topic"],
        "topic_ar": best_item.get("topic_ar", best_item["topic"]),
        "answer": best_item["answer"],
        "answer_ar": best_item.get("answer_ar", best_item["answer"]),
    }
