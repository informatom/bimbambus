+++
title = "Wie die Karten entstehen"
menu = "main"
description = "Vom Fahrplan zur fertigen Netzkarte: woher die Daten kommen und was ein Programm mit ihnen machen muss, bis eine schöne Karte daraus wird."
summary = "Woher die Daten kommen, und was ein Programm mit ihnen machen muss, bis eine schöne Karte daraus wird."
weight = 10
+++

Eine Netzkarte zeichnen heißt vor allem: **weglassen und ordnen**. Die Daten wissen viel zu viel – jedes Gleis, jede Weiche, jeden Bahnsteig auf den Zentimeter genau. Die Karte soll nur zeigen, was man zum Fahren braucht, und das so, dass man es auf einen Blick versteht. Hier ist, wie das Programm dabei vorgeht.

## Zwei Zutaten

:::: columns
::: column
title = "Der Fahrplan"
boxed = true
:::
:icon-clock: Die Wiener Linien veröffentlichen ihren ganzen Fahrplan als **offene Daten**, in einem Format namens GTFS. Daraus holen auch Fahrplan-Apps ihre Abfahrten. Neben den Zeiten steht darin für jede Fahrt, wo der Zug oder Bus genau fährt – als lange Reihe von Punkten – und wo er hält.

::: column
title = "OpenStreetMap"
boxed = true
:::
:icon-world: [OpenStreetMap](https://www.openstreetmap.org) ist eine Weltkarte, die Freiwillige gemeinsam zeichnen, so wie Wikipedia ein Lexikon ist. Darin stehen Straßen, Flüsse, Parks – und jedes Gleis, mit Angaben wie „Tunnel“ oder „Brücke“. Auch die S-Bahn kommt von dort.
::::

Beides darf jeder verwenden, wenn er sagt, woher es kommt. Darum steht das unten auf jeder Karte.

## 1. Ein ruhiger Hintergrund

Zuerst der Stadtplan, aber **blass**: die Donau und andere Gewässer in Graublau, Wald und Parks in hellem Grün, die großen Straßen weiß. Dazu die Bezirksgrenzen in Lila und die Nummer jedes Bezirks in römischen Ziffern, wie man sie von Wiener Straßenschildern kennt. Kleine Gassen, Häuser und Namen von Gegenden bleiben weg. Der Hintergrund soll helfen, sich zurechtzufinden, aber nicht mit den Linien um Aufmerksamkeit kämpfen.

## 2. Aus zwei Richtungen wird ein Strich

Jede Linie fährt hin und zurück, und die beiden Richtungen liegen ein paar Meter nebeneinander – auf der Karte wäre das ein unordentlicher Doppelstrich. Das Programm nimmt deshalb die Mitte zwischen beiden und **glättet** sie ein wenig, wie man mit dem Stift eine ruhige Kurve zieht. Dabei verschiebt sich keine Linie um mehr als ein paar Meter.

Manchmal fahren die Richtungen aber durch verschiedene Gassen, etwa bei Einbahnen. Dann zeichnet das Programm beide, und auf dem Busposter zeigt ein kleines Dreieck, in welche Richtung dort gefahren wird.

## 3. Wer fährt wo gemeinsam?

Auf dem Ring fahren mehrere Straßenbahnlinien auf denselben Gleisen. In den Daten sind das trotzdem getrennte Linien, die ein paar Meter neben- oder übereinander liegen. Das Programm sucht solche Stücke und legt die Linien dort **genau aufeinander** – oder, auf dem Farbposter, ordentlich nebeneinander.

Bei der U-Bahn ist es anders: Die U4 und die U6 fahren bei der Längenfeldgasse zwar nebeneinander, aber auf eigenen Gleisen. Darum stehen sie auch auf der Karte nebeneinander.

## 4. Oben und unten

Wo eine Linie unter der Erde fährt, ist sie **heller** gezeichnet. Ob ein Stück im Tunnel liegt, sagt OpenStreetMap: Das Programm sucht zu jedem Stück der Linie das Gleis daneben und schaut, ob es als Tunnel eingetragen ist.

Wo sich zwei Linien kreuzen, muss die richtige oben liegen. Fährt die U6 auf ihrer Brücke über die Straßenbahn, wird das Stück U6 dort noch einmal über die Straßenbahn gezeichnet. Auch das sagt meistens OpenStreetMap – aber nicht immer richtig (mehr auf [Was schwierig war](schwierig.md)).

## 5. Schleifen am Ende

Wiener Straßenbahnen haben nur vorne einen Fahrersitz. Am Ende der Strecke können sie also nicht einfach umkehren, sondern fahren eine **Schleife** um einen Häuserblock oder einen Platz. Auf der Karte soll jede Schleife zu sehen und geschlossen sein. Das Programm findet sie, indem es auf den Gleisen von OpenStreetMap in Fahrtrichtung weiterfährt, bis es wieder am Anfang ist.

## 6. Namen

Jetzt das Schwierigste: über tausend Namen von Stationen und Haltestellen. Jeder Name braucht einen Platz **nahe bei seinem Halt**, soll keinen anderen Namen verdecken, möglichst keine Linie, und darf nicht so stehen, dass man ihn für den Namen des Halts daneben hält.

Das Programm probiert für jeden Namen viele Plätze: rechts, links, oben, unten, näher, weiter weg, in einer Zeile oder auf zwei verteilt. Jeder Platz bekommt **Strafpunkte** – viele für einen verdeckten Namen, weniger für eine gekreuzte Linie. Dann sucht es die Verteilung, bei der alle Namen zusammen die wenigsten Strafpunkte haben. Weil ein Name, der zur Seite rückt, den nächsten verdrängen kann, probiert es das viele tausend Mal, mit immer kleineren Schritten.

Damit man Namen leicht liest, auch wenn sie über einer Linie liegen, haben alle eine schmale helle Umrandung. Lange Wörter werden abgekürzt, wie auf Wiener Plänen üblich: „g.“ für „gasse“, „str.“ für „straße“.

## 7. Liniennummern an Abzweigungen

Wo sich Linien trennen, will man wissen: Welche fährt nach links, welche geradeaus? Dort schreibt das Programm die Nummern **entlang der Linie**, in ihrer Farbe, ein Stück nach der Abzweigung. Das ist schwieriger, als es klingt: Die Nummern folgen der Kurve, dürfen nie auf dem Kopf stehen und nie auf anderen Nummern liegen. Wo kein Platz ist, lässt das Programm sie lieber weg – die Nummern ein Stück weiter zeigen es ja auch.

## 8. Legende, Maßstab, Rahmen

Zum Schluss die Legende. Sie erklärt jedes Zeichen mit einem **kleinen Stück Karte**: eine Linie mit Station, ein Linienende mit seinem Schild, eine Abzweigung mit Nummern, ein Tunnel. Dazu ein Maßstab und die Angabe, woher die Daten kommen. Der Rahmen wird so eng um die Linien gezogen, wie es geht – so wird auf demselben Papier alles größer und leichter zu lesen.

::: image
image = "legende-a1.png"
alt = "Die Legende des roten Straßenbahnposters, unter dem Titel „Wien“. Links „Schnellverbindungen“: die fünf U-Bahn-Linien mit ihren Endstationen, eine Station mehrerer Linien, die S-Bahn, die Badner Bahn, ein Tunnel und die gesperrte Stammstrecke, gelb-schwarz. Rechts „Straßenbahn“: Haltestelle und Endstelle mit rotem Schild, Liniennummern an einer Abzweigung, eine Linie mit Pfeil für eine Richtung, ein Tunnel; darunter „Namen“ mit Groß- und Normalschrift und den Abkürzungen"
caption = "Die Legende: Jedes Zeichen wird mit einem Stück Karte erklärt, nicht mit Worten allein."
:::

## Selbst ausprobieren

Das Programm ist [freie Software](https://github.com/informatom/vienna-transit-maps), geschrieben in Python. Fahrplandaten im Format GTFS gibt es für sehr viele Städte, und OpenStreetMap deckt die ganze Welt ab. Wer neugierig ist, kann aber auch ganz ohne Programm anfangen: Auf [openstreetmap.org](https://www.openstreetmap.org) kann jeder nachsehen, wie die Gleise vor der eigenen Haustür eingetragen sind – und mithelfen, wenn etwas fehlt.
