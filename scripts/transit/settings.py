"""Settings for all maps (see CLAUDE.md for what each decision means).

The settings in PER_MAP differ between maps: main() sets them for each map (posters
scale them). They aren't exported by `from transit.settings import *`, so that no
module keeps the default by mistake: read them as S.NAME, with
`from transit import settings as S`."""
from pyproj import Transformer

PX_PER_M = 0.13          # 130 px per km; the Stuttgart map has roughly 125
MARGIN = 60              # px around the city
STEP = 10                # m between samples of the line
SMOOTH = 30              # m, sigma of the smoothing along the line
TUNNEL_MATCH = 40        # m, how close an OSM track must be
MIN_RUN = 100            # m, shorter tunnel or open sections are absorbed
LABEL_GAPS = (5, 10, 16)  # px from the marker, tried in this order
OTHER_CLEAR = 12         # px, a label closer than this to another station is misleading
OTHER_COST = 15          # px² of overlap that each px too close counts as
FONT = "Ubuntu Sans"
FONT_FILE = "assets/fonts/UbuntuSans[wdth,wght].ttf"
LINE_W, CASING_W = 9, 12
CASING = {"U1": "#5a0006", "U2": "#42243f", "U3": "#5c3000", "U4": "#1d3d26", "U6": "#3b2813"}
SHARED_DIST = 25         # m, lines closer than this count as running together ...
SHARED_MIN = 200         # m, ... if it goes on for at least this long
SHARED_FADE = 250        # m, over which lines return to their own route
PARALLEL_GAP = 10.5      # px between the middles of parallel lines
# Exceptions at single stations, decided by the user.
# Lines that run beside each other there, although further apart than SHARED_DIST:
BESIDE = [("U2", "U4", "Karlsplatz")]
BESIDE_DIST, BESIDE_MIN = 90, 100  # m, used there instead of SHARED_DIST and SHARED_MIN
# (upper line, lower line, station), where the order of the lines is the other way round:
ON_TOP = [("U1", "U2", "Praterstern")]
# Labels that always go to the left of their station on A3; the others make room for them:
LABEL_LEFT = {"Museumsquartier", "Burggasse-Stadthalle"}
# On posters, these names can be left, top left or bottom left of their station:
POSTER_LEFT_SIDE = {"Karlsplatz"}
# On posters, these names go only at these positions (numbers in place_label's list):
POSTER_LABEL_AT = {"Gersthof": (5,)}  # bottom left: on the left (A1), Schöffelg. had to go on the line (colour poster)
# On posters, these U-Bahn names are split like this:
POSTER_BREAKS = {"Museumsquartier": ["Museums-", "quartier"]}
# Trams: one colour for all lines, thinner than the U-Bahn.
TRAM_COLOR, TRAM_CASING = "#C00808", "#5e0404"
TRAM_W, TRAM_CASING_W = 4, 5.5
TRAM_STOP_R, TRAM_END_R = 2.3, 3.6
TRAM_END_SIZE, TRAM_NAME_SIZE, TRAM_NUMBER_SIZE = 13, 11, 12  # px
TRAM_APART = 25          # m, directions further apart than this are drawn separately ...
BB_COLOR, BB_CASING = "#0A295D", "#04122b"  # Badner Bahn, colour from the feed
BB_DASH = 8              # px, length of each stripe where it shares track with trams
CUT = {"BB": "Schönbrunner Allee"}         # last stop drawn; the line then leaves the city
CUT_LABEL = {"BB": "BB nach Baden"}
STOP_ALIAS = {("BB", "Oper"): "Oper/Karlsplatz"}  # the same stop, but with another name
# From the user. Loops on two levels are too close together to tell apart by distance:
# at these ends, these lines turn in the tunnel and all others above ground.
LOOP_TUNNEL = {"Schottentor": {"37", "38", "40", "41", "42"}}
# With one end label per level (hints), these lines' label goes to the nearest free spot left of the
# stop's tram dot, "below" or "above" it, instead of beside the name (user: 43 and 44 below U2, beside
# their loop; that leaves room below the name for the tunnel lines' label in two rows). On A0, the
# tunnel lines' label also goes left of the dot, above it, closer to the stop (user: Landesgerichtsstraße
# moves left to make room); on A1 it stays beside the name (user: "perfect"). (page, stop): {lines: where}
_43, _TUNNEL = frozenset({"43", "44"}), frozenset({"37", "38", "40", "41", "42"})
NUMBERS_LEFT = {("A1", "Schottentor"): {_43: "below"}, ("A0", "Schottentor"): {_43: "below", _TUNNEL: "above"}}
NUMBERS_LEFT_R = 250     # m, how far from the dot it may go
LOOP_CLOSE, LOOP_SIDE = 10, 60  # m: directions this close for this long count as side by side
LOOP_MAX = 1500          # m, how far from an end to look for that
LOOP_STEP, LOOP_SMOOTH = 4, 4  # m, finer than for lines, because loops are small
TRAM_BRANCH_MIN = 150    # m, ... if that goes on for at least this long
BUS_BRANCH_GAP = 60      # m, a bus's other direction that comes this close to the main line for a shorter stretch only crosses it
TRAM_BESIDE_MIN = 300    # m, trams covering a U-Bahn line for this long are moved beside it
TRAM_SHARED_MIN = 100    # m, trams this long within TRAM_APART of each other share one path
# Own tracks (`farben`): every line beside the others, none on top of another.
OWN_W, OWN_CASING_W = 2.9, 4.0  # px; with its outline, a line is 0.39 mm wide on A1 (the user asked for about 0.40)
OWN_EPS = 1.5            # m, lines this close and parallel are on the same path ...
OWN_MIN = 40             # m, ... if that goes on for this long (shorter are crossings)
OWN_KEEP = 2             # lines stay side by side until they're this many line widths apart
OWN_LOOK = 120           # m, how far to look for where a line goes when another one ends
OWN_END = 40             # m, the direction of the shared track at its end is taken over this length
OWN_SMOOTH = 25          # m, sigma for the change of position where lines join or leave
OWN_NEXT_MIN = 60        # m, lines side by side for this long have different colours
OWN_TWICE = 1000         # m, lines that share track and cross twice this close are listed, to check
TRAM_TUNNEL_MATCH = 15   # m, how close an OSM tram tunnel must be
# Buses (A0 poster): all day lines in one blue, thinner than trams (user). The feed gives
# them the Badner Bahn's colour; this blue is Claude's choice, about as far from the
# S-Bahn blue as from the Badner Bahn and U2 (0.20 in OKLab).
BUS_COLOR, BUS_CASING = "#2a52be", "#07153d"
BUS_W, BUS_CASING_W = 2.6, 3.6  # px, like TRAM_W and TRAM_CASING_W
BUS_STOP_R, BUS_END_R = 1.8, 2.8  # px; dots without names (user)
BUS_BESIDE_MIN = 150     # m, buses covering a U-Bahn, S-Bahn or tram line for this long are moved beside it
BUS_STOP_MERGE = 100     # m, both directions' stops of a name share one dot only this close along the line
BUS_BADGE_GAPS = (3, 9)  # px, a badge at a bus end's own dot tries these distances from it
# The full legend's data dates (full_legend); update them with a new feed or OSM download.
LEGEND_STAND = ["Datenstand: Fahrplan der Wiener Linien vom 14. 12. 2026, Linien und Haltestellen wie am Dienstag, 12. 1. 2027;",
                "S-Bahn und Hintergrund: OpenStreetMap vom 1. und 2. 12. 2026"]
