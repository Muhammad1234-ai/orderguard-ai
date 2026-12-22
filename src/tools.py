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
}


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

    Policy rules:
    - Delayed orders (more than 3 days since order) are eligible for a full refund.
    - Delivered orders are eligible only within 14 days of purchase.
    - Orders currently in transit within 3 days are not yet eligible.

    Args:
        order_id: The order identifier, for example 'ORD-4821'.
    """
    print(f"  [TOOL CALLED] check_refund_eligibility(order_id='{order_id}')")
    order = MOCK_ORDERS.get(order_id.upper())
    if not order:
        return {"eligible": False, "reason": f"Order {order_id} was not found."}

    if order["status"] == "delayed" and order["days_since_order"] > 3:
        return {
            "eligible": True,
            "refund_amount_usd": order["amount_usd"],
            "reason": "Order is delayed by more than 3 days.",
        }

    if order["status"] == "delivered" and order["days_since_order"] <= 14:
        return {
            "eligible": True,
            "refund_amount_usd": order["amount_usd"],
            "reason": "Delivered within the 14-day return window.",
        }

    return {
        "eligible": False,
        "reason": f"Order status is '{order['status']}' ({order['days_since_order']} days since order), which does not qualify for an automatic refund.",
    }