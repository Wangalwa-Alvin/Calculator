import datetime as dt
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import func
from models import (db, User, Transaction, GroceryItem, SavedItem, PantryItem,
                    Meal, MealPlan, create_meal)
import services as s
from seed import seed_demo

bp = Blueprint("main", __name__)
CATEGORIES = ["food", "transport", "utilities", "entertainment", "miscellaneous"]
PERIODS = {"daily": "day", "weekly": "week", "monthly": "month"}
SLOTS = ["breakfast", "lunch", "dinner"]


@bp.app_template_filter("kes")
def kes(value):
    return f"KES {value:,.0f}"


# ---------- helpers ----------
def my(model):
    return model.query.filter_by(user_id=current_user.id)


def owned(model, item_id):
    return my(model).filter_by(id=item_id).first_or_404()


def num(field):
    """Non-negative float from the form, or None if missing/invalid."""
    try:
        value = float(request.form.get(field, "").strip())
    except ValueError:
        return None
    return value if value >= 0 else None


def parse_day(text):
    try:
        return dt.date.fromisoformat(text) if text else dt.date.today()
    except ValueError:
        return dt.date.today()


def stock():
    return {p.name.lower(): p.quantity for p in my(PantryItem)}


def period_stats():
    today = dt.date.today()
    start = s.period_start(current_user.budget_period, today)
    in_period = [t for t in my(Transaction) if t.date >= start]
    spent = sum(t.amount for t in in_period)
    food = sum(t.amount for t in in_period if t.category == "food")
    return {"today": today, "txs": in_period, "spent": spent,
            "food_left": current_user.food_budget - food}


def add_expense(amount, category, note, day):
    db.session.add(Transaction(user_id=current_user.id, amount=amount, category=category, note=note, date=day))
    current_user.balance -= amount


def back(endpoint):
    return redirect(url_for(endpoint))


# ---------- auth ----------
@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        if len(username) < 3 or len(password) < 8:
            flash("Username needs 3+ characters and password 8+.", "error")
        elif User.query.filter_by(username=username).first():
            flash("That username is taken.", "error")
        else:
            user = User(username=username)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            if request.form.get("sample"):
                seed_demo(user)
            login_user(user)
            return back("main.dashboard")
    return render_template("auth.html", mode="register")


@bp.route("/login", methods=["GET", "POST"])
def login():
    # TODO(Vin): Add password reset by email and login rate limiting.
    if request.method == "POST":
        user = User.query.filter_by(username=request.form.get("username", "").strip().lower()).first()
        if user and user.check_password(request.form.get("password", "")):
            login_user(user)
            return back("main.dashboard")
        flash("Wrong username or password.", "error")
    return render_template("auth.html", mode="login")


@bp.post("/logout")
def logout():
    logout_user()
    return back("main.login")


# ---------- dashboard ----------
@bp.route("/")
@login_required
def dashboard():
    u, st = current_user, period_stats()
    today = st["today"]
    status = s.budget_status(st["spent"], u.budget_amount)
    all_tx = my(Transaction).all()
    pantry = my(PantryItem).all()
    low = [p for p in pantry if s.is_low(p)]
    expiring = [p for p in pantry if s.is_expiring(p, today)]
    todo = my(GroceryItem).filter_by(bought=False).all()
    plan = {m.slot: m.meal for m in my(MealPlan).filter_by(day=today)}
    warnings = []
    if status == "over":
        warnings.append("You have gone over your budget for this period.")
    elif status == "warning":
        warnings.append("You have used over 80% of your budget.")
    if u.balance < 0:
        warnings.append("Your balance is below zero. Update it in Budget.")
    if low:
        warnings.append("Running low: " + ", ".join(p.name for p in low))
    if expiring:
        warnings.append("Use soon: " + ", ".join(p.name for p in expiring))
    return render_template(
        "dashboard.html", st=st, status=status, warnings=warnings, low=low, expiring=expiring,
        pantry_count=len(pantry), todo=todo, todo_total=s.grocery_total(todo), plan=plan, slots=SLOTS,
        period_name=PERIODS[u.budget_period], total_spent=sum(t.amount for t in all_tx),
        runway=s.runway_days(u.balance, all_tx, today),
        pct=min(100, round(st["spent"] / u.budget_amount * 100)) if u.budget_amount else 0,
        top=next(iter(s.spending_by_category(st["txs"]).items()), None))


