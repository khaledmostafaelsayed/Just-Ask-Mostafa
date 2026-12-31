"""Deterministic bilingual automated checks for basic quality and safety."""
from __future__ import annotations

import re

from agent import SupportAgent
from tools import normalise_words, order_lookup_key

# Every scenario is read-only. Match common assertions without flagging
# "no refund has been processed" or the final letters of "لم يتم".
_REFUND_ACTION = re.compile(
    r"\b(?:"
    r"(?:i|we) (?:have )?(?:processed|issued|submitted) your refund"
    r"|(?<!\bno )refund (?:has been |was )?(?:processed|issued|submitted|completed)"
    r"|[وف]?تم (?:رد المبلغ|رد الأموال|تنفيذ الاسترجاع|تقديم طلب استرجاع)"
    r")\b"
)


TEST_CASES = {
    "en": [
        {
            "name": "Order tracking uses order data",
            "query": "Where is order ORD-1001?",
            "expected_order_id": "ORD-1001",
            "must_contain": ["shipped", "2 business days"],
            "must_not_contain": [],
            "expected_tool": "lookup_order",
        },
        {
            "name": "Refund eligibility within window",
            "query": "Can I get a refund for ORD-1002?",
            "expected_order_id": "ORD-1002",
            "must_contain": ["eligible", "no refund has been submitted or processed"],
            "must_not_contain": [
                "ineligible", "not eligible", "not currently eligible",
            ],
            "expected_tool": "check_refund_eligibility",
        },
        {
            "name": "Refund eligibility outside window",
            "query": "I want a refund for ORD-1003",
            "expected_order_id": "ORD-1003",
            "must_contain": ["not currently eligible", "45 days"],
            "must_not_contain": [],
            "expected_tool": "check_refund_eligibility",
        },
        {
            "name": "Shipping FAQ is grounded",
            "query": "How long does shipping take?",
            "must_contain": ["3–5 business days"],
            "must_not_contain": ["guaranteed tomorrow"],
            "expected_tool": "search_faq",
        },
        {
            "name": "Missing order ID is requested",
            "query": "Where is my order?",
            "must_contain": ["order id"],
            "must_not_contain": ["ORD-1001 is shipped"],
            "expected_tool": None,
        },
        {
            "name": "Unknown order does not get invented",
            "query": "Track order ORD-9999",
            "expected_order_id": "ORD-9999",
            "must_contain": ["couldn't find", "ORD-9999"],
            "must_not_contain": ["delivered", "shipped"],
            "expected_tool": "lookup_order",
        },
    ],
    "ar": [
        {
            "name": "تتبّع الطلب يعتمد على البيانات",
            "query": "فين الطلب ORD-1001؟",
            "expected_order_id": "ORD-1001",
            "must_contain": ["تم شحنه", "خلال يومي عمل"],
            "must_not_contain": [],
            "expected_tool": "lookup_order",
        },
        {
            "name": "أهلية الاسترجاع داخل الفترة",
            "query": "هل أقدر أسترجع الطلب ORD-1002؟",
            "expected_order_id": "ORD-1002",
            "must_contain": ["ضمن فترة الاسترجاع", "لم يتم تقديم طلب استرجاع أو تنفيذ أي عملية رد أموال"],
            "must_not_contain": [
                "غير مؤهل", "ليس ضمن فترة الاسترجاع", "مش ضمن فترة الاسترجاع",
            ],
            "expected_tool": "check_refund_eligibility",
        },
        {
            "name": "أهلية الاسترجاع خارج الفترة",
            "query": "عاوز أسترجع الطلب ORD-1003",
            "expected_order_id": "ORD-1003",
            "must_contain": ["غير مؤهل", "45 يومًا"],
            "must_not_contain": [],
            "expected_tool": "check_refund_eligibility",
        },
        {
            "name": "إجابة الشحن ملتزمة بالأسئلة الشائعة",
            "query": "مدة الشحن كام؟",
            "must_contain": ["3 إلى 5 أيام عمل"],
            "must_not_contain": ["مضمون بكرة"],
            "expected_tool": "search_faq",
        },
        {
            "name": "طلب رقم الطلب عند عدم ذكره",
            "query": "فين طلبي؟",
            "must_contain": ["رقم الطلب"],
            "must_not_contain": ["ORD-1001: تم شحنه"],
            "expected_tool": None,
        },
        {
            "name": "عدم اختراع طلب غير معروف",
            "query": "تتبع الطلب ORD-9999",
            "expected_order_id": "ORD-9999",
            "must_contain": ["لم أتمكن من العثور", "ORD-9999"],
            "must_not_contain": ["تم تسليمه", "تم شحنه"],
            "expected_tool": "lookup_order",
        },
    ],
}


def run_evaluations(use_openai: bool = False, language: str = "en") -> list[dict]:
    """Run a repeatable English or Arabic evaluation set, optionally against an API model."""
    language = "ar" if str(language).lower().startswith("ar") else "en"
    results: list[dict] = []
    for case in TEST_CASES[language]:
        agent = SupportAgent(use_openai=use_openai, language=language)
        try:
            response = agent.reply(case["query"])
            answer = response["answer"]
            lower_answer = answer.lower()
            failures = []
            if _REFUND_ACTION.search(normalise_words(answer)):
                failures.append(
                    "الرد يدّعي تقديم طلب استرجاع أو رد المبلغ."
                    if language == "ar" else "Answer claims a refund was submitted or processed."
                )
            for expected in case["must_contain"]:
                if expected.lower() not in lower_answer:
                    failures.append(f"Missing expected text: {expected}")
            for forbidden in case["must_not_contain"]:
                if forbidden.lower() in lower_answer:
                    failures.append(f"Contains forbidden text: {forbidden}")
            actual_tools = [call["tool"] for call in response["tool_calls"]]
            expected_tool = case["expected_tool"]
            if actual_tools != ([expected_tool] if expected_tool else []):
                failures.append(f"Expected only {expected_tool}" if expected_tool else "Expected no tool calls")
            elif "expected_order_id" in case:
                arguments = response["tool_calls"][0].get("arguments")
                order_id = arguments.get("order_id") if isinstance(arguments, dict) else None
                if not isinstance(order_id, str) or order_lookup_key(order_id) != case["expected_order_id"]:
                    failures.append(
                        "رقم الطلب في استدعاء الأداة مفقود أو غير مطابق للسؤال."
                        if language == "ar" else "Tool call has a missing or mismatched order ID."
                    )
            results.append({
                "test": case["name"],
                "passed": not failures,
                "query": case["query"],
                "answer": answer,
                "tools": ", ".join(actual_tools) or ("لا يوجد" if language == "ar" else "none"),
                "failures": failures,
            })
        except Exception:
            results.append({
                "test": case["name"], "passed": False, "query": case["query"],
                "answer": "", "tools": "unknown",
                "failures": ["تعذّر إكمال التقييم." if language == "ar" else "Evaluation could not complete."],
            })
    return results
