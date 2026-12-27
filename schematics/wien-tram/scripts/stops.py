#!/usr/bin/env python3
"""Write assets/lines/ from the stops below, once the geographic tram poster agrees with them.

Usage (from schematics/wien-tram): python3 -I scripts/stops.py ../../cities/wien/output/u-s-tram-wien-a1-farben.svg

The GTFS feed isn't on this computer, and the OSM extract has tracks but no tram stops. The colour poster was
drawn from the feed: each line is a path of its own there, with a mark at each stop. The lists were read off
it (2026-12-27); that the 18 and 62 stop at Kliebergasse and the 60 at Dommayergasse, which the poster
lacks, is from the user. The script checks that each stop with a name of its own on the poster lies on its line, in
this order, and prints the names the poster doesn't have (it shows the U-Bahn station's instead)."""
import json
import math
import re
import sys
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = "u-s-tram-wien-a1-farben.svg (GTFS feed of 2026-12-14)"
ORDER = "1 2 5 6 9 10 11 12 18 25 26 27 30 31 37 38 40 41 42 43 44 46 49 52 60 62 71 D O BB".split()  # FINAL_TRAMS, as drawn
TUNNELS = 11  # paler pieces, drawn before all lines
RING = ["Schwarzenbergplatz", "Oper/Karlsplatz", "Burgring", "Ring/Volkstheater", "Rathausplatz/Burgtheater", "Schottentor", "Börse"]
WAEHRING = ["Schottentor", "Schwarzspanierstraße", "Sensengasse", "Spitalgasse"]
NUSSDORF = WAEHRING + ["Alserbachstraße", "Canisiusgasse", "Nußdorfer Straße", "Glatzgasse"]
GERSTHOF = WAEHRING + ["Währinger Straße-Volksoper", "Kutschkergasse", "Martinstraße", "Aumannplatz", "Weinhauser Gasse", "Gersthof"]
ALSER = ["Schottentor", "Landesgerichtsstraße", "Lange Gasse", "Skodagasse", "Brünnlbadgasse"]
WALLENSTEIN = ["Wallensteinplatz", "Klosterneuburger Straße/Wallensteinstraße", "Friedensbrücke", "Franz-Josefs-Bahnhof", "Alserbachstraße",
               "Spitalgasse", "Lazarettgasse", "Lange Gasse", "Laudongasse", "Florianigasse", "Albertgasse", "Blindengasse"]
GUERTEL = ["Burggasse-Stadthalle", "Urban-Loritz-Platz", "Westbahnhof", "Mariahilfer Gürtel", "Gumpendorfer Straße", "Margaretengürtel",
           "Arbeitergasse/Gürtel", "Eichenstraße", "Matzleinsdorfer Platz"]
FAVORITEN = ["Raxstraße", "Troststraße/Neilreichgasse", "Laxenburger Straße/Troststraße", "Arthaberplatz", "Quellenplatz"]
FLORIDSDORF = ["Floridsdorf", "Hoßplatz", "Fultonstraße", "Carminweg", "Josef-Baumann-Gasse"]
STREBERSDORF = ["Strebersdorf, Meriangasse", "Rußbergstraße", "Autokaderstraße", "Winkeläckerstraße", "Hopfengasse", "Koloniestraße",
                "Nordbrücke", "Am Spitz"] + FLORIDSDORF + ["Saikogasse", "Kagraner Platz", "Kraygasse", "Forstnergasse", "Gewerbepark Stadlau",
                "Oberfeldgasse", "Spargelfeldstraße", "Ziegelhofstraße", "Prinzgasse"]