BUS_HUB = 100            # m, bus ends this close to a U-Bahn station have their numbers beside its name (user)
# Bus lines that leave the city are cut at its limits, like the S-Bahn: "71A nach Schwechat".
BUS_EXIT = {"26A": "Groß-Enzersdorf", "70A": "Kledering", "71A": "Schwechat"}
BUS_OUTSIDE = 150        # m, stops further out than this are listed, if the line isn't in BUS_EXIT
# Tram/S-Bahn crossings where OSM's levels are wrong, from the user (2026-12-13; they confirmed all
# others): (tram line, S-Bahn line, nearest S-Bahn station) -> "S" or "tram".
TRAM_CROSSING = {
    ("1", "S", "Wien Mitte"): "tram",
    ("2", "S45", "Wien Ottakring"): "S",
    # New feed of 2026-12-14: 25, 26 and 27 pass under S1 between Hoßplatz and Floridsdorf (user, 2026-12-15)
    ("25", "S1", "Wien Floridsdorf"): "S",
    ("26", "S1", "Wien Floridsdorf"): "S",
    ("27", "S1", "Wien Floridsdorf"): "S",
}
# Bus/S-Bahn crossings where OSM doesn't say which is on top (see bus_s_top): (bus line,
# nearest S-Bahn station) -> "S" or "bus", from the user. Not listed: the bus is drawn on top.
BUS_CROSSING = {
    ("12A", "Wien Westbahnhof"): "bus",
    ("42A", "Wien Gersthof"): "bus",
    ("47A", "Wien Penzing"): "S",
    ("47A", "Wien Hütteldorf"): "S",
    ("5B", "Wien Heiligenstadt"): "S",    # 5B and 11A pass under S40 and S45 at the bus station
    ("11A", "Wien Heiligenstadt"): "S",
    ("95A", "Wien Aspern Nord"): "bus",
}
TRAM_NAME_LINES = 3      # this many lines must meet at a stop for it to get a name
SAME_STATION = 300       # m, how close a tram stop must be to a U-Bahn station to use its name
# All tram lines that run on REF_DATE (see extract_line.py), and the Badner Bahn; "all" stands for these.
FINAL_TRAMS = ("1 2 5 6 9 10 11 12 18 25 26 27 30 31 37 38 40 41 42 43 44 46 49 52 60 62 71 D O BB").split()
SHORT_GASSE = False      # posters set this: also shorten gasse to g.
SHORT_PLATZ = False      # schnell sets this and SHORT_GASSE: also platz to pl. and bahnhof to bf. (user)
POSTER_TRAM_SIZES = (19, 17, 16)  # like TRAM_END_SIZE, TRAM_NAME_SIZE and TRAM_NUMBER_SIZE; 17 px is 4.7 pt on A1
ROW_NUMBERS = 4          # labels with more line numbers than this have at least two rows

