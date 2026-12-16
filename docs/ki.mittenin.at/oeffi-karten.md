+++
title = "Öffi-Karten für Wien"
description = "Wiens U-Bahn, S-Bahn, Straßenbahn und Busse als Karten im Stil einer handgezeichneten Netzkarte – ganz von einem Programm gemacht, aus offenen Daten, mit KI-Unterstützung an acht Arbeitstagen."
summary = "Karten aller Wiener Öffis, die aussehen wie von Hand gezeichnet. Gemacht hat sie ein Programm, aus offenen Daten – vom A4-Ausschnitt bis zum A0-Poster."
image = "projekt-oeffi-karten.png"
weight = 45
+++

::: text-image
text = """
Gute Netzkarten werden bis heute von Hand gezeichnet. Die berühmten – der Londoner Tube-Plan von Harry Beck, die New Yorker Subway-Karte – sind es auch, weil kaum ein Programm sie je erreicht hat. Linien, die sich ein Gleis teilen, Namen, die nicht auf Linien liegen, Wendeschleifen, Brücken und Tunnel: Das galt lange als Handarbeit.

Ausgangspunkt war die [Karte der Stuttgarter Stadtbahn](https://commons.wikimedia.org/wiki/File:Karte_der_Stadtbahn_Stuttgart_und_des_O-Bus_Esslingen.png) von Maximilian Dörrbecker: echte Strecken auf einem ruhigen Stadtplan. Die Frage war, ob ein Programm so eine Karte für Wien zeichnen kann – und ob sie dann auch **schön** ist.
"""
image = "projekt-oeffi-karten.png"
alt = "Ausschnitt der Wiener Öffi-Karte rund um die Innere Stadt: farbige U-Bahn-Linien, rote Straßenbahnen, S-Bahn und Badner Bahn auf einem blassen Stadtplan, mit Stationsnamen und Liniennummern"
image_side = "right"
:::

::::: section
::: settings
title = "Auf einen Blick"
background = "shaded"
:::
:::: columns
::: column
title = "Ausgangslage"
boxed = true
:::
:icon-map: Offene Daten gibt es genug: den Fahrplan der Wiener Linien und die Gleise, Straßen und Brücken aus OpenStreetMap. Was fehlt, ist das, was Kartograf:innen von Hand machen – Ordnung in Linien und Namen bringen.

::: column
title = "Vorgehen"
boxed = true
:::
:icon-route: Eine Linie nach der anderen, angefangen mit der U4. Jede Entscheidung über das Aussehen habe ich getroffen, jede Kreuzung selbst geprüft. Bei jedem Schritt zählte das Bild, nicht die Zahl.

::: column
title = "Ergebnis"
boxed = true
:::
:icon-circle-check: **Vier Karten** von A3 bis A0: U-Bahn und S-Bahn; dazu alle 29 Straßenbahnlinien, rot oder jede in eigener Farbe; und mit allen 118 Buslinien. Acht Arbeitstage, bisher **49 Änderungen** und 56 automatische Tests.
::::
:::::

## Was auf den Karten steckt

Jede Linie folgt ihrer echten Strecke. Wo Linien ein Gleis teilen, laufen sie auf einem Strich – oder, auf dem Farbposter, jede auf ihrer eigenen Spur daneben, ohne unnötige Kreuzungen. Jede Straßenbahn wendet in einer geschlossenen Schleife, gefunden auf den Gleisen von OpenStreetMap. Tunnel sind heller, und wo Linien sich kreuzen, liegt oben, was wirklich oben liegt. Weit über tausend Namen und über tausend Gruppen von Liniennummern hat das Programm so verteilt, dass sie lesbar sind und beim richtigen Halt stehen.

:::: columns
::: column
title = "Was die KI gemacht hat"
:::
Den ganzen Code: Strecken aus den Fahrplandaten, gemeinsame Gleise, Wendeschleifen, die Suche nach Plätzen für Namen und Nummern, die Legende aus Kartenstücken. Dazu Tests, Vorschaubilder für jede Frage – und als das große Busplakat acht Minuten brauchte, eine Beschleunigung auf weniger als die Hälfte, mit genau gleichem Ergebnis.

::: column
title = "Was ich gemacht habe"
:::
Wie die Karten aussehen sollen: Farben, was nebeneinander läuft und was gestreift, wo Namen stehen. Ich kenne das Wiener Netz und habe Fehler auf einen Blick gesehen – eine Station am falschen Platz, eine Schleife, die es nicht gibt. Alle 44 Kreuzungen von Straßenbahn und S-Bahn habe ich einzeln geprüft.
::::

## Mehr dazu

- :icon-world: [maps.mittenin.at](https://maps.mittenin.at), die Karten zum Ansehen und Herunterladen, und wie sie entstanden sind
- :icon-brand-github: [Quellcode auf GitHub](https://github.com/informatom/vienna-transit-maps), freie Software unter der MIT-Lizenz; die Karten unter CC BY-SA 4.0

::: shared
name = "projekt-cta"
:::
