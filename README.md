# Sternstunde Social

Videos für Instagram (@sternstunde.nachhilfe). Wird über GitHub Pages ausgeliefert, damit Instagram die Dateien abholen kann. Nach dem Posten können alte Dateien gelöscht werden.

## Neue Reels erzeugen

`python3 tools/make_reel.py specs/<name>.json <name>.mp4` baut aus einer Szenenliste ein Reel im Sternstunde-Stil (1080x1920, 30 fps, mit Ton). Szenentypen und Felder stehen im Kopf von `tools/make_reel.py`, ein Beispiel liegt in `specs/beispiel-quiz.json`. Benötigt Python-Playwright (Chromium) und ffmpeg. Wird von der täglichen Posting-Aufgabe genutzt, wenn für einen Tag nichts geplant ist.