# Posters: the map is larger than on A3 (zoom: on A1 twice as wide and high), but
# text, lines and dots have the same size in px. Every tram stop gets a name.
# The legend, scale bar and credits are enlarged by frame_scale. On A1, text and lines
# have about the same size on paper as on A3, and so have the legend, scale bar and
# credits (user, 2026-12-16: twice as large, they were "huge"; A3 is balanced). On A0,
# the map is twice as large as on A1, and everything else is 71% of its size on A1
# (user, 2026-12-12: less crowded; tram names 3.3 pt); its legend stays at 2x (user).
# Graz's S-Bahn and trams on A3 (2026-12-19): the city at 1.6x the A3 map's scale fills the page,
# with text about as large on paper as on Vienna's A1 posters.
POSTERS = {"A1": ((841, 594), 2, 1), "A0": ((1189, 841), 4, 2), "A3": ((420, 297), 1.6, 1),
           "A2": ((420, 594), 2.65, 1),  # Graz: portrait, as the city is taller than wide (user, 2026-12-19); tram names 5.7 pt
           "A1-hoch": ((594, 841), 3.75, 1)}  # Graz with buses: A2 × √2, names as large  # page in mm, zoom, frame_scale
NAME_GAPS = (3, 5, 8, 12, 17)  # px from the dot, for tram names placed together
NAME_CLEAR = 8           # px, tram names closer than this to another stop are misleading ...
NAME_CLOSER = 5          # px, ... and so are names that aren't this much closer to their own
NAME_WRONG_STOP = 40     # px² of overlap that each px too close to another stop counts as
NAME_SPACE = 3           # px of space around each name, so that two names don't look like one
NAME_CLUSTER = 200       # m, dots with the same name this close together share one name
NAME_KEEP = 130          # the best positions for each name to choose from
# Line numbers along the lines (user, 2026-12-13), trams and buses: next to every junction where
# someone following a line could take a wrong turn: where a line turns while another goes straight on,
# or where lines join or split. Not at plain crossings of trams (but of buses), and not where a line
# only ends (its end label shows it), unless lines that end there leave on several tracks (user, 2026-12-20:
# "lines from Schottentor take either of several tracks"). A stretch gets its numbers once in the middle if it's short, else close to each such end.
HINT_NEAR = 400          # m, numbers go this close to the junction (about 15 mm on A0)
HINT_END = 300           # m, a line that joins or leaves this close to one of its ends only ends there
HINT_BUS_CROSSINGS = True  # plain crossings of buses count as junctions too (user, rule B plus these)
HINT_TURN = 35           # degrees, a line turns at a junction if its direction changes this much
HINT_ON_NUMBERS = 25     # px², a set of line numbers may touch others this much, as at junctions, but not lie on them
HINT_BEND = 3            # px, the line may curve this far from straight under one number (1.5 until 2026-12-16)
HINT_GAP = "\u00a0\u00a0"  # between the numbers, where the line shows (user: "the line is it"); no-break, so SVG keeps both
HINT_ONE_WAY = 25        # m, a direction runs along a stretch if its shape is this close
HINT_ARROW = (8, 9)      # px, width and height of the triangle that shows a one-way line (user: ▶ ◀, the line is its pole)
HINT_MIN_RUN = 12        # px, shorter changes of the lines on a path are where lines cross
HINT_TOGETHER = 1.5      # px, lines this close run together: less than a line width apart, they look like one (Graz: 2.5, see CITIES)
NAME_ROUNDS, NAME_SEEDS = 400, (1, 2, 3)  # rounds of looking for the best combination, once per seed
# Schnellverbindungen (`schnell`): U-Bahn, S-Bahn (OSM, see extract_sbahn.py) and Badner Bahn.
# Lines in this order; later ones go on the path of earlier ones where they share track.
S_LINES = "S S1 S2 S3 S4 S7 S40 S45 S50 S60 S80".split()
S_BLUE, S_PINK, S_GREEN = "#159dd9", "#fd8fb4", "#bdd542"  # OSM's colours: most lines, Stammstrecke, S45
S_COLOR = {"S": S_PINK, "S45": S_GREEN}  # the user's two busiest corridors; all others are blue
S_APART = 25             # m, both directions are averaged where they're closer than this
S_OUTSIDE_MIN = 300      # m, shorter pieces in the city, of lines that leave it, are left out
S_SHARED, S_SHARED_MIN = 40, 200  # m, lines this close for this long are drawn on one path
S_SHARED_BLUE = 70       # m, ... and blue lines this close (the user wants one blue line for them),
S_BLUE_BRIDGE, S_BLUE_FADE = 400, 250  # m, where stretches this close together are joined; and the fade
# From the user: S60 runs under the Stammstrecke from Meidling to Südtiroler Platz, and S80
# and S60 are one line from there to Grillgasse. Only between those stations, so that
# lines join smoothly (S60 at Hauptbahnhof). (line: (the line it follows, within m, between))
S_EASE = {"S60": ("Wien Hauptbahnhof", 900)}  # m before the station where it joins, it curves into the line
S_FOLLOW = {"S60": ("S", 300, ("Wien Meidling", "Wien Hauptbahnhof")),
            "S80": ("S60", 250, ("Wien Hauptbahnhof", "Wien Simmering"))}  # S80 ends at Hbf: on S60
