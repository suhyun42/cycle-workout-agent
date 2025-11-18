import json
import csv
from pathlib import Path
from datetime import date, datetime, timedelta
from typing import List, Dict, Tuple, Optional

# --- Paths ---

CONFIG_PATH = Path("config.json")
SCHEDULE_PATH = Path("equinox_schedule.csv")

# --- Constants ---

WEEKDAYS = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


# --- Loaders ---

def load_config() -> dict:
    """
    Load settings from config.json (cycle length, phases, home workouts, food, etc.).
    """
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"config.json not found at {CONFIG_PATH}")
    with CONFIG_PATH.open() as f:
        return json.load(f)


def load_schedule(csv_path: str | Path = SCHEDULE_PATH) -> Dict[str, List[dict]]:
    """
    Load Equinox schedule from a CSV with columns:

        day,start_time,end_time,class_name,instructor

    Returns a dict keyed by weekday name, e.g.:

        {
          "Monday": [ {start_time, end_time, class_name, instructor}, ... ],
          "Tuesday": [...],
          ...
        }
    """
    csv_path = Path(csv_path)
    if not csv_path.exists():
        raise FileNotFoundError(f"Schedule CSV not found at {csv_path}")

    classes_by_day: Dict[str, List[dict]] = {d: [] for d in WEEKDAYS}

    with csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            raw_day = (row.get("day") or "").strip()
            if not raw_day:
                continue

            # Normalize simple variations like "monday" → "Monday"
            day_name = raw_day.capitalize()
            if day_name not in classes_by_day:
                continue

            classes_by_day[day_name].append(
                {
                    "start_time": (row.get("start_time") or "").strip(),
                    "end_time": (row.get("end_time") or "").strip(),
                    "class_name": (row.get("class_name") or "").strip(),
                    "instructor": (row.get("instructor") or "").strip(),
                }
            )

    return classes_by_day


# --- Date / cycle helpers ---

def _to_date(d):
    if isinstance(d, date) and not isinstance(d, datetime):
        return d
    if isinstance(d, datetime):
        return d.date()
    if isinstance(d, str):
        return date.fromisoformat(d)
    raise TypeError(f"Cannot convert {d!r} to date")


def get_cycle_day_for_date(
    d: date, last_period_start: date, cycle_length: int
) -> int:
    """
    Return the cycle day (1..cycle_length) for a given calendar date.
    """
    d = _to_date(d)
    last_period_start = _to_date(last_period_start)
    delta_days = (d - last_period_start).days
    return (delta_days % cycle_length) + 1


def _get_phase_for_cycle_day(cycle_day: int, config: dict) -> Tuple[str, str]:
    """
    Map a cycle day (1..N) to a phase name and recommended intensity,
    based on config["cycle"]["phases"].
    """
    cycle_cfg = config.get("cycle", {})
    phases = cycle_cfg.get("phases", [])

    for ph in phases:
        start = ph.get("start_day")
        end = ph.get("end_day")
        if start is None or end is None:
            continue
        if start <= cycle_day <= end:
            intensity = ph.get("default_intensity", ph.get("intensity", "medium"))
            name = ph.get("name", "Unknown")
            return name, intensity

    return "Unknown", "medium"


def get_cycle_phase_for_date(d, last_period_start, config: dict) -> dict:
    """
    Given a date and last period start, return:
        {
          "date": date object,
          "cycle_day": int,
          "phase": str,
          "recommended_intensity": str,
        }
    """
    d = _to_date(d)
    last_period_start = _to_date(last_period_start)
    cycle_len = config.get("cycle", {}).get("length_days", 28)

    cycle_day = get_cycle_day_for_date(d, last_period_start, cycle_len)
    phase_name, rec_intensity = _get_phase_for_cycle_day(cycle_day, config)

    return {
        "date": d,
        "cycle_day": cycle_day,
        "phase": phase_name,
        "recommended_intensity": rec_intensity,
    }


def format_menstrual_phase(
    cycle_day: Optional[int], phase: Optional[str]
) -> str:
    """
    Turn (phase, cycle_day) into a friendly display string.

    - No literal 'Unknown'
    - Use 'Day X' instead of 'D'
    """
    if cycle_day is None or phase is None:
        return "Cycle day not logged yet – track your cycle for more tailored support 💗"

    if phase == "Unknown":
        return f"Cycle support (Day {cycle_day})"

    return f"{phase} (Day {cycle_day})"


