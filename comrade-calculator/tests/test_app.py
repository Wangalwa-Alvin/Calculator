import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from datetime import date, timedelta
from types import SimpleNamespace as NS
import pytest
import services as s
from app import create_app
from models import User, Transaction, PantryItem, Meal


def test_budget_status():
    assert s.budget_status(0, 0) == "unset"
    assert s.budget_status(50, 100) == "ok"
    assert s.budget_status(80, 100) == "warning"
    assert s.budget_status(101, 100) == "over"


def test_grocery_and_meal_cost():
    assert s.grocery_total([NS(price=150), NS(price=20.5)]) == 170.5
    assert s.meal_cost([NS(quantity=0.5, unit_cost=80), NS(quantity=1, unit_cost=20)]) == 60.0


def test_missing_ingredients():
    ings = [NS(name="Unga", quantity=0.5), NS(name="Onion", quantity=2)]
    assert s.missing_ingredients(ings, {"unga": 1, "onion": 1}) == [("Onion", 1)]


def test_period_start_and_runway():
    thursday = date(2026, 12, 3)
    assert s.period_start("weekly", thursday) == date(2026, 11, 30)
    assert s.period_start("monthly", thursday) == date(2026, 12, 1)
    assert s.runway_days(1000, [NS(amount=700, date=thursday)], thursday) == 10.0
    assert s.runway_days(1000, [], thursday) is None


def test_low_and_expiring():
    today = date.today()
    assert s.is_low(NS(quantity=1, low_threshold=1))
    assert s.is_expiring(NS(expiry=today + timedelta(days=2)), today)
    assert not s.is_expiring(NS(expiry=None), today)


@pytest.fixture
def client():
    app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False,
                      "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.test_client() as c:
        c.post("/register", data={"username": "vin", "password": "password123", "sample": "1"})
        yield c, app


def test_expense_updates_balance(client):
    c, app = client
    c.post("/budget/expense", data={"amount": "200", "category": "food"})
    with app.app_context():
        assert User.query.filter_by(username="vin").first().balance == 5800
        assert Transaction.query.count() == 1
    c.post("/budget/expense", data={"amount": "-5", "category": "food"})
    with app.app_context():
        assert Transaction.query.count() == 1  # invalid amount rejected


def test_cooking_deducts_pantry(client):
    c, app = client
    with app.app_context():
        meal_id = Meal.query.filter_by(name="Uji").first().id
    c.post(f"/meals/{meal_id}/cook")
    with app.app_context():
        assert round(PantryItem.query.filter_by(name="Unga").first().quantity, 2) == 1.9


def test_pages_load_and_require_login(client):
    c, _ = client
    for path in ["/", "/budget", "/groceries", "/pantry", "/meals"]:
        assert c.get(path).status_code == 200
    c.post("/logout")
    assert c.get("/budget").status_code == 302