STAMM_LINES, STAMM_MIN = {"S1", "S2", "S3", "S4", "S7"}, 50  # these follow the Stammstrecke (S) for this long
S_SAME = 400             # m, a station this close to one with the same name is the same (Leopoldau: 328)
# On this map, these names go only at these positions (numbers in place_label's list):
RAPID_LABEL_AT = {"Südtiroler Pl. - Hbf.": (3, 7)}  # below: above, it's beside Quartier Belvedere
# Stations that are U-Bahn stations under another name; they use its marker and name (user).
RAPID_SAME = {"Wien Mitte": "Mitte-Landstraße", "Wien Hauptbahnhof": "Südtiroler Pl. - Hbf."}
RAPID_CHECK = 250        # m, other stations this close to a U-Bahn station are listed, to check
BB_STOP_R = 2.8          # px, Badner Bahn stops that no other line shares: dots without names
RAPID_BB_W, RAPID_BB_CASING_W = 6, 8.5  # px, the Badner Bahn on this map
CLOSED_FILL, CLOSED_DASH = "#ffd200", 7  # closed for repairs: yellow and black, as on the Stuttgart map
CLOSED_MIN = 200         # m, shorter closed pieces come from differences in the relations where they end
EXIT_SIZE = 16           # px, "S2 nach Mödling" where lines leave the city
DISTRICT_COLOR = "#b48ad0"  # district boundaries and numbers, like the city boundary (user, 2026-12-16)
DISTRICT_W = 1.2         # px; the city boundary is 2.5
DISTRICT_SIZE = 34       # px, the Roman numbers
DISTRICT_SPACING = 0.15  # em between letters, as on the Stuttgart map
DISTRICT_CLEAR = 10      # px from lines and stops
DASH = 9                 # px, length of each stripe
BASE, OUTSIDE, GREEN, WATER = "#f2efe9", "#fafafa", "#d5e5cc", "#a9c8d6"
ROADS = [("secondary", 2.2), ("primary", 3.2), ("trunk", 4.2), ("motorway", 4.2)]