# --- Workout helpers ---

def choose_home_workout(target_intensity: str, config: dict) -> str:
    """
    Pick a home/travel workout string from config["home_workouts"].
    Used only on travel days.
    """
    home = config.get("home_workouts", {})
    target_intensity = (target_intensity or "medium").strip().lower()

    options = home.get(target_intensity, [])
    if options:
        return options[0]

    for fallback in ("medium", "low", "high"):
        opts = home.get(fallback, [])
        if opts:
            return opts[0]

    return "20–30 min easy walk + light mobility. 🚶‍♀️🧘‍♀️"


def get_food_emphasis(
    cycle_day: Optional[int],
    phase_name: Optional[str],
    workout_class: Optional[dict],
) -> Tuple[str, str]:
    """
    Return:
      - food emphasis for the day (friendly text with emojis)
      - food emphasis reason (why your body benefits from this today)
    """
    emphasis = "Balanced plate with protein, complex carbs, and colorful veggies 🥦🍚"
    reason = "This supports steady energy and recovery for any workout."

    if cycle_day is None or phase_name is None:
        emphasis = "Focus on whole foods, fiber, and protein throughout the day 🥗"
        reason = (
            "Once your cycle is logged, this plan can be tailored more precisely "
            "to your hormones and Equinox workouts."
        )
        return emphasis, reason

    phase = (phase_name or "").strip().lower()

    if "menstrual" in phase:
        emphasis = "Iron-rich foods + vitamin C: lentils, spinach, red meat, citrus 🍊"
        reason = (
            "Your body may be lower on iron this week due to bleeding and training. "
            "Iron and vitamin C together support oxygen transport, energy, and reduced fatigue."
        )
    elif "follicular" in phase:
        emphasis = "Complex carbs + lean protein: oats, quinoa, eggs, salmon 🍚🥚"
        reason = (
            "In your follicular phase, your body often tolerates higher-intensity workouts well. "
            "Carbs help refill glycogen while protein supports muscle repair."
        )
    elif "luteal" in phase:
        emphasis = "Magnesium- and B-vitamin-rich foods: leafy greens, nuts, seeds, whole grains 🌾"
        reason = (
            "In the luteal phase, you may notice more bloating or mood shifts. These foods support "
            "cramp reduction, mood, and more stable blood sugar."
        )

    if workout_class:
        name = (workout_class.get("class_name") or "").lower()
        if "ride" in name or "cycle" in name or "metcon" in name:
            emphasis += " Include an extra serving of slow-digesting carbs for your ride 🚴‍♀️"
            reason += " Because your class is more conditioning-focused, carbs support sustained output."

        if "strength" in name or "sculpt" in name or "barre" in name:
            emphasis += " Prioritize 20–30g protein within ~2 hours post-class 💪"
            reason += " Strength-focused classes benefit from timely protein to support muscle repair."

    return emphasis, reason


def find_class_for_date(
    d: date, classes_by_day: Dict[str, List[dict]]
) -> Optional[dict]:
    """
    Pick an Equinox class for a given calendar date.

    Rules:
    - Use only classes that belong to THIS weekday.
    - Prefer 05:45–07:00.
    - If none, fall back to any morning class (< 12:00).
    - If still none, choose the earliest class for that day.
    """
    d = _to_date(d)
    weekday_name = d.strftime("%A")

    todays_classes = classes_by_day.get(weekday_name, [])
    if not todays_classes:
        return None

    def parse_time_to_minutes(t: str) -> int:
        try:
            h, m = t.split(":")
            return int(h) * 60 + int(m)
        except Exception:
            return 9999

    WINDOW_START = 5 * 60 + 45   # 05:45
    WINDOW_END = 7 * 60          # 07:00

    def in_primary_window(c: dict) -> bool:
        mins = parse_time_to_minutes(c.get("start_time", "99:99"))
        return WINDOW_START <= mins <= WINDOW_END

    primary = [c for c in todays_classes if in_primary_window(c)]

    if not primary:
        primary = [
            c for c in todays_classes
            if parse_time_to_minutes(c.get("start_time", "99:99")) < 12 * 60
        ]

    if not primary:
        primary = todays_classes[:]

    primary.sort(key=lambda c: parse_time_to_minutes(c.get("start_time", "99:99")))
    return primary[0] if primary else None


