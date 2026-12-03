import datetime as dt
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    balance = db.Column(db.Float, default=0, nullable=False)
    # TODO(Vin): Add support for multiple budget periods and custom financial cycles (e.g. HELB disbursement dates) by moving these budget fields into their own Budget table.
    budget_period = db.Column(db.String(10), default="weekly", nullable=False)
    budget_amount = db.Column(db.Float, default=0, nullable=False)
    food_budget = db.Column(db.Float, default=0, nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Transaction(db.Model):
    __table_args__ = (db.CheckConstraint("amount > 0"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    category = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    note = db.Column(db.String(120), default="")
    date = db.Column(db.Date, default=dt.date.today, nullable=False)


class GroceryItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    name = db.Column(db.String(60), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(15), default="pcs", nullable=False)
    price = db.Column(db.Float, nullable=False)  # total price for the quantity
    bought = db.Column(db.Boolean, default=False, nullable=False)


class SavedItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    name = db.Column(db.String(60), nullable=False)
    unit = db.Column(db.String(15), default="pcs", nullable=False)
    unit_price = db.Column(db.Float, nullable=False)


class PantryItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    name = db.Column(db.String(60), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(15), default="pcs", nullable=False)
    low_threshold = db.Column(db.Float, default=0, nullable=False)
    expiry = db.Column(db.Date, nullable=True)


class Meal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    slot = db.Column(db.String(10), default="lunch", nullable=False)
    prep_minutes = db.Column(db.Integer, default=20, nullable=False)
    instructions = db.Column(db.Text, default="")  # one step per line
    alternatives = db.Column(db.Text, default="")  # cheaper swaps, free text
    ingredients = db.relationship("MealIngredient", cascade="all, delete-orphan")


class MealIngredient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meal_id = db.Column(db.Integer, db.ForeignKey("meal.id"), nullable=False, index=True)
    name = db.Column(db.String(60), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(15), default="pcs", nullable=False)
    unit_cost = db.Column(db.Float, nullable=False)  # KES per one unit


class MealPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    meal_id = db.Column(db.Integer, db.ForeignKey("meal.id"), nullable=False)
    day = db.Column(db.Date, nullable=False)
    slot = db.Column(db.String(10), nullable=False)
    meal = db.relationship("Meal")


def create_meal(user_id, name, slot, minutes, steps, alternatives, ingredients):
    """ingredients: list of (name, quantity, unit, unit_cost)."""
    meal = Meal(user_id=user_id, name=name, slot=slot, prep_minutes=minutes,
                instructions=steps, alternatives=alternatives)
    meal.ingredients = [MealIngredient(name=n, quantity=q, unit=u, unit_cost=c)
                        for n, q, u, c in ingredients]
    db.session.add(meal)
    return meal
