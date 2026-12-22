MAX_AUTO_REFUND_USD = 100.0

MOCK_ORDERS = {
    "ORD-4821": {
        "item": "Wireless Headphones",
        "amount_usd": 89.99,
        "status": "delayed",
        "days_since_order": 5,
    },
    "ORD-1024": {
        "item": "Mechanical Keyboard",
        "amount_usd": 120.00,
        "status": "delivered",
        "days_since_order": 20,
    },
    "ORD-7730": {
        "item": "USB-C Hub",
        "amount_usd": 35.00,
        "status": "in_transit",
        "days_since_order": 2,
    },
    "ORD-5500": {
        "item": "27-inch Gaming Monitor",
        "amount_usd": 450.00,
        "status": "delayed",
        "days_since_order": 6,
    },
}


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
    order = MOCK_ORDERS.get(order_id.upper())
    if not order:
        return {"found": False, "error": f"Order {order_id} was not found."}
    return {"found": True, "order_id": order_id.upper(), **order}


def check_refund_eligibility(order_id: str) -> dict:
    """Check if an order is eligible for a refund based on company policy.

    Args:
        order_id: The order identifier, for example 'ORD-4821'.
    """
    print(f"  [TOOL CALLED] check_refund_eligibility(order_id='{order_id}')")
    order = MOCK_ORDERS.get(order_id.upper())
    if not order:
        return {"eligible": False, "reason": f"Order {order_id} was not found."}

    eligible, reason = _evaluate_policy(order)
    result = {"eligible": eligible, "reason": reason}
    if eligible:
        result["refund_amount_usd"] = order["amount_usd"]
        result["requires_human_approval"] = order["amount_usd"] > MAX_AUTO_REFUND_USD
    return result


def process_refund(order_id: str, reason: str) -> dict:
    """Process a refund for an eligible order.

    Automatically approves refunds up to $100. Refunds over $100 are escalated
    for human manager approval.

    Args:
        order_id: The order identifier, for example 'ORD-4821'.
        reason: Brief explanation for issuing the refund.
    """
    print(f"  [TOOL CALLED] process_refund(order_id='{order_id}', reason='{reason}')")
    normalized_id = order_id.upper()
    order = MOCK_ORDERS.get(normalized_id)

    if not order:
        return {"status": "rejected", "reason": f"Order {order_id} was not found."}

    # Guardrail 1 & 2: Idempotency + Zero-Trust policy re-check
    eligible, policy_reason = _evaluate_policy(order)
    if not eligible:
        return {"status": "rejected", "reason": policy_reason}

    # Guardrail 3: Human-in-the-Loop for high-value orders
    if order["amount_usd"] > MAX_AUTO_REFUND_USD:
        return {
            "status": "pending_human_approval",
            "order_id": normalized_id,
            "amount_usd": order["amount_usd"],
            "reason": (
                f"Refund amount (${order['amount_usd']}) exceeds the "
                f"${MAX_AUTO_REFUND_USD} auto-approval limit. Escalated to a human manager."
            ),
        }

    # Execute refund (updates state so it cannot be refunded twice)
    order["status"] = "refunded"
    return {
        "status": "refunded",
        "refund_id": f"REF-{normalized_id}",
        "order_id": normalized_id,
        "amount_usd": order["amount_usd"],
        "reason": reason,
    }