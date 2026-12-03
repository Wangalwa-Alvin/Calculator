# Comrade Calculator

A budgeting, grocery and meal-planning web app for university students in Kenya (KES). Built with Flask, SQLAlchemy and SQLite, with a one-line switch to PostgreSQL.

## Features (implemented)
- Accounts with hashed passwords, CSRF protection and per-user data
- Budget: daily/weekly/monthly period, balance, expenses by category, history, warnings at 80% and over budget
- Grocery list with edit/remove, saved frequent items, remaining food budget; "Mark bought" adds to pantry and records a food expense
- Pantry: quantities, low-stock and expiry flags, deducted when you cook
- Meals: cost per meal, missing ingredients, ranking by availability and price, steps, prep time, cheaper alternatives, daily plan
- Dashboard: balance, spending, food budget left, today's meals, shopping needs, warnings, days the balance will last

## Run locally
```
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000, sign up and keep "sample data" ticked. Run tests with `python -m pytest`.

## Put it online (GitHub + Render)
GitHub Pages only hosts static files, so it cannot run this Flask app. Use GitHub for the code and Render for the live site:
1. Create a GitHub repository and upload every file in this folder (keep the folder structure).
2. On render.com choose **New > Blueprint**, connect the repository and apply. `render.yaml` creates the web service and a PostgreSQL database and sets `SECRET_KEY` and `DATABASE_URL` for you.
3. Wait for the build. Your live link looks like `https://comrade-calculator.onrender.com`.
Free Render databases expire after a while and free web services sleep when idle. Upgrade the plan for real use.

## Structure
```
app.py        app factory and config      routes.py    pages and form handlers
models.py     database tables             services.py  pure calculations (tested)
seed.py       sample Kenyan data          templates/ static/ tests/
```

## Database
User 1-* Transaction, GroceryItem, SavedItem, PantryItem, Meal, MealPlan.
Meal 1-* MealIngredient. MealPlan *-1 Meal. All rows carry `user_id`; amounts have CHECK constraints.

## Roadmap: TODO(Vin) (perfective maintenance)
- models.py: multiple budget periods and custom financial cycles (e.g. HELB dates)
- services.py: unit conversion (g/kg, ml/l, tbsp) in `missing_ingredients`
- services.py: predictive grocery expenditure in `runway_days`
- services.py: nutrition-aware meal recommendation in `suggest_meals`
- routes.py: ingredient substitution when cooking (`meal_cook`)
- routes.py: price comparison across vendors (`grocery_buy`)
- routes.py: password reset by email and login rate limiting
