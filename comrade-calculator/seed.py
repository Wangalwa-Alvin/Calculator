import datetime as dt
from models import db, SavedItem, PantryItem, GroceryItem, create_meal

# Prices are typical Kenyan supermarket/market estimates; users can edit all of them.
PANTRY = [("Unga", 2, "kg", 0.5, None), ("Sukuma wiki", 3, "bunch", 1, 2), ("Onion", 4, "pcs", 2, None),
          ("Tomato", 3, "pcs", 2, 4), ("Cooking oil", 10, "tbsp", 3, None), ("Rice", 1, "kg", 0.5, None),
          ("Eggs", 6, "pcs", 2, 3), ("Beans", 0.5, "kg", 0.5, None), ("Sugar", 0.2, "kg", 0.1, None)]
SAVED = [("Unga", "kg", 80), ("Rice", "kg", 180), ("Beans", "kg", 200), ("Eggs", "pcs", 15),
         ("Sukuma wiki", "bunch", 20), ("Tomato", "pcs", 15), ("Onion", "pcs", 15)]
MEALS = [
    ("Ugali & sukuma", "dinner", 25, "Boil 2 cups of water\nAdd unga slowly while stirring until firm\nFry onion and tomato in oil\nAdd chopped sukuma and cook 5 minutes",
     "Skip tomato to save money", [("Unga", 0.5, "kg", 80), ("Sukuma wiki", 1, "bunch", 20), ("Onion", 1, "pcs", 15), ("Tomato", 1, "pcs", 15), ("Cooking oil", 1, "tbsp", 5)]),
    ("Githeri", "lunch", 45, "Boil soaked beans until soft\nAdd maize\nFry onion and tomato, add to pot\nSimmer 15 minutes",
     "Use less oil", [("Beans", 0.25, "kg", 200), ("Onion", 1, "pcs", 15), ("Tomato", 1, "pcs", 15), ("Cooking oil", 1, "tbsp", 5)]),
    ("Rice & eggs", "lunch", 20, "Boil rice until tender\nFry onion and tomato\nScramble in the eggs",
     "Use one egg instead of two", [("Rice", 0.3, "kg", 180), ("Eggs", 2, "pcs", 15), ("Onion", 1, "pcs", 15), ("Tomato", 1, "pcs", 15), ("Cooking oil", 1, "tbsp", 5)]),
    ("Uji", "breakfast", 10, "Mix unga with cold water\nPour into boiling water, stir 5 minutes\nAdd sugar", "Skip sugar",
     [("Unga", 0.1, "kg", 80), ("Sugar", 0.02, "kg", 200)]),
]


def seed_demo(user):
    user.balance, user.budget_period, user.budget_amount, user.food_budget = 6000, "weekly", 1500, 1000
    today = dt.date.today()
    for name, q, unit, low, days in PANTRY:
        db.session.add(PantryItem(user_id=user.id, name=name, quantity=q, unit=unit, low_threshold=low,
                                  expiry=today + dt.timedelta(days=days) if days else None))
    for name, unit, price in SAVED:
        db.session.add(SavedItem(user_id=user.id, name=name, unit=unit, unit_price=price))
    db.session.add(GroceryItem(user_id=user.id, name="Beans", quantity=1, unit="kg", price=200))
    for name, slot, mins, steps, alt, ings in MEALS:
        create_meal(user.id, name, slot, mins, steps, alt, ings)
    db.session.commit()
