# ---------------------------------------------------------------- status effect behaviour
"""Status effect ids and their instant / periodic effects (PocketMine-parity subset)."""

SPEED = 1
SLOWNESS = 2
HASTE = 3
MINING_FATIGUE = 4
STRENGTH = 5
INSTANT_HEALTH = 6
INSTANT_DAMAGE = 7
JUMP_BOOST = 8
NAUSEA = 9
REGENERATION = 10
RESISTANCE = 11
FIRE_RESISTANCE = 12
WATER_BREATHING = 13
INVISIBILITY = 14
BLINDNESS = 15
NIGHT_VISION = 16
HUNGER = 17
WEAKNESS = 18
POISON = 19
WITHER = 20
HEALTH_BOOST = 21
ABSORPTION = 22
SATURATION = 23
LEVITATION = 24
FATAL_POISON = 25
CONDUIT_POWER = 26
SLOW_FALLING = 27
BAD_OMEN = 28
VILLAGE_HERO = 29
DARKNESS = 30

INSTANT = frozenset((INSTANT_HEALTH, INSTANT_DAMAGE))


def on_add(session, effect_id, amplifier):
    """One-shot effect logic applied when the effect is granted."""
    if effect_id == INSTANT_HEALTH:
        session.heal(4.0 * (amplifier + 1))
    elif effect_id == INSTANT_DAMAGE:
        session.damage(6.0 * (amplifier + 1), cause="magic")
    elif effect_id == ABSORPTION:
        session.absorption = min(16.0, 4.0 * (amplifier + 1))
        session.sync_attributes()
    elif effect_id == HEALTH_BOOST:
        session.set_max_health(20.0 + 4.0 * (amplifier + 1))


def on_remove(session, effect_id):
    if effect_id == ABSORPTION:
        session.absorption = 0.0
        session.sync_attributes()
    elif effect_id == HEALTH_BOOST:
        session.set_max_health(20.0)


def tick(session, effect_id, amplifier):
    """Applied about once per second (20 ticks) while the effect is active."""
    if effect_id == REGENERATION:
        if session.health < session.max_health:
            session.heal(1.0)
    elif effect_id == POISON:
        if session.health > 1.0:  # poison never kills
            session.damage(1.0, cause="magic")
    elif effect_id == WITHER or effect_id == FATAL_POISON:
        session.damage(1.0, cause="magic")
    elif effect_id == HUNGER:
        session.add_exhaustion(0.005 * (amplifier + 1))
    elif effect_id == SATURATION:
        session.add_food(1.0 * (amplifier + 1))
        session.add_saturation(2.0 * (amplifier + 1))


def break_speed_multiplier(session):
    """Haste speeds mining up, Mining Fatigue slows it down (PocketMine rates)."""
    mult = 1.0
    haste = session.get_effect(HASTE)
    if haste is not None:
        mult *= 1.0 + 0.2 * (haste["amp"] + 1)
    fatigue = session.get_effect(MINING_FATIGUE)
    if fatigue is not None:
        mult *= 0.3 ** (fatigue["amp"] + 1)
    return mult


def prevents_fire(session):
    return session.get_effect(FIRE_RESISTANCE) is not None


def prevents_drowning(session):
    return session.get_effect(WATER_BREATHING) is not None