# --- Main planner ---

def build_week_plan(
    start_date,
    num_days: int,
    last_period_start,
    config: dict,
    classes_by_day: Dict[str, List[dict]],
    travel_dates=None,
) -> List[dict]:
    """
    Build a list of daily plan dicts for num_days starting at start_date.

    Each entry includes:
      - date                     -> "MM/DD" (no year)
      - weekday                  -> "Monday", "Tuesday", ...
      - menstrual_phase          -> formatted text, e.g. "Follicular (Day 6)"
      - cycle_day                -> integer
      - recommended_intensity    -> e.g. "low", "medium", "high"
      - location                 -> "Equinox Union Street" or "Travel / Home"
      - workout                  -> formatted class text or home workout text
      - food emphasis for the day
      - food emphasis reason
      - is_travel                -> bool
    """
    start_date = _to_date(start_date)
    last_period_start = _to_date(last_period_start)
    travel_set = {_to_date(d) for d in (travel_dates or [])}

    plan: List[dict] = []

    for offset in range(num_days):
        day_date = start_date + timedelta(days=offset)
        weekday_label = day_date.strftime("%A")
        date_str = day_date.strftime("%m/%d")

        cycle_info = get_cycle_phase_for_date(day_date, last_period_start, config)
        phase = cycle_info["phase"]
        intensity = cycle_info["recommended_intensity"]
        cycle_day = cycle_info["cycle_day"]

        is_travel = day_date in travel_set
        klass = None

        if is_travel:
            location = "Travel / Home"
            workout_text = choose_home_workout(intensity, config)
        else:
            klass = find_class_for_date(day_date, classes_by_day)
            if klass:
                location = "Equinox Union Street"
                workout_text = (
                    f'{klass["class_name"]} with {klass["instructor"]} '
                    f'({klass["start_time"]}-{klass["end_time"]})'
                )
            else:
                location = "Equinox Union Street"
                workout_text = (
                    "Self-guided 45–60 min workout at Equinox "
                    "(mix of strength + light cardio). 💪🧘‍♀️"
                )

        food_emphasis, food_reason = get_food_emphasis(
            cycle_day=cycle_day,
            phase_name=phase,
            workout_class=klass,
        )

        plan.append(
            {
                "date": date_str,
                "weekday": weekday_label,
                "menstrual_phase": format_menstrual_phase(cycle_day, phase),
                "cycle_day": cycle_day,
                "recommended_intensity": intensity,
                "location": location,
                "workout": workout_text,
                "food emphasis for the day": food_emphasis,
                "food emphasis reason": food_reason,
                "is_travel": is_travel,
            }
        )

    return plan


# --- Simple sanity check when run directly ---

if __name__ == "__main__":
    print("=== Cycle Workout Agent sanity check ===")
    cfg = load_config()
    classes_by_day = load_schedule(SCHEDULE_PATH)

    cycle_len = cfg.get("cycle", {}).get("length_days", "n/a")
    print("Config loaded. Cycle length:", cycle_len)

    total_classes = sum(len(v) for v in classes_by_day.values())
    print("Loaded", total_classes, "Equinox class rows from equinox_schedule.csv")

    for day_name in WEEKDAYS:
        if classes_by_day[day_name]:
            sample = classes_by_day[day_name][0]
            print(
                f"{day_name}: {sample['class_name']} "
                f"{sample['start_time']}-{sample['end_time']} ({sample['instructor']})"
            )

    today = date.today()
    last_period_start = today - timedelta(days=6)
    demo_plan = build_week_plan(
        start_date=today,
        num_days=7,
        last_period_start=last_period_start,
        config=cfg,
        classes_by_day=classes_by_day,
        travel_dates=[],
    )

    print("\nSample day plan:")
    if demo_plan:
        from pprint import pprint

        pprint(demo_plan[0])
