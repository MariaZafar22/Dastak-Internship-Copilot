"""Fictional sample data so the app can be explored immediately."""
from datetime import timedelta


def seed_demo(db, today):
    samples = [
        ("Northwind AI", "ML Intern", today + timedelta(days=5), "Applied"),
        ("Orbit Analytics", "Backend Intern", today + timedelta(days=2), "Planned"),
        ("Bluepeak Labs", "Data Science Intern", today + timedelta(days=12), "Planned"),
        ("Lumen Health AI", "NLP Intern", today + timedelta(days=20), "Interview"),
        ("Cedar Systems", "Python Developer Intern", today - timedelta(days=3), "Rejected"),
    ]
    added = 0
    for company, role, deadline, status in samples:
        try:
            db.add(company, role, deadline.isoformat(), status)
            added += 1
        except ValueError:
            pass
    return added
