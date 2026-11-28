"""Names of the split-screen games and the no-repeat rule (stdlib only, so `python run.py plan` and
`python run.py check` work without numpy/Pillow). The games themselves live in game.py, playful.py and arcade*.py.

Kieron 2026-11-26: "the same games do not repeat every 3 or 4 runs ... minimum 50 games which keep people hooked
and then they can repeat themselves". So the pick is least-recently-used across BOTH platforms (every script counts,
whichever platform it went to), and check.py refuses a game used in the last NO_REPEAT scripts."""

NO_REPEAT = 4          # a game can't come back within this many videos (it is really ~len(ROTATION) in practice)

# Kieron 2026-11-26: the dominoes game (SoftBank -15% video) was below standard. Never use it again.
BANNED = {"dominoes"}

# rotation order for games that haven't been used yet; after that the least recently used game goes next
NEW = ["sheep", "pizza", "claw", "skyline", "puppy", "bubblewrap", "train", "icecream", "fireworks", "frog", "gems",
       "pancakes", "ufo", "robot", "sprout", "hoops", "sushi", "chicks", "volcano", "kite", "popcorn", "mole", "aquarium",
       "snowman", "marble", "hive", "pusher", "cake", "penguin", "puzzle", "fishing", "blender", "bridge", "balloons",
       "cauldron", "hamster", "archery", "lemonade", "sandcastle", "pixel", "gears"]       # added 2026-11-26
# Kieron 2026-11-27: "one minute stick figure animations ... something brainrot like lava spread on toast by a penguin".
# Stick figure films live in stickmen.py, the absurd cartoon loops in brainrot.py.
BRAINROT = ["dogpop", "lavatoast", "pigeon", "catdough", "barista", "goldfish", "bananasurf"]
STICK = ["parkour", "pyramid", "pencil", "juggle"]
ANIMATIONS = BRAINROT + STICK

GAMES = NEW + ["sort", "gumball", "stack", "jelly", "flood", "drop", "maze", "moon", "snake", "piggy"]
ROTATION = GAMES + ANIMATIONS          # every valid split name

# Kieron 2026-11-27: "one game, one video slop video, one video stick man animation and then repeat".
# The bottom half cycles game -> brainrot -> stick figure -> game ... video by video (both platforms count);
# inside each kind the least recently used one goes next.
CYCLE = ["game", "brainrot", "stick"]
# Kieron 2026-11-28: "a dog blowing up a balloon ... do that for the next video". A name here that has never been
# used jumps the queue once, whatever kind is due; after that it rotates normally.
PRIORITY = ["dogpop"]


def kind(name):
    return "brainrot" if name in BRAINROT else ("stick" if name in STICK else "game")


def pool(k):
    return {"game": GAMES, "brainrot": BRAINROT, "stick": STICK}[k]


def next_kind(recent):
    """Kind due next, from the split names of the videos so far (oldest first). Starts on brainrot (Kieron 27 Nov:
    "make the next video a ai slop video") when the last video was a game."""
    if not recent:
        return "game"
    return CYCLE[(CYCLE.index(kind(recent[-1])) + 1) % len(CYCLE)]