TO_M = Transformer.from_crs(4326, 31256, always_xy=True)


# Colour poster (`farben`): Tableau 10 (Tableau's default since 2016), chosen by the
# user over Paul Tol's "muted" set (2026-12-03). It replaced four colours, which only
# had to differ between lines side by side (commit b4c58e1). spread_colours() assigns them.
OWN_PALETTE = ["#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f", "#edc948", "#b07aa1", "#ff9da7",
               "#9c755f", "#bab0ac"]
SPREAD_ROUNDS, SPREAD_SEEDS = 60, range(1, 21)  # local search for spread_colours(), once per seed

# Cities (user, 2026-12-19: one code base, with what makes each city different here). Spec.city
# picks one; setup() sets its values, so they're in PER_MAP and read as S.NAME. Vienna's are the
# settings above and these:
CITY_NAME = "Wien"       # the legend's title, and taken off station names ("Wien Mitte")
LINES_DIR = "work/lines"  # where extract_line.py and extract_sbahn.py wrote the lines
BUS_DIR = "work/lines"    # where the bus lines are, and what their names look like (all_buses())
BUS_NAME = r"\d+[A-Z]"   # Vienna: a number and a letter (13A)
S_STRIPED = {"S45"}      # S-Bahn lines in S_COLOR that are striped where they share a path with a line in another colour
DISTRICT_NUMBERS = {}    # district name -> number, where OSM has no ref (Vienna's districts have one)
TRAM_COLOR_WORD = "Rot"  # the trams' colour in the legend ("alle in Rot")
LEGEND_TRAM_NUMBERS = ("43", ("37", "38"), "5")  # tram lines in the legend's samples: an end, a fork, one way
OSM_ONLY = False         # all data from OSM (Graz): the credit line names only OSM
# Rules found on the Graz maps (2026-12-19/20), for Graz only: rebuilt with them, Vienna's maps got
# worse (user, 2026-12-20: "the new rules are unusable for vienna"), so Vienna keeps its own way.
BADGE_ROWS = False       # a station's badges as one centred row, never split (Graz Hauptbahnhof: S7 went elsewhere)
SPLIT_SLASH_FIRST = False  # long names are split after "/" before a hyphen ("Smart City/" over "Peter-Tunner-G.")
EXITS_BY_KIND = False    # an exit only shares a label with exits of its own kind (Graz: 32 and 78 near the S-Bahn's)
HINT_ON_NAMES = False    # line numbers may only touch names, markers and dots, as other numbers (Graz: "1 6 16" through HAUPTBAHNHOF)
BUSES_OVER_TUNNELS = False  # bus lines drawn again over tram tunnels (Graz: 52, 52Z east of Hauptbahnhof)
HINT_SHARED_ENDS = False  # line numbers where lines end together but leave on several tracks (user, 2026-12-20, from
                          # Schottentor; the rule is right, but not on yet in either city: their approved maps stay)
