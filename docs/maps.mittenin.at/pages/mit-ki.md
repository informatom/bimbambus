+++
title = "Arbeiten mit KI"
menu = "main"
description = "Die Karten hat eine KI programmiert, Claude Code. Was sie gemacht hat, was ein Mensch entscheiden musste, und wie die Zusammenarbeit an acht Tagen ausgesehen hat."
summary = "Was die KI programmiert hat, was ein Mensch entscheiden musste, und wie die Zusammenarbeit ausgesehen hat."
weight = 40
+++

Das Programm, das diese Karten zeichnet, habe nicht ich geschrieben, sondern eine KI: **Claude Code** von Anthropic. Das ist ein Programm, mit dem ein Sprachmodell auf meinem Computer Programme schreiben, ausführen und ihre Ergebnisse ansehen kann – auch die Karten selbst, als Bild. Ich habe ihm gesagt, was ich will, und entschieden, was gut ist. Gearbeitet haben wir an acht Tagen im Dezember 2026.

## Wer hat was gemacht?

:::: columns
::: column
title = "Was die KI gemacht hat"
boxed = true
:::
:icon-code: Den ganzen Programmcode: die Linien aus dem Fahrplan, gemeinsame Gleise, Schleifen, Brücken und Tunnel, die Suche nach Plätzen für Namen und Nummern, die Legende. Für jede Frage Vorschaubilder, oft zwei oder drei Möglichkeiten nebeneinander. Dazu Tests, die prüfen, dass eine Änderung nichts kaputt macht, und die Notizen, in denen jede Entscheidung steht.

::: column
title = "Was ich gemacht habe"
boxed = true
:::
:icon-eye: Entschieden, wie die Karten aussehen: welche Farben, was nebeneinander läuft, wo ein Name hin soll. Das Netz kenne ich gut, und ich habe Fehler auf einen Blick gesehen – einen Halt am falschen Platz, ein fehlendes Stück Busstrecke, eine Lücke zwischen zwei Linien. Bei jeder unklaren Kreuzung habe ich gesagt, was oben liegt.
::::

## Wie ein Schritt abläuft

Meistens so: Ich sage, was ich mir wünsche, etwa „Liniennummern an den Abzweigungen, wie auf der Stuttgarter Karte“. Claude baut das ins Programm, zeichnet die Karte neu und schneidet die interessanten Stellen als Bilder aus. Wir schauen sie gemeinsam an. Passt etwas nicht, sage ich, was mich stört, und es geht in die nächste Runde. Passt es, schreibt Claude die Entscheidung in eine Notizdatei des Projekts, mit dem Datum und dem Grund.

Diese Notizen sind wichtig. Eine KI vergisst zwischen zwei Arbeitstagen alles, was nicht aufgeschrieben ist. Steht dort „Die Badner Bahn liegt bei der Tscherttegasse über der U6“, wird das nie wieder falsch gezeichnet und nie wieder gefragt.

## Was gut funktioniert hat

- :icon-stairs: **Klein anfangen.** Erst eine Linie, dann die nächste. Jede neue Linie hat neue Fragen gebracht, aber immer nur ein paar auf einmal.
- :icon-photo: **Bilder statt Zahlen.** Das Programm kann zählen, wie viele Namen sich überlappen. Ob die Karte stimmt, sieht man aber nur auf dem Bild – siehe die Namen beim falschen Halt auf [Was schwierig war](schwierig.md).
- :icon-message-question: **Fragen statt raten.** Wo die Daten unklar waren, etwa ob ein Bus über oder unter einer Bahnbrücke fährt, sollte Claude fragen. Einmal hat es stattdessen im Programm um eine unklare Stelle herumgebaut. Meine Antwort: Warum fragst du nicht?
- :icon-list-check: **Ein Problem nach dem anderen.** Nicht zuerst alle Fehler sammeln, sondern den nächsten beheben und dann schauen, was übrig ist.
- :icon-flask: **Tests.** Anfangs wurde nach jeder Änderung eine ganze Karte gezeichnet, um zu sehen, ob noch alles stimmt – mehrere Minuten Warten, wie beim Programmieren in den Achtzigerjahren. Jetzt prüfen kleine Tests in zwanzig Sekunden, ob jeder Schritt noch dasselbe macht wie vorher.

## Wo der Mensch nötig war

Die KI hat manchmal Probleme gesehen, die keine waren. Sie wollte etwa lange Stationsnamen, die eine Linie kreuzen, auf zwei Zeilen aufteilen. Die waren aber gut lesbar – also blieb es, wie es war. Und umgekehrt hat sie manche echten Fehler nicht bemerkt, weil im Programm alles in Ordnung aussah: einen Bushalt 300 Meter neben seinem Platz, ein Stück der Linie 9A, das fehlte, ein Schild weit weg vom Ende seiner Linie. Die habe ich auf der Karte gesehen.

Was schön ist, kann ein Programm nicht ausrechnen. Ob gemischte Farben funktionieren, musste ich mir ansehen – und dann sagen: Nein, das war eine schlechte Idee von mir (die Geschichte steht auf [Wie das Aussehen entstand](aussehen.md)).

## Was ich daraus mitnehme

Noch vor ein paar Jahren galt es als fast unmöglich, eine schöne Netzkarte von einem Programm zeichnen zu lassen. Darum sind die großen Klassiker bis heute berühmt: Harry Becks Plan der Londoner U-Bahn, die Karte der New Yorker Subway. Die Kartenzeichner von damals hatten ein Können, an das lange niemand herangekommen ist.

Mir gefällt sehr, wie diese Karten geworden sind. Und weil sie aus offenen Daten entstehen, lassen sie sich mit jedem neuen Fahrplan neu zeichnen. Gezeichnet hat sie ein Programm, das eine KI geschrieben hat. Das Auge, das entschieden hat, ob sie gut sind, war meines.

Mehr über meine Arbeit mit KI, auch an ganz anderen Projekten, steht auf [ki.mittenin.at](https://ki.mittenin.at).