# ---------- budget ----------
@bp.route("/budget")
@login_required
def budget():
    st = period_stats()
    txs = my(Transaction).order_by(Transaction.date.desc(), Transaction.id.desc()).all()
    trend = s.daily_totals(txs, st["today"])
    return render_template("budget.html", st=st, txs=txs, categories=CATEGORIES, periods=PERIODS,
                           by_cat=s.spending_by_category(st["txs"]), trend=trend,
                           peak=max(v for _, v in trend) or 1,
                           status=s.budget_status(st["spent"], current_user.budget_amount))


@bp.post("/budget/settings")
@login_required
def budget_settings():
    period, amount, balance, food = request.form.get("period"), num("budget_amount"), num("balance"), num("food_budget")
    if period not in PERIODS or None in (amount, balance, food):
        flash("Enter valid numbers (zero or more).", "error")
    else:
        current_user.budget_period, current_user.budget_amount = period, amount
        current_user.balance, current_user.food_budget = balance, food
        db.session.commit()
        flash("Budget saved.")
    return back("main.budget")


@bp.post("/budget/expense")
@login_required
def expense_add():
    amount, category = num("amount"), request.form.get("category")
    if not amount or category not in CATEGORIES:
        flash("Enter an amount above zero and pick a category.", "error")
    else:
        add_expense(amount, category, request.form.get("note", "").strip()[:120], parse_day(request.form.get("date")))
        db.session.commit()
    return back("main.budget")


@bp.post("/budget/expense/<int:item_id>/delete")
@login_required
def expense_delete(item_id):
    tx = owned(Transaction, item_id)
    current_user.balance += tx.amount  # refund the balance
    db.session.delete(tx)
    db.session.commit()
    return back("main.budget")


# ---------- groceries ----------
@bp.route("/groceries")
@login_required
def groceries():
    items = my(GroceryItem).order_by(GroceryItem.bought, GroceryItem.id).all()
    total = s.grocery_total([i for i in items if not i.bought])
    return render_template("groceries.html", items=items, saved=my(SavedItem).all(), total=total,
                           left=period_stats()["food_left"] - total)


@bp.post("/groceries/add")
@login_required
def grocery_add():
    name, qty, price = request.form.get("name", "").strip(), num("quantity"), num("price")
    unit = request.form.get("unit", "").strip() or "pcs"
    if not name or not qty or price is None:
        flash("Add a name, a quantity above zero and a price.", "error")
    else:
        db.session.add(GroceryItem(user_id=current_user.id, name=name, quantity=qty, unit=unit, price=price))
        if request.form.get("save") and not my(SavedItem).filter(func.lower(SavedItem.name) == name.lower()).first():
            db.session.add(SavedItem(user_id=current_user.id, name=name, unit=unit, unit_price=price / qty))
        db.session.commit()
    return back("main.groceries")


@bp.post("/groceries/quick/<int:item_id>")
@login_required
def grocery_quick(item_id):
    saved, qty = owned(SavedItem, item_id), num("quantity") or 1
    db.session.add(GroceryItem(user_id=current_user.id, name=saved.name, quantity=qty, unit=saved.unit,
                               price=round(saved.unit_price * qty, 2)))
    db.session.commit()
    return back("main.groceries")


@bp.post("/groceries/<int:item_id>/edit")
@login_required
def grocery_edit(item_id):
    item, qty, price = owned(GroceryItem, item_id), num("quantity"), num("price")
    name = request.form.get("name", "").strip()
    if not name or not qty or price is None:
        flash("Name, quantity and price must be valid.", "error")
    else:
        item.name, item.quantity, item.price = name, qty, price
        item.unit = request.form.get("unit", "").strip() or "pcs"
        db.session.commit()
    return back("main.groceries")


@bp.post("/groceries/<int:item_id>/delete")
@login_required
def grocery_delete(item_id):
    db.session.delete(owned(GroceryItem, item_id))
    db.session.commit()
    return back("main.groceries")


@bp.post("/groceries/<int:item_id>/buy")
@login_required
def grocery_buy(item_id):
    # TODO(Vin): Implement automated price comparison across grocery vendors before an item is marked as bought.
    item = owned(GroceryItem, item_id)
    if not item.bought:
        item.bought = True
        existing = my(PantryItem).filter(func.lower(PantryItem.name) == item.name.lower()).first()
        if existing:
            existing.quantity += item.quantity
        else:
            db.session.add(PantryItem(user_id=current_user.id, name=item.name, quantity=item.quantity, unit=item.unit))
        add_expense(item.price, "food", f"Groceries: {item.name}", dt.date.today()) if item.price > 0 else None
        db.session.commit()
        flash(f"{item.name} bought and added to your pantry.")
    return back("main.groceries")