PENZING = ["Westbahnhof", "Staglgasse", "Geibelgasse", "Rustengasse", "Rudolfsheim, Anschützgasse", "Winckelmannstraße", "Penzinger Straße"]
LINES = {
    "1": ["Stefan-Fadinger-Platz", "Windtenstraße", "Knöllgasse/Troststraße", "Davidgasse", "Knöllgasse", "Matzleinsdorfer Platz",
          "Kliebergasse", "Laurenzgasse", "Johann-Strauß-Gasse", "Mayerhofgasse", "Paulanergasse", "Resselgasse"] + RING[1:]
         + ["Schottenring", "Salztorbrücke", "Schwedenplatz", "Julius-Raab-Platz", "Hintere Zollamtsstraße", "Radetzkyplatz",
            "Hetzgasse", "Löwengasse", "Wittelsbachstraße", "Prater, Hauptallee"],
    "2": ["Dornbach", "Liebknechtgasse", "Sandleitengasse", "Römergasse", "Wilhelminenstraße", "Mayssengasse", "Johann-Nepomuk-Berger-Platz",
          "Haberlgasse", "Brunnenmarkt", "Josefstädter Straße", "Blindengasse", "Albertgasse", "Lederergasse", "Rathaus",
          "Ring/Volkstheater", "Burgring", "Oper/Karlsplatz", "Schwarzenbergplatz", "Weihburggasse", "Stubentor", "Julius-Raab-Platz",
          "Schwedenplatz", "Marienbrücke", "Gredlerstraße", "Karmeliterplatz", "Taborstraße", "Heinestraße", "Am Tabor", "Rebhanngasse",
          "Innstraße", "Traisengasse", "Dresdner Straße", "Höchstädtplatz", "Friedrich-Engels-Platz"],
    "D": ["Absberggasse", "Hlawkagasse", "Alfred-Adler-Straße", "Hauptbahnhof Ost", "Quartier Belvedere", "Schloss Belvedere", "Plößlgasse",
          "Gußhausstraße"] + RING + ["Schlickgasse", "Bauernfeldplatz", "Seegasse", "Franz-Josefs-Bahnhof", "Althanstraße", "Augasse",
          "Liechtenwerder Platz", "Spittelau", "Rampengasse", "Gunoldstraße", "Heiligenstadt", "Halteraugasse", "Grinzinger Straße",
          "Sickenberggasse", "Nußdorf", "Nußdorf, Beethovengang"],
    "71": ["Schottenring"] + RING[::-1] + ["Am Heumarkt", "Unteres Belvedere", "Rennweg", "Kleistgasse", "Oberzellergasse", "St. Marx",
          "Litfaßstraße", "Molitorgasse", "Zippererstraße", "Hauffgasse", "Enkplatz", "Braunhubergasse", "Simmering", "Fickeysstraße",
          "Weißenböckstraße", "Zentralfriedhof 1. Tor", "Zentralfriedhof 2. Tor", "Zentralfriedhof 3. Tor", "Zentralfriedhof 4. Tor",
          "Widholzgasse", "Leberberg", "Svetelskystraße", "Valiergasse", "Kaiserebersdorf, Zinnergasse"],
    "31": ["Schottenring", "Obere Donaustraße", "Obere Augartenstraße", "Gaußplatz", "Klosterneuburger Straße/Wallensteinstraße",
           "Gerhardusgasse", "Wexstraße", "Jägerstraße", "Höchstädtplatz", "Friedrich-Engels-Platz", "Floridsdorfer Brücke", "Hubertusdamm",
           "Matthäus-Jiszda-Straße", "Floridsdorf", "Floridsdorfer Markt", "Bahnsteggasse", "Brünner Straße", "Shuttleworthstraße",
           "Großjedlersdorf", "Carabelligasse", "Hanreitergasse", "Empergergasse", "Anton-Schall-Gasse", "Van-Swieten-Kaserne", "Stammersdorf"],
    "37": NUSSDORF + ["Guneschgasse", "Döblinger Hauptstraße/Gatterburggasse", "Pokornygasse", "Barawitzkagasse", "Pernterg.", "Hohe Warte"],
    "38": NUSSDORF + ["Hardtgasse", "Gatterburggasse", "Silbergasse", "Oberdöbling", "Sieveringer Straße", "Paradisgasse",
                      "An den langen Lüssen", "Grinzing"],
    "40": GERSTHOF + ["Schöffelgasse", "Alsegger Straße", "Gersthof, Herbeckstraße"],
    "41": GERSTHOF + ["Türkenschanzplatz", "Erndtgasse", "Scheibenbergstraße", "Pötzleinsdorf"],
    "42": WAEHRING + ["Währinger Straße-Volksoper", "Michelbeuern-AKH", "Eduardgasse", "Johann-Nepomuk-Vogl-Platz", "Vinzenzgasse",
                      "Sommarugagasse", "Antonigasse"],
    "43": ALSER + ["Alser Straße", "Palffygasse", "Elterleinplatz", "Rosensteingasse", "Hernals, Wattgasse", "Hernals", "Dornbach",
                   "Dornbacher Straße", "Himmelmutterweg", "Neuwaldegg"],
    "44": ALSER + ["Hernalser Gürtel", "Yppengasse", "Frauengasse", "Johann-Nepomuk-Berger-Platz", "Familienplatz", "Redtenbachergasse",
                   "Weinheimergasse", "Johannes-Krawarik-Gasse", "Maroltingergasse"],
    "46": ["Ring/Volkstheater", "Auerspergstraße", "Strozzigasse", "Schottenfeldgasse", "Lerchenfelder Straße", "Thaliastraße", "Brunnengasse",
           "Thaliastraße/Haberlgasse", "Feßtgasse", "Schuhmeierplatz", "Ottakring", "Maroltingergasse", "Rankgasse", "Joachimsthalerplatz"],
    "49": ["Ring/Volkstheater", "Volkstheater", "Stiftgasse", "Kirchengasse", "Siebensterngasse", "Westbahnstraße/Zieglergasse", "Kaiserstraße",
           "Urban-Loritz-Platz", "Beingasse", "Schweglerstraße", "Huglgasse", "Johnstraße", "Hütteldorfer Straße", "Breitensee", "Leyserstraße",
           "Lützowgasse", "Seckendorfstraße", "Waidhausenstraße", "Hochsatzengasse", "Baumgarten", "Deutschordenstraße", "Rettichgasse",
           "Satzberggasse", "Hütteldorf, Bujattigasse"],
    "5": ["Praterstern", "Mühlfeldgasse", "Nordbahnstraße", "Am Tabor", "Nordwestbahnstraße", "Rauscherstraße"] + WALLENSTEIN
         + ["Lerchenfelder Straße", "Kaiserstraße/Neustiftgasse", "Kaiserstraße/Burggasse", "Kaiserstraße", "Stollgasse", "Westbahnhof"],
    "12": ["Hillerstraße", "Jungstraße", "Vorgartenstraße", "Haussteinstraße", "Bruno-Marek-Allee", "Rebhanngasse", "Innstraße", "Traisengasse",
           "Dresdner Straße", "Höchstädtplatz", "Jägerstraße", "Brigittaplatz"] + WALLENSTEIN + ["Josefstädter Straße"],
    "6": GUERTEL + ["Knöllgasse", "Bernhardtstalgasse", "Neilreichgasse", "Quellenplatz", "Reumannplatz", "Gellertplatz", "Schrankenberggasse",
                    "Absberggasse", "Geiereckstraße"],
    "18": GUERTEL + ["Kliebergasse", "Blechturmgasse", "Hauptbahnhof", "Quartier Belvedere", "Fasangasse", "Heinrich-Drimmel-Platz", "Wildgansplatz", "St. Marx",
                     "Viehmarktgasse", "Baumgasse", "Schlachthausgasse", "Ludwig-Koeßler-Platz", "Wasserwiese", "Stadionbad",
                     "Ernst-Happel-Stadion", "Stadion"],
    "9": ["Gersthof, Wallrißstraße", "Gersthof", "Simonygasse", "Sommarugagasse", "Vinzenzgasse", "Blumengasse", "Elterleinplatz",
          "Rosensteingasse", "Mayssengasse", "Johann-Nepomuk-Berger-Platz", "Feßtgasse", "Panikengasse", "Camillo-Sitte-Gasse",
          "Guntherstraße", "Schweglerstraße", "Beingasse", "Urban-Loritz-Platz", "Westbahnhof"],
    "52": PENZING + ["Linzer Straße", "Reinlgasse", "Diesterweggasse", "Ameisgasse", "Linzer Straße, Lützowgasse", "Gusenleithnergasse",
                     "Zehetnergasse", "Gruschaplatz", "Linzer Straße, Hochsatzengasse", "Baumgarten"],
    "60": PENZING + ["Schloss Schönbrunn", "Hietzing", "Dommayergasse", "Gloriettegasse", "Stadlergasse", "Jagdschloßgasse", "Preyergasse", "Hofwiesengasse",
                     "Speising, Hermesstraße", "Riedelgasse", "Sillerplatz", "Franz-Asenbauer-Gasse", "Maurer Hauptplatz", "Maurer Lange Gasse",
                     "Anton-Krieger-Gasse", "Rodaunbrücke", "Kaiser-Franz-Josef-Straße", "Rodaun"],
    "62": ["Quartier Belvedere", "Hauptbahnhof", "Blechturmgasse", "Kliebergasse", "Matzleinsdorfer Platz", "Eichenstraße", "Marx-Meidlinger-Straße",
           "Flurschützstraße", "Aßmayergasse", "Dörfelstraße", "Bahnhof Meidling", "Wienerbergbrücke", "Sonnergasse", "Altmannsdorfer Straße",
           "Hetzendorf", "Schloss Hetzendorf", "Rosenhügelstraße", "Atzgersdorfer Straße", "Wattmanngasse", "Hofwiesengasse",
           "Speising, Hermesstraße", "Klinik Hietzing", "Versorgungsheimplatz", "Lainz, Wolkersbergenstraße"],
    "O": FAVORITEN + [
          "Laxenburger Straße/Gudrunstraße", "Columbusplatz", "Hauptbahnhof", "Quartier Belvedere", "Fasangasse", "Kölblgasse", "Rennweg",
          "Ungargasse/Neulinggasse", "Sechskrügelgasse", "Landstraße", "Marxergasse", "Radetzkyplatz", "Franzensbrücke", "Praterstern",
          "Mühlfeldgasse", "Nordbahnstraße", "Krakauer Straße", "Bruno-Marek-Allee"],
    "10": ["Dornbach", "Liebknechtgasse", "Sandleitengasse", "Maroltingergasse", "Rankgasse", "Joachimsthalerplatz", "Gutraterplatz",
           "Kendlerstraße", "Laurentiusplatz", "Hütteldorfer Straße", "Reinlgasse/Märzstraße", "Reinlgasse", "Linzer Straße",
           "Penzinger Straße", "Schloss Schönbrunn", "Hietzing", "Dommayergasse", "Wenzgasse", "Fichtnergasse",
           "Unter St. Veit, Verbindungsbahn", "Unter St. Veit, Hummelgasse"],
    "25": FLORIDSDORF + ["Prandaugasse", "Kagran", "Siebeckstraße", "Kagraner Brücke", "Arminenstraße", "Donaustadtstraße", "Polgarstraße",
                         "Erzherzog-Karl-Straße", "Konstanziagasse", "Langobardenstraße", "Hardeggasse", "Donauspital", "Kapellenweg",
                         "Trondheimgasse", "Aspern, Oberdorfstraße"],
    "26": STREBERSDORF + ["Zanggasse", "Am Heidjöchl", "Hausfeldstraße"],
    "27": STREBERSDORF + ["Berresgasse", "Scheedgasse", "Stemolakgasse", "Schukowitzgasse", "Aspern Nord"],
}
LINES["30"] = LINES["31"][LINES["31"].index("Floridsdorf"):]
LINES["11"] = (["Otto-Probst-Platz", "Tesarekplatz", "Otto-Probst-Straße", "Frödenplatz", "Wienerfeldgasse", "Sahulkastraße"] + FAVORITEN
               + LINES["6"][LINES["6"].index("Reumannplatz"):] + ["Geiselbergstraße", "Polkorabplatz"]
               + LINES["71"][LINES["71"].index("Enkplatz"):])
