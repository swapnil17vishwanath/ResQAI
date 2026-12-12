import os
import random
from datetime import timedelta

from sqlalchemy import select

from .auth import PASSWORDS
from .db import Incident, Team, User, now

TEAM_KINDS = ("Rescue Team", "Fire Truck", "Ambulance", "Medical Team")
SCENARIOS = {
    "Flood": ("River flooding", "River overflow reported around low-lying roads.", "Boat Club Road"),
    "Fire": ("Warehouse fire", "Fire and smoke reported from an industrial warehouse.", "Shivajinagar"),
    "Earthquake": ("Earthquake damage", "A tremor and collapsed walls were reported.", "Erandwane"),
}


def sample_incident(category, reporter_id, index=0):
    title, description, location = SCENARIOS[category]
    return Incident(
        reporter_id=reporter_id, title=title, description=description, location=location,
        latitude=18.5204 + random.uniform(-0.04, 0.04), longitude=73.8567 + random.uniform(-0.06, 0.06),
        people=random.randint(20, 110), injuries=random.randint(1, 24),
        location_risk=random.randint(1, 5), weather=random.randint(1, 5), damage=random.randint(1, 5),
        simulated=True, created_at=now() - timedelta(hours=index),
    )


def bootstrap(db, demo, run_analysis):
    email = "operator@resqai.local" if demo else os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").casefold()
    password = "ResQAI-demo-2026" if demo else os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")
    if not email or not password or db.scalar(select(User.id).where(User.email == email)) is not None:
        return
    if len(password) < 12:
        raise RuntimeError("BOOTSTRAP_ADMIN_PASSWORD must contain at least 12 characters.")
    user = User(email=email, password_hash=PASSWORDS.hash(password), role="admin")
    db.add(user)
    db.flush()
    if demo:
        for index, kind in enumerate(TEAM_KINDS * 2):
            db.add(Team(name=f"{kind} {index + 1:02}", kind=kind, latitude=18.50 + index * 0.007,
                        longitude=73.83 + (index % 3) * 0.025))
        for index, category in enumerate(("Flood", "Fire", "Earthquake", "Flood", "Fire", "Earthquake")):
            incident = sample_incident(category, user.id, index * 19)
            impact = ((95, 20, 5), (68, 10, 4), (38, 6, 2), (22, 2, 1), (56, 12, 4), (10, 0, 1))[index]
            incident.people, incident.injuries, incident.location_risk = impact
            incident.weather = incident.damage = incident.location_risk
            db.add(incident)
            db.flush()
            run_analysis(db, incident)
    db.commit()
