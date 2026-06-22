# PhotEx

Kamera-Tool für physikalische Lichtexperimente mit digitaler Langzeitbelichtung.

## Installation und Start

```
pip install -r requirements.txt
python camera_app.py
```

## Eigenständige .exe erstellen

Python 3.10 oder neuer wird zum Bauen benötigt (https://www.python.org/downloads/). Python selbst wird zur Ausführung der fertigen .exe nicht mehr benötigt.

1. Ordner an einen beliebigen Ort kopieren.
2. `build.bat` ausführen. Der Vorgang dauert etwa ein bis zwei Minuten.
3. Die fertige Datei liegt unter `dist\PhotEx.exe`.

## Funktionen

- **Geräteauswahl**: Erkennt angeschlossene USB-Kameras automatisch.
- **Live-Feed**: Zeigt das skalierte Livebild links im Fenster.
- **Auflösung**: Einstellbar von 480p bis 4K.
- **FPS analog**: Wird über den UVC-Treiber der Kamera gesteuert. Der Regler ist ausgegraut, wenn die Kamera das nicht unterstützt.
- **FPS digital**: Erzwingt eine Framerate per Software, sofern die Checkbox aktiviert ist.
- **Belichtung analog**: UVC-Belichtungswert auf einer log2-Skala von -13 bis 0.
- **Belichtung digital**: Sammelt Frames über die eingestellte Zeit in einem Buffer und kombiniert jeden neuen Frame mit dem Buffer über eine wählbare Blending-Methode, um eine Langzeitbelichtung zu simulieren.
- **Kamera-Processing-Profil**: Setzt Gain, Brightness, Contrast, Sharpness und Saturation auf 0 und deaktiviert die Auto-Exposure, um Bildverarbeitung der Kamera für Messzwecke zu minimieren. Der vorherige Zustand wird dabei gespeichert und lässt sich wiederherstellen.

## Funktionsprinzip der digitalen Langzeitbelichtung

Alle Frames werden über den eingestellten Zeitraum in einem Float32-Buffer gesammelt. Für jeden neuen Frame gilt:

```
buffer = blend(buffer, neuer_frame)
```

`blend` ist eine von 20 wählbaren Funktionen. Voreingestellt ist Maximum (`buffer = max(buffer, neuer_frame)`), wodurch jeweils der hellere Pixelwert aus Buffer und neuem Frame übernommen wird. Helle Lichtspuren, etwa von Lasern, LEDs oder Funken, akkumulieren sich dadurch sichtbar im Bild, während dunkle Bildbereiche dunkel bleiben.

Daneben stehen unter anderem zur Verfügung:

| Methode | Wirkung |
|---|---|
| Durchschnitt | Mittelt Buffer und neuen Frame, weicherer Ghosting-Effekt |
| Minimum | Übernimmt den dunkleren Pixelwert, zeigt Schattenpfade |
| Addition | Addiert die Pixelwerte, führt bei langen Zeiten zur Überbelichtung |
| Differenz | Bildet den absoluten Unterschied zwischen Buffer und Frame, eignet sich zur Bewegungsdetektion |
| Multiplikation | Multipliziert die Pixelwerte, gemeinsame dunkle Bereiche bleiben erhalten |
| Screen | Hellt auf, ohne so schnell in die Überbelichtung zu laufen wie Addition |

Die übrigen Modi (Subtraktion, Exklusion, Division, Overlay, Hard/Soft Light, Dodge, Burn, Linear Dodge/Burn, Vivid Light, Pin Light, Hard Mix) entsprechen den gleichnamigen Mischmodi aus Bildbearbeitungsprogrammen wie Photoshop und lassen sich im Programm über das Dropdown „Blending-Modus" auswählen, inklusive Kurzbeschreibung.

Welche Methode sinnvoll ist, hängt vom Experiment ab: Maximum und Screen passen zu Lichtspuren auf dunklem Hintergrund, Differenz und Exklusion eignen sich eher zur Sichtbarmachung von Bewegung. Mit zunehmender Belichtungszeit werden entsprechend mehr Frames in den Buffer aufgenommen.

## Kamera-Processing-Profil

Über den Button „Minimal Processing" werden Gain, Brightness, Contrast, Sharpness und Saturation der angeschlossenen Kamera auf 0 gesetzt und die Auto-Exposure deaktiviert. Ziel ist ein Bild ohne zusätzliche Bildverarbeitung der Kamera, da diese bei Lichtexperimenten Pixelwerte verändern können.

Vor der Anwendung wird der aktuelle Zustand dieser Werte in `camera_profile.json` im Programmordner gespeichert. Der Button „↩ Profil" stellt diesen gespeicherten Zustand wieder her und ist nur aktiv, wenn bereits eine Profildatei vorliegt.

Nicht jede Kamera übernimmt die Werte tatsächlich. Nach dem Setzen prüft das Programm Gain, Sharpness und Contrast erneut und zeigt in der Statuszeile an, welche Eigenschaften die Kamera ignoriert hat.

## Hinweise zur Nutzung

Einige Webcams sperren FPS und Belichtungszeit auf Hardwareebene. In diesem Fall bleiben die analogen Regler ausgegraut, die digitalen Funktionen arbeiten davon unabhängig weiter. Vor dem Einstellen der analogen Belichtung sollte die Auto-Exposure deaktiviert werden. Für Lichtexperimente eignen sich ein dunkler Hintergrund und eine niedrige digitale Framerate von 5 bis 10 fps.