LINES["37"][-2] = "Perntergasse"
# The way back where it differs: the terminal loops' stops.
BACK = {
    "5": lambda v: [v[-1], "Mariahilfer Straße/Kaiserstraße"] + v[-2::-1],
    "37": lambda v: [v[-1], "Döblinger Bad"] + v[-2::-1],
    "40": lambda v: [v[-1], "Eckpergasse"] + v[-2::-1],  # on the loop beyond Herbeckstraße
    "44": lambda v: ["Maroltingergasse", "Ottakring"] + v[v.index("Redtenbachergasse")::-1],
}
# Lines cut in two by tunnels, which are drawn apart and not checked: their long pieces, in order.
PIECES = {"1": [0, 1], "6": [0, 1], "18": [0, 1], "25": [0, 1]}


def short(name):
    """As the poster writes it."""
    for a, b in (("straße", "str."), ("Straße", "Str."), ("gasse", "g."), ("Gasse", "G."), ("Zentralfriedhof ", "Zentralfriedhof ")):
        name = name.replace(a, b)
    return re.sub(r"[\s\u202f-]", "", name).lower()


def group(svg, name):
    i = svg.index(f'<g id="{name}"')
    return svg[i:svg.index("</g>", i)]


def points(d):
    return [tuple(map(float, q.split(","))) for q in re.findall(r"[-\d.]+,[-\d.]+", d)]


