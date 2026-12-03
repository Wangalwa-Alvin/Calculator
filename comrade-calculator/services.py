"""Pure business logic (no database access) so it can be tested and reused."""
from datetime import timedelta


def period_start(period, today):
    if period == "daily":
        return today
    if period == "weekly":
        return today - timedelta(days=today.weekday())
    return today.replace(day=1)


def budget_status(spent, budget):
    if budget <= 0:
        return "unset"
    if spent > budget:
        return "over"
    return "warning" if spent / budget >= 0.8 else "ok"


def grocery_total(items):
    return round(sum(i.price for i in items), 2)


def meal_cost(ingredients):
    return round(sum(i.quantity * i.unit_cost for i in ingredients), 2)


def missing_ingredients(ingredients, stock):
    """stock maps lowercase ingredient name -> quantity on hand."""
    # TODO(Vin): Convert between units (g/kg, ml/l, tbsp) before comparing quantities; today units are assumed to match.
    missing = []
    for ing in ingredients:
        have = stock.get(ing.name.lower(), 0)
        if have < ing.quantity:
            missing.append((ing.name, round(ing.quantity - have, 3)))
    return missing


def is_low(item):
    return item.quantity <= item.low_threshold


def is_expiring(item, today, days=3):
    return item.expiry is not None and item.expiry <= today + timedelta(days=days)


def spending_by_category(transactions):
    totals = {}
    for t in transactions:
        totals[t.category] = totals.get(t.category, 0) + t.amount
    return dict(sorted(totals.items(), key=lambda kv: -kv[1]))


def daily_totals(transactions, today, days=7):
    out = []
    for n in range(days - 1, -1, -1):
        d = today - timedelta(days=n)
        out.append((d, round(sum(t.amount for t in transactions if t.date == d), 2)))
    return out


def runway_days(balance, transactions, today, days=7):
    """Estimated days the balance lasts, from average daily spend over the last `days`."""
    # TODO(Vin): Introduce predictive grocery expenditure analysis (weighted averages, weekday patterns) to replace this flat average.
    recent = sum(t.amount for t in transactions if today - timedelta(days=days - 1) <= t.date <= today)
    if recent <= 0:
        return None
    return round(balance / (recent / days), 1)


def suggest_meals(meals, stock, food_left):
    """Rank meals: fewest missing ingredients first, then cheapest."""
    # TODO(Vin): Implement advanced meal recommendation based on nutritional requirements and variety across the week.
    ranked = []
    for m in meals:
        cost = meal_cost(m.ingredients)
        ranked.append({"meal": m, "cost": cost,
                       "missing": missing_ingredients(m.ingredients, stock),
                       "affordable": cost <= food_left})
    return sorted(ranked, key=lambda r: (len(r["missing"]), r["cost"]))
