+++
title = "Was schwierig war"
menu = "main"
description = "Schleifen in zwei Hälften, Gleise übereinander, Namen beim falschen Halt: die schwierigsten Stellen auf dem Weg zu den Wiener Öffi-Karten, und wie sie gelöst wurden."
summary = "Schleifen in zwei Hälften, Gleise übereinander, Namen beim falschen Halt – und wie sie gelöst wurden."
weight = 30
+++

Daten sind nie ganz so, wie man sie braucht. Und eine Karte, die für ein Programm in Ordnung ist, kann für das Auge ganz falsch sein. Hier sind die Stellen, an denen es am meisten zu tun gab.

## Schleifen in zwei Hälften

Jede Wiener Straßenbahn wendet am Ende in einer Schleife. Im Fahrplan ist diese Schleife aber **in zwei Hälften geteilt**: Die ankommende Fahrt hat den Weg hinein, die abfahrende den Weg hinaus. Manchmal fehlt dazwischen ein Stück. Nimmt man nur eine Richtung, oder die Mitte aus beiden, bleibt die Schleife offen.

Das Programm sucht darum die Stelle, an der die beiden Richtungen auseinandergehen, und fährt von dort auf den Gleisen von OpenStreetMap in Fahrtrichtung um die Schleife herum, ohne scharfe Kurven, bis es wieder dort ist. Beim ersten Versuch bekam die Linie 52 in Baumgarten eine Schleife von **2.671 Metern** statt 153: Das Programm hatte das erste Gleis genommen, das es beim Halt fand, und war damit einen großen Umweg gefahren. Seitdem probiert es alle Gleise in der Nähe und nimmt den besten Weg herum.

## Zwei Schleifen übereinander

::: text-image
text = """
Am Schottentor wenden die Linien 37, 38, 40, 41 und 42 in einer Schleife **unter der Erde**. Fast genau darüber, auf der Straße, wenden die 43 und die 44. Von oben gesehen liegen die beiden Schleifen fast aufeinander, und das Programm, das nur Abstände misst, hat die falsche erwischt.

Ein Programm sieht Entfernungen, aber keine Stockwerke. Für solche Stellen gibt es darum eine kurze Liste, in der steht, welche Linie in welchem Stockwerk wendet. Auf der Karte ist die Tunnelschleife hell gezeichnet, und jedes Stockwerk hat sein eigenes Schild mit den Liniennummern.
"""
image = "schottentor.png"
alt = "Schottentor auf dem roten Poster: links unter der lila U2 eine kleine helle Schleife mit dem Schild „43 44“, rechts neben dem Namen SCHOTTENTOR das Schild „37 38 40 41 42“ für die Linien, die unter der Erde wenden"
image_side = "right"
:::

## Was liegt oben?

Wo sich zwei Linien kreuzen, fährt eine über die andere: auf einer Brücke, in einem Tunnel oder in einem Einschnitt. In OpenStreetMap steht das meistens, über eine Angabe für jedes Stück Gleis und Straße, wie „Brücke“ oder „Ebene 1“. Aber Vorsicht: Eine Brücke ein paar Meter neben der Kreuzung kann auch über einen Bach führen. Das Programm zählt darum nur Brücken, die wirklich über die andere Strecke gehen.

Alle **44 Kreuzungen** von Straßenbahn und S-Bahn habe ich eine nach der anderen geprüft. An zwei Stellen war OpenStreetMap falsch: Die Linie 1 fährt beim Radetzkyplatz über die Stammstrecke, nicht darunter, und bei Ottakring fährt die S45 über die Linie 2. Bei den Bussen hat das Programm 78 von 85 Kreuzungen mit der S-Bahn selbst geklärt, die übrigen 7 habe ich entschieden. Für so etwas braucht es jemanden, der das Netz kennt.

## Eine Lücke in der S-Bahn

In OpenStreetMap fehlte der S-Bahn ein Stück von dreieinhalb Kilometern, mitten in der Stadt: zwischen Praterstern und Hauptbahnhof. Kein Fehler, sondern richtig eingetragen, denn die Stammstrecke wird umgebaut und ist gesperrt. Das Programm schließt die Lücke darum auf den Gleisen, die dort liegen, und zeichnet das Stück als Baustelle: gelb-schwarz, mit durchgestrichenem Kreis. Wenn die Strecke wieder offen ist, kommt das wieder weg.

## Namen beim falschen Halt

Eine Karte ohne einen einzigen verdeckten Namen kann trotzdem falsch sein. Auf der ersten Karte mit der U3 stand „Schweglerstraße“ unter dem Punkt der Johnstraße, und „Stubentor“ unter dem Punkt vom Stephansplatz. Keiner der beiden Namen berührte etwas, das Programm war zufrieden. Erst ein Blick auf die Karte zeigte: Wer die Karte liest, hält sie für die Namen der falschen Stationen.

Seitdem kostet es Strafpunkte, wenn ein Name näher an einem anderen Halt steht als an seinem eigenen. Bei den Straßenbahnen passierte dasselbe noch einmal: „Blechturmgasse“ landete neben der Laurenzgasse, weil Namen dort weit wandern durften. Die Lehre daraus: **Nach jeder Änderung auf die Karte schauen**, nicht nur auf die Zahlen.

## Busse, die zwei Wege fahren

Viele Busse fahren in die eine Richtung durch eine andere Gasse als zurück. Nimmt man die Mitte aus beiden, liegt der Halt irgendwo zwischen den Gassen. Am Montecuccoliplatz stand der Halt so **300 Meter** neben seinem wirklichen Platz, bei der Schleife am Küniglberg. Dort gibt es sechs Bussteige, bis zu 350 Meter voneinander entfernt. Jetzt hat der Montecuccoliplatz drei Namen, jeden bei seinen Steigen.

## Ein Bündel ohne Knoten

Auf dem Farbposter fahren Linien, die ein Gleis teilen, nebeneinander. Welche Linie kommt nach links, welche nach rechts? Falsch gewählt, springen Linien unnötig übereinander, und das Bündel sieht aus wie ein Knoten. Das Programm schaut darum, wohin jede Linie am Ende des gemeinsamen Stücks weiterfährt, und legt sie auf diese Seite. Dafür war viel Feinarbeit nötig, Stelle für Stelle. Zwölf Kreuzungen sind geblieben, und die lassen sich nicht vermeiden: etwa wo eine Linie mitten durch die Wendeschleife einer anderen fährt.

## Zu langsam

Ein Programm darf nachdenken, aber nicht ewig. Die römischen Bezirksnummern brauchten im ersten Versuch **acht Minuten**, um ihren besten Platz zu finden: Das Programm schnitt aus jedem Bezirk alles heraus, was schon belegt war, und suchte im Rest die Mitte. Jetzt probiert es stattdessen ein Raster von Plätzen und schaut dann um den besten herum noch genauer – das geht viel schneller.

Auch das große Busposter brauchte acht Minuten. Der Grund: Das Programm stellte dieselbe Frage hunderttausende Male einzeln, etwa „Wie weit ist dieser Punkt von der Linie entfernt?“. Stellt man alle diese Fragen auf einmal, geht es viel schneller. Jetzt braucht das Busposter dreieinhalb Minuten, und das Ergebnis ist bis aufs letzte Zeichen dasselbe.
