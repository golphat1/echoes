"""One day in the life of a colony. Pure functions only.

Each day, in this order:
  1. Water: surplus fills storage (up to capacity); a deficit is drawn from
     storage; whatever storage cannot cover is a SHORTFALL.
  2. Food: crops (food_production) grow only if there was no water shortfall.
     The colony then eats FOOD_PER_DAY. Food cannot go below 0; if it would,
     the colony is HUNGRY. The day the stock reaches 0 is a turning point.
  3. River: river_health moves by river_health_drift, kept within 0-100.
  4. Water security streak: days in a row with supply >= demand.
  5. Stage: Shelter -> Village after 3 secure days with working crops and
     storage. Village -> Shelter on any day with a water shortfall or hunger.
  6. Day + 1.

Turning points (cisterns running dry, food running out, the river crossing a
threshold, a stage gained or lost) are returned so the Witness can remember them.

Numbers are Stage 0 starting values, to be tuned in playtests.
"""
from dataclasses import dataclass, field, replace

FOOD_PER_DAY = 10
VILLAGE_SECURE_DAYS = 3
RIVER_THRESHOLDS = (80, 50, 30)
RIVER_MIN, RIVER_MAX = 0, 100

# Which structures push the river each way (used to link river memories to a cause).
RIVER_HARMING = ("pump_house",)
RIVER_HEALING = ("filter_bed",)


@dataclass(frozen=True)
class ColonyDay:
    """The colony values the simulation reads and writes."""

    day: int
    stage: str
    water_supply: int
    water_demand: int
    water_storage: int        # capacity, from Cisterns
    water_stored: int         # water actually held
    food_stock: int
    food_production: int
    river_health: int
    river_health_drift: int
    water_secure_days: int


@dataclass(frozen=True)
class TurningPoint:
    seed_type: str
    category: str
    title: str
    summary: str
    # Structure types that caused it, and how the link should read.
    cause_structure_types: tuple[str, ...] = ()
    link_type: str = "caused"


@dataclass(frozen=True)
class DayResult:
    state: ColonyDay
    water_shortfall: int
    food_grown: int
    hungry: bool
    turning_points: list[TurningPoint] = field(default_factory=list)


def simulate_day(s: ColonyDay) -> DayResult:
    points: list[TurningPoint] = []
    d = s.day

    # --- 1. water ---
    net = s.water_supply - s.water_demand
    stored = s.water_stored
    shortfall = 0
    if net >= 0:
        stored = min(s.water_storage, stored + net)
    else:
        draw = min(stored, -net)
        stored -= draw
        shortfall = -net - draw

    if s.water_stored > 0 and stored == 0 and shortfall > 0:
        points.append(TurningPoint(
            "storage_ran_dry", "environmental", "The cisterns ran dry",
            f"On day {d}, the colony's stored water ran out. It was still {shortfall} short that day.",
        ))

    # --- 2. food ---
    grown = s.food_production if shortfall == 0 else 0
    food = s.food_stock + grown - FOOD_PER_DAY
    hungry = food < 0
    food = max(0, food)

    # The turning point is the day the last stored food is eaten (stock reaches 0),
    # whether or not the colony also went hungry that same day.
    if s.food_stock > 0 and food == 0:
        reason = " Without water, the crops had failed." if s.food_production and shortfall else ""
        hunger = " Some went hungry that day." if hungry else ""
        points.append(TurningPoint(
            "food_ran_out", "environmental", "The food ran out",
            f"On day {d}, the colony ate its last stored food.{hunger}{reason}",
        ))

    # --- 3. river ---
    river = max(RIVER_MIN, min(RIVER_MAX, s.river_health + s.river_health_drift))
    points.extend(_river_points(s.river_health, river, d))

    # --- 4. water security streak ---
    secure_days = s.water_secure_days + 1 if net >= 0 else 0

    # --- 5. stage ---
    stage = s.stage
    if stage == "shelter" and secure_days >= VILLAGE_SECURE_DAYS and grown > 0 and s.water_storage > 0:
        stage = "village"
        points.append(TurningPoint(
            "stage_gained", "historical", "The colony became a Village",
            f"On day {d}, after {secure_days} days of secure water, working crops and stored water, "
            f"the shelter grew into a village.",
        ))
    elif stage == "village" and (shortfall > 0 or hungry):
        stage = "shelter"
        cause = "water ran short" if shortfall > 0 else "food ran out"
        points.append(TurningPoint(
            "stage_lost", "historical", "The colony fell back to Shelter",
            f"On day {d}, the {cause} and the village could no longer sustain itself.",
        ))

    new_state = replace(
        s,
        day=d + 1,
        stage=stage,
        water_stored=stored,
        food_stock=food,
        river_health=river,
        water_secure_days=secure_days,
    )
    return DayResult(new_state, shortfall, grown, hungry, points)


def _river_points(before: int, after: int, day: int) -> list[TurningPoint]:
    points = []
    for t in RIVER_THRESHOLDS:
        if before >= t > after:
            points.append(TurningPoint(
                "river_declined", "environmental", f"The river fell below {t}",
                f"On day {day}, river health dropped from {before} to {after}.",
                cause_structure_types=RIVER_HARMING, link_type="worsened",
            ))
        elif before < t <= after:
            points.append(TurningPoint(
                "river_recovered", "environmental", f"The river recovered to {t}",
                f"On day {day}, river health rose from {before} to {after}.",
                cause_structure_types=RIVER_HEALING, link_type="caused",
            ))
    return points
