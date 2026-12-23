from src.database import fetch_order, record_refund_decision
from src.rag import PolicyRetriever

MAX_AUTO_REFUND_USD = 100.0


def _evaluate_policy(order: dict) -> tuple[bool, str]:
    """Internal helper to enforce refund policy rules in strict Python code."""
    if order["status"] == "refunded":
        return False, "Order has already been refunded."

    if order["status"] == "delayed" and order["days_since_order"] > 3:
        return True, "Order is delayed by more than 3 days."

    if order["status"] == "delivered" and order["days_since_order"] <= 14:
        return True, "Delivered within the 14-day return window."

    return (
        False,
        f"Order status is '{order['status']}' ({order['days_since_order']} days since order), "
        "which does not qualify for an automatic refund.",
    )


def get_order_status(order_id: str) -> dict:
    """Look up order details and current status by order ID.

    Args:
        order_id: The order identifier, for example 'ORD-4821'.
    """
    print(f"  [TOOL CALLED] get_order_status(order_id='{order_id}')")
    order = fetch_order(order_id)
    if not order:
        return {"found": False, "error": f"Order {order_id} was not found."}
    return {"found": True, **order}


def check_refund_eligibility(order_id: str) -> dict:
    """Check if an order is eligible for a refund based on company policy.

    Args:
        order_id: The order identifier, for example 'ORD-4821'.
    """
    print(f"  [TOOL CALLED] check_refund_eligibility(order_id='{order_id}')")
    order = fetch_order(order_id)
    if not order:
        return {"eligible": False, "reason": f"Order {order_id} was not found."}

    eligible, reason = _evaluate_policy(order)
    result = {"eligible": eligible, "reason": reason}
    if eligible:
        result["refund_amount_usd"] = order["amount_usd"]
        result["requires_human_approval"] = order["amount_usd"] > MAX_AUTO_REFUND_USD
    return result


def process_refund(order_id: str, reason: str) -> dict:
    """Process a refund for an eligible order and write an audit log entry.

    Automatically approves refunds up to $100. Refunds over $100 are escalated
    for human manager approval.

    Args:
        order_id: The order identifier, for example 'ORD-4821'.
        reason: Brief explanation for issuing the refund.
    """
    print(f"  [TOOL CALLED] process_refund(order_id='{order_id}', reason='{reason}')")
    normalized_id = order_id.upper()
    order = fetch_order(normalized_id)

    if not order:
        rejection_reason = f"Order {order_id} was not found."
        record_refund_decision(
            order_id=normalized_id,
            decision="rejected",
            reason=rejection_reason,
        )
        return {"status": "rejected", "reason": rejection_reason}

    # Guardrail 1 & 2: Idempotency + Zero-Trust policy re-check
    eligible, policy_reason = _evaluate_policy(order)
    if not eligible:
        record_refund_decision(
            order_id=normalized_id,
            decision="rejected",
            amount_usd=order["amount_usd"],
            reason=policy_reason,
        )
        return {"status": "rejected", "reason": policy_reason}

    # Guardrail 3: Human-in-the-Loop for high-value orders
    if order["amount_usd"] > MAX_AUTO_REFUND_USD:
        escalation_reason = (
            f"Refund amount (${order['amount_usd']}) exceeds the "
            f"${MAX_AUTO_REFUND_USD} auto-approval limit. Escalated to a human manager."
        )
        record_refund_decision(
            order_id=normalized_id,
            decision="pending_human_approval",
            amount_usd=order["amount_usd"],
            reason=escalation_reason,
        )
        return {
            "status": "pending_human_approval",
            "order_id": normalized_id,
            "amount_usd": order["amount_usd"],
            "reason": escalation_reason,
        }

    # Execute refund in PostgreSQL (atomic update + audit log)
    record_refund_decision(
        order_id=normalized_id,
        decision="refunded",
        amount_usd=order["amount_usd"],
        reason=reason,
        mark_as_refunded=True,
    )
    return {
        "status": "refunded",
        "refund_id": f"REF-{normalized_id}",
        "order_id": normalized_id,
        "amount_usd": order["amount_usd"],
        "reason": reason,
    }


_policy_retriever: PolicyRetriever | None = None


def search_company_policy(query: str) -> dict:
    """Search the company's official customer policy document.

    Use this tool for questions about opened boxes, hygiene rules, damaged items,
    warranty coverage, refund timelines, international shipping costs, or non-returnable items.

    Args:
        query: A clear search query describing the customer's policy question.
    """
    global _policy_retriever
    print(f"  [TOOL CALLED] search_company_policy(query='{query}')")

    if _policy_retriever is None:
        _policy_retriever = PolicyRetriever()

    matches = _policy_retriever.search(query, top_k=2)
    return {
        "query": query,
        "matched_sections": [m["content"] for m in matches],
    }