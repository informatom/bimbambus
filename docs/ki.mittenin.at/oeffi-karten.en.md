+++
title = "Transit maps of Vienna"
description = "Vienna's U-Bahn, S-Bahn, trams and buses as maps in the style of a hand-drawn network map – made entirely by a program, from open data, with AI support in eight working days."
summary = "Maps of all of Vienna's public transport that look hand-drawn. A program made them, from open data – from an A4 excerpt to an A0 poster."
image = "projekt-oeffi-karten.png"
weight = 45
+++

::: text-image
text = """
Good network maps are still drawn by hand. The famous ones – Harry Beck's London Tube map, the New York subway map – are famous partly because hardly any program has ever matched them. Lines that share a track, names that don't lie on lines, turning loops, bridges and tunnels: for a long time, all this was thought to need a human hand.

The starting point was the [map of the Stuttgart Stadtbahn](https://commons.wikimedia.org/wiki/File:Karte_der_Stadtbahn_Stuttgart_und_des_O-Bus_Esslingen.png) by Maximilian Dörrbecker: real routes on a calm city map. The question was whether a program could draw a map like that for Vienna – and whether it would also be **beautiful**.
"""
image = "projekt-oeffi-karten.png"
alt = "Part of the Vienna transit map around the city centre: coloured U-Bahn lines, red trams, S-Bahn and Badner Bahn on a pale city map, with station names and line numbers"
image_side = "right"
:::

::::: section
::: settings
title = "At a glance"
background = "shaded"
:::
:::: columns
::: column
title = "Starting point"
boxed = true
:::
:icon-map: There's plenty of open data: the Wiener Linien timetable, and the tracks, streets and bridges from OpenStreetMap. What's missing is what map makers do by hand – putting lines and names in order.

::: column
title = "Approach"
boxed = true
:::
:icon-route: One line after another, starting with the U4. I made every decision about the look, and checked every crossing myself. At each step, the picture counted, not the numbers.

::: column
title = "Result"
boxed = true
:::
:icon-circle-check: **Four maps** from A3 to A0: U-Bahn and S-Bahn; then all 29 tram lines, in red or each in its own colour; and with all 118 bus lines. Eight working days, so far **49 changes** and 56 automated tests.
::::
:::::

## What's on the maps

Every line follows its real route. Where lines share a track, they run as one stroke – or, on the colour poster, each on its own lane beside the others, without needless crossings. Every tram turns in a closed loop, found on OpenStreetMap's tracks. Tunnels are lighter, and where lines cross, what is really on top is drawn on top. The program placed well over a thousand names and over a thousand sets of line numbers so that they are readable and next to the right stop.

:::: columns
::: column
title = "What the AI did"
:::
All of the code: routes from the timetable data, shared tracks, turning loops, the search for places for names and numbers, the legend made of pieces of map. Plus tests, preview pictures for every question – and when the big bus poster took eight minutes, a speed-up to less than half, with exactly the same result.

::: column
title = "What I did"
:::
How the maps should look: colours, what runs side by side and what is striped, where names go. I know Vienna's network and spotted mistakes at a glance – a station in the wrong place, a loop that doesn't exist. I checked all 44 crossings of trams and S-Bahn one by one.
::::

## More

- :icon-world: [maps.mittenin.at](https://maps.mittenin.at/en/), the maps to look at and download, and how they came about
- :icon-brand-github: [Source code on GitHub](https://github.com/informatom/vienna-transit-maps), free software under the MIT licence; the maps under CC BY-SA 4.0

::: shared
name = "projekt-cta"
:::