# ---------- pantry ----------
@bp.route("/pantry")
@login_required
def pantry():
    items = my(PantryItem).order_by(PantryItem.name).all()
    today = dt.date.today()
    return render_template("pantry.html", items=items, today=today,
                           low={i.id for i in items if s.is_low(i)},
                           expiring={i.id for i in items if s.is_expiring(i, today)})


@bp.post("/pantry/add")
@login_required
def pantry_add():
    name, qty, low = request.form.get("name", "").strip(), num("quantity"), num("low_threshold") or 0
    expiry_text = request.form.get("expiry", "")
    try:
        expiry = dt.date.fromisoformat(expiry_text) if expiry_text else None
    except ValueError:
        expiry = None
    if not name or qty is None:
        flash("Add an ingredient name and quantity.", "error")
    else:
        db.session.add(PantryItem(user_id=current_user.id, name=name, quantity=qty, low_threshold=low, expiry=expiry,
                                  unit=request.form.get("unit", "").strip() or "pcs"))
        db.session.commit()
    return back("main.pantry")


@bp.post("/pantry/<int:item_id>/update")
@login_required
def pantry_update(item_id):
    item, qty = owned(PantryItem, item_id), num("quantity")
    if qty is None:
        flash("Quantity must be zero or more.", "error")
    else:
        item.quantity = qty
        db.session.commit()
    return back("main.pantry")


@bp.post("/pantry/<int:item_id>/delete")
@login_required
def pantry_delete(item_id):
    db.session.delete(owned(PantryItem, item_id))
    db.session.commit()
    return back("main.pantry")


# ---------- meals ----------
def parse_ingredients(text):
    """Lines of 'name, quantity, unit, cost per unit' -> list of tuples."""
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != 4 or not parts[0]:
            raise ValueError(f"Ingredient line needs 4 parts: {line}")
        qty, cost = float(parts[1]), float(parts[3])
        if qty <= 0 or cost < 0:
            raise ValueError(f"Check the numbers on: {line}")
        rows.append((parts[0], qty, parts[2] or "pcs", cost))
    if not rows:
        raise ValueError("Add at least one ingredient.")
    return rows


@bp.route("/meals")
@login_required
def meals():
    st = period_stats()
    ranked = s.suggest_meals(my(Meal).all(), stock(), st["food_left"])
    plan = {m.slot: m for m in my(MealPlan).filter_by(day=st["today"])}
    return render_template("meals.html", ranked=ranked, slots=SLOTS, plan=plan, food_left=st["food_left"])


@bp.post("/meals/add")
@login_required
def meal_add():
    name, slot = request.form.get("name", "").strip(), request.form.get("slot")
    try:
        ings = parse_ingredients(request.form.get("ingredients", ""))
        minutes = int(request.form.get("prep_minutes") or 20)
        if not name or slot not in SLOTS or minutes < 0:
            raise ValueError("Give the meal a name and a meal time.")
    except ValueError as err:
        flash(str(err), "error")
        return back("main.meals")
    create_meal(current_user.id, name, slot, minutes, request.form.get("instructions", ""),
                request.form.get("alternatives", ""), ings)
    db.session.commit()
    return back("main.meals")


@bp.post("/meals/<int:item_id>/delete")
@login_required
def meal_delete(item_id):
    meal = owned(Meal, item_id)
    MealPlan.query.filter_by(meal_id=meal.id).delete()
    db.session.delete(meal)
    db.session.commit()
    return back("main.meals")


@bp.post("/meals/<int:item_id>/plan")
@login_required
def meal_plan(item_id):
    meal = owned(Meal, item_id)
    today = dt.date.today()
    MealPlan.query.filter_by(user_id=current_user.id, day=today, slot=meal.slot).delete()
    db.session.add(MealPlan(user_id=current_user.id, meal_id=meal.id, day=today, slot=meal.slot))
    db.session.commit()
    flash(f"{meal.name} planned for today's {meal.slot}.")
    return back("main.meals")


@bp.post("/meals/<int:item_id>/cook")
@login_required
def meal_cook(item_id):
    # TODO(Vin): Improve ingredient substitution recommendations by letting a cook use a listed alternative when an item is missing.
    meal = owned(Meal, item_id)
    missing = s.missing_ingredients(meal.ingredients, stock())
    if missing:
        flash("Cannot cook yet. Missing: " + ", ".join(f"{n} ({q})" for n, q in missing), "error")
    else:
        by_name = {p.name.lower(): p for p in my(PantryItem)}
        for ing in meal.ingredients:
            by_name[ing.name.lower()].quantity = round(by_name[ing.name.lower()].quantity - ing.quantity, 3)
        db.session.commit()
        flash(f"Cooked {meal.name}. Ingredients deducted from your pantry.")
    return back("main.meals")