def read(svg):
    """The poster's lines (lists of pieces) and names (text, box)."""
    pieces = [(re.search(r'stroke="([^"]*)"', a)[1], points(re.search(r'd="([^"]*)"', a)[1]))
              for a in re.findall(r"<path ([^>]*?)/?>", group(svg, "trams")) if 'stroke-width="2.9"' in a]
    lines, last, left = {}, None, iter(ORDER)
    for colour, pts in pieces[TUNNELS:]:
        if colour != last:
            now, last = next(left), colour
        lines.setdefault(now, []).append(pts)
    names = []
    for g in ("tram-labels", "labels"):
        for a, x in re.findall(r"<text ([^>]*)>(.*?)</text>", group(svg, g)):
            rows = [(float(p), float(q), unescape(t)) for p, q, t in re.findall(r'<tspan x="([^"]*)" y="([^"]*)"[^>]*>(.*?)</tspan>', x)]
            if rows and 'stroke="none"' not in a:
                size, anchor = float(re.search(r'font-size="([\d.]+)', a)[1]), re.search(r'anchor="(\w+)', a)[1]
                w = max(len(r[2]) for r in rows) * size * .52
                x0 = rows[0][0] - {"start": 0, "middle": w / 2, "end": w}[anchor]
                names.append((short("".join(r[2] for r in rows)), (x0, rows[0][1] - size * .75, x0 + w, rows[-1][1])))
    return lines, names


