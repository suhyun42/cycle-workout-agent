from datetime import date
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from cycle_workout_agent import (
    load_config,
    load_schedule,
    build_week_plan,
)

# ---------------------------------------------------------
# FastAPI app setup
# ---------------------------------------------------------

app = FastAPI(
    title="Cycle Workout Agent",
    description="Menstrual-cycle-aware Equinox workout + food emphasis planner",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------
# Global state
# ---------------------------------------------------------

CONFIG = None
CLASSES_BY_DAY = None


@app.on_event("startup")
def on_startup():
    global CONFIG, CLASSES_BY_DAY
    try:
        CONFIG = load_config()
    except Exception as e:
        raise RuntimeError(f"Failed to load config.json: {e}") from e

    try:
        CLASSES_BY_DAY = load_schedule()
    except Exception as e:
        raise RuntimeError(f"Failed to load equinox_schedule.csv: {e}") from e


# ---------------------------------------------------------
# Models
# ---------------------------------------------------------

class PlanRequest(BaseModel):
    """
    Request body for building a plan.
    """
    start_date: date = Field(
        ...,
        description="Start date for the plan (YYYY-MM-DD)",
    )
    num_days: int = Field(
        7,
        gt=0,
        le=31,
        description="Number of days to generate (1–31)",
    )
    last_period_start: date = Field(
        ...,
        description="Date your last period started (YYYY-MM-DD)",
    )
    travel_dates: Optional[List[date]] = Field(
        default=None,
        description="List of travel dates (YYYY-MM-DD) for home/travel workouts",
    )


class PlanResponse(BaseModel):
    """
    Response wrapper: a list of day-level plans.
    Each day dictionary is produced by build_week_plan().
    """
    plan: List[dict]


# ---------------------------------------------------------
# Routes
# ---------------------------------------------------------

@app.get("/")
def root():
    return {
        "message": "Cycle Workout Agent API is running ✨",
        "endpoints": {
            "POST /plan": "Build a menstrual-cycle-aware Equinox workout + food-emphasis plan",
        },
    }


@app.post("/plan", response_model=PlanResponse)
def generate_plan(req: PlanRequest):
    """
    Build a day-by-day plan.

    Example of one day in the response:

      {
        "date": "11/18",
        "weekday": "Monday",
        "menstrual_phase": "Follicular (Day 6)",
        "cycle_day": 6,
        "recommended_intensity": "medium",
        "location": "Equinox Union Street",
        "workout": "Beats Ride with Tara (7:00-7:45)",
        "food emphasis for the day": "...",
        "food emphasis reason": "...",
        "is_travel": false
      }
    """
    if CONFIG is None or CLASSES_BY_DAY is None:
        raise HTTPException(
            status_code=500,
            detail="Server not initialized correctly.",
        )

    try:
        plan = build_week_plan(
            start_date=req.start_date,
            num_days=req.num_days,
            last_period_start=req.last_period_start,
            config=CONFIG,
            classes_by_day=CLASSES_BY_DAY,
            travel_dates=req.travel_dates or [],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to build plan: {e}") from e

    return PlanResponse(plan=plan)


@app.post("/reload")
def reload_data():
    """
    Reload config.json and equinox_schedule.csv without restarting the server.
    """
    global CONFIG, CLASSES_BY_DAY
    try:
        CONFIG = load_config()
        CLASSES_BY_DAY = load_schedule()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Reload failed: {e}") from e

    total_classes = sum(len(v) for v in CLASSES_BY_DAY.values())
    return {
        "message": "Config and schedule reloaded ✅",
        "total_classes": total_classes,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