CITIES = {
    "wien": {},  # filled in below, from the settings above
    # Graz (2026-12-19): S-Bahn from OSM (no GTFS yet), each line in its colour from OSM
    # (S-Bahn Steiermark, user: "their S-Bahn colors"). Lines in this order: S6 goes on S1's path
    # and S7 on S61's where they share track.
    "graz": dict(
        CITY_NAME="Graz", LINES_DIR="work/lines-graz",
        # Buses apart from the trams, as their numbers look alike (30, 31E: extract_osm_routes.py ... bus)
        BUS_DIR="work/lines-graz/bus", BUS_NAME=r"\d+[A-Z]?",
        # Lines that run on beyond the city, from the names of their relations. 72 leaves the city
        # through Raaba and comes back, so it isn't cut (cut_at_city() keeps one piece).
        BUS_EXIT={"32": "Seiersberg", "48": "Thal", "48S": "Thal", "53": "Stattegg", "58": "Ragnitz",
                  "78": "Gedersberg", "80": "Feldkirchen"},
        S_LINES="S1 S3 S6 S61 S7".split(),
        S_COLOR={"S1": "#00983a", "S3": "#e6007e", "S6": "#f39200", "S61": "#f39200", "S7": "#be1622"},
        S_FOLLOW={}, S_EASE={}, STAMM_LINES=set(), RAPID_SAME={}, RAPID_LABEL_AT={},
        S_STRIPED={"S1", "S3", "S6", "S61", "S7"},
        LEGEND_STAND=["Datenstand: OpenStreetMap vom 19. 12. 2026"],
        # Trams: all in one green, Styria's colour (user), a little darker than its flag's, so that it
        # stands out from the pale green parks and woods (Claude's choice, to be seen).
        TRAM_COLOR="#00843d", TRAM_CASING="#003a1b", TRAM_COLOR_WORD="Grün",
        LEGEND_TRAM_NUMBERS=("4", ("7", "17"), "23"), OSM_ONLY=True,
        BADGE_ROWS=True, SPLIT_SLASH_FIRST=True, EXITS_BY_KIND=True, HINT_ON_NAMES=True, BUSES_OVER_TUNNELS=True,
        HINT_TOGETHER=2.5,  # a lone "1" before Köflacher Gasse, where 1 and 6 16 were 2 px apart (user: "simply wrong")
        # Graz's districts in OSM have no ref: their official numbers, I to XVII.
        DISTRICT_NUMBERS={name: k + 1 for k, name in enumerate(
            ["Innere Stadt", "Sankt Leonhard", "Geidorf", "Lend", "Gries", "Jakomini", "Liebenau", "Sankt Peter",
             "Waltendorf", "Ries", "Mariatrost", "Andritz", "Gösting", "Eggenberg", "Wetzelsdorf", "Straßgang", "Puntigam"])},
    ),
}
CITY_SETTINGS = ('CITY_NAME', 'LINES_DIR', 'S_LINES', 'S_COLOR', 'S_FOLLOW', 'S_EASE', 'STAMM_LINES', 'RAPID_SAME',
                 'RAPID_LABEL_AT', 'S_STRIPED', 'LEGEND_STAND', 'DISTRICT_NUMBERS', 'TRAM_COLOR', 'TRAM_CASING',
                 'TRAM_COLOR_WORD', 'LEGEND_TRAM_NUMBERS', 'OSM_ONLY', 'BUS_DIR', 'BUS_NAME', 'BUS_EXIT',
                 'BADGE_ROWS', 'SPLIT_SLASH_FIRST', 'EXITS_BY_KIND', 'HINT_ON_NAMES', 'BUSES_OVER_TUNNELS',
                 'HINT_SHARED_ENDS', 'HINT_TOGETHER')