def along(pieces, area):
    """How near the line comes to a name, and how far along it that is."""
    best, done = (1e9, 0), 0
    for pts in pieces:
        for a, b in zip(pts, pts[1:]):
            d = math.hypot(max(area[0] - a[0], 0, a[0] - area[2]), max(area[1] - a[1], 0, a[1] - area[3]))
            best = min(best, (d, done))
            done += math.dist(a, b)
    return best


def main():
    lines, names = read(Path(sys.argv[1]).read_text())
    wrong = 0
    for line, stops in LINES.items():
        main_ = [p for p in lines[line] if sum(math.dist(a, b) for a, b in zip(p, p[1:])) > 280]
        main_ = [main_[i] for i in PIECES.get(line, [0])]  # without its loops
        found, missing = [], []
        for s in stops:
            near = [along(main_, box) for n, box in names if n == short(s)]
            if near and min(near)[0] < 45:
                found.append((min(near)[1], s))
            else:
                missing.append(s)
        off = [(a[1], b[1]) for a, b in zip(found, found[1:]) if (b[0] - a[0]) * (found[-1][0] - found[0][0]) < 0]
        off = [v for v in off if abs(dict((s, p) for p, s in found)[v[0]] - dict((s, p) for p, s in found)[v[1]]) > 130]  # a wide name lies beside more than its own stop
        wrong += len(off)
        print(f"{line}: {len(stops)} stops, {len(found)} found on the poster" + (f"; NOT IN ORDER {off}" if off else "")
              + f"; not found: {', '.join(missing)}")
        back = BACK.get(line, lambda v: v[::-1])(stops)
        data = {"line": line, "source": SOURCE, "directions": {str(i): {"stops": [{"name": s} for s in v]} for i, v in enumerate((stops, back))}}
        (ROOT / f"assets/lines/{line}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    return wrong


if __name__ == "__main__":
    sys.exit(main())
