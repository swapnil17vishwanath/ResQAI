from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

IncidentType = Literal["Flood", "Fire", "Earthquake"]


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)


class Registration(Credentials):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=12, max_length=128)


class NewUser(Credentials):
    role: Literal["citizen", "operator", "medical", "admin"]


class IncidentInput(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=10, max_length=4000)
    location: str = Field(min_length=2, max_length=160)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    reported_category: IncidentType | None = None
    people: int = Field(default=0, ge=0, le=1_000_000)
    injuries: int = Field(default=0, ge=0, le=1_000_000)
    location_risk: int = Field(default=0, ge=0, le=5)
    weather: int = Field(default=0, ge=0, le=5)
    damage: int = Field(default=0, ge=0, le=5)


class StatusInput(BaseModel):
    status: Literal["Reported", "Responding", "Resolved"]


class AllocateInput(BaseModel):
    team_id: int


class TeamUpdate(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    status: Literal["Available", "Assigned", "Offline"]


class SimulationInput(BaseModel):
    category: IncidentType
    count: int = Field(default=1, ge=1, le=10)