# Vienna's values, so that setup() always sets all of them: a Vienna map built after a Graz map
# in the same process (as in the tests) gets Vienna's again.
CITIES["wien"] = {k: globals()[k] for k in CITY_SETTINGS}
PER_MAP = ('PX_PER_M', 'SMOOTH', 'BESIDE_DIST', 'SHORT_GASSE', 'SHORT_PLATZ', 'TRAM_END_SIZE', 'TRAM_NAME_SIZE',
           'TRAM_NUMBER_SIZE', 'TRAM_W', 'TRAM_CASING_W') + CITY_SETTINGS
__all__ = ['MARGIN', 'STEP', 'TUNNEL_MATCH', 'MIN_RUN', 'LABEL_GAPS', 'OTHER_CLEAR', 'OTHER_COST',
'FONT', 'FONT_FILE', 'LINE_W', 'CASING_W', 'CASING', 'SHARED_DIST', 'SHARED_MIN', 'SHARED_FADE',
'PARALLEL_GAP', 'BESIDE', 'BESIDE_MIN', 'ON_TOP', 'LABEL_LEFT', 'POSTER_LEFT_SIDE',
'POSTER_LABEL_AT', 'POSTER_BREAKS', 'TRAM_STOP_R', 'TRAM_END_R',
'TRAM_APART', 'BB_COLOR', 'BB_CASING', 'BB_DASH', 'CUT', 'CUT_LABEL', 'STOP_ALIAS', 'LOOP_TUNNEL',
'NUMBERS_LEFT', 'NUMBERS_LEFT_R', 'LOOP_CLOSE', 'LOOP_SIDE', 'LOOP_MAX',
'LOOP_STEP', 'LOOP_SMOOTH', 'TRAM_BRANCH_MIN', 'BUS_BRANCH_GAP', 'TRAM_BESIDE_MIN',
'TRAM_SHARED_MIN', 'OWN_W', 'OWN_CASING_W', 'OWN_EPS', 'OWN_MIN', 'OWN_KEEP', 'OWN_LOOK', 'OWN_END',
'OWN_SMOOTH', 'OWN_NEXT_MIN', 'OWN_TWICE', 'TRAM_TUNNEL_MATCH', 'BUS_COLOR', 'BUS_CASING', 'BUS_W',
'BUS_CASING_W', 'BUS_STOP_R', 'BUS_END_R', 'BUS_BESIDE_MIN', 'BUS_STOP_MERGE', 'BUS_BADGE_GAPS',
'BUS_HUB', 'BUS_OUTSIDE', 'TRAM_CROSSING', 'BUS_CROSSING',
'TRAM_NAME_LINES', 'SAME_STATION', 'FINAL_TRAMS', 'POSTER_TRAM_SIZES', 'ROW_NUMBERS', 'POSTERS',
'NAME_GAPS', 'NAME_CLEAR', 'NAME_CLOSER', 'NAME_WRONG_STOP', 'NAME_SPACE', 'NAME_CLUSTER',
'NAME_KEEP', 'HINT_NEAR', 'HINT_END', 'HINT_BUS_CROSSINGS', 'HINT_TURN', 'HINT_BEND', 'HINT_ON_NUMBERS',
'HINT_GAP', 'HINT_ONE_WAY', 'HINT_ARROW', 'HINT_MIN_RUN', 'NAME_ROUNDS', 'NAME_SEEDS',
'S_BLUE', 'S_PINK', 'S_GREEN', 'S_APART', 'S_OUTSIDE_MIN', 'S_SHARED', 'S_SHARED_MIN',
'S_SHARED_BLUE', 'S_BLUE_BRIDGE', 'S_BLUE_FADE', 'STAMM_MIN',
'S_SAME', 'RAPID_CHECK', 'BB_STOP_R', 'RAPID_BB_W',
'RAPID_BB_CASING_W', 'CLOSED_FILL', 'CLOSED_DASH', 'CLOSED_MIN', 'EXIT_SIZE', 'DISTRICT_COLOR',
'DISTRICT_W', 'DISTRICT_SIZE', 'DISTRICT_SPACING', 'DISTRICT_CLEAR', 'DASH', 'BASE', 'OUTSIDE',
'GREEN', 'WATER', 'ROADS', 'TO_M', 'OWN_PALETTE', 'SPREAD_ROUNDS', 'SPREAD_SEEDS']
