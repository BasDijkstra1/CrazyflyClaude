"""
Camerabeeld van het AI-deck voor de decktest (Camera aan/uit bij de decks van een drone).

Dit gebruikt dezelfde NanoCockpit-ontvanger als het camerapaneel (gui/aideck_nc.py): de deck draait
NanoCockpit, niet een ander voorbeeld. Verbind de pc met de wifi "aideck-nanocockpit"
(standaard IP 192.168.4.1, poort 5000).
"""

from gui.aideck_nc import shared


class CameraStream:
    """Zelfde gedrag als vroeger (start, stop, snapshot, jpeg), nu boven op NanoCamera."""

    def __init__(self):
        self._cam = shared        # dezelfde ontvanger als het camerapaneel
        self.running = False

    @property
    def error(self):
        return self._cam.note if self._cam.state in ("no_deck", "linked") and self.running else ""

    @property
    def frames(self):
        return self._cam.total_frames

    @property
    def fps(self):
        return self._cam.fps

    @property
    def jpeg(self):
        return self._cam.jpeg

    @property
    def size(self):
        s = self._cam.status()["size"]
        return s or [0, 0]

    def start(self, host, port):
        self.running = True
        self._cam.configure(True, host, int(port))

    def stop(self):
        if self.running:
            self.running = False
            self._cam.configure(False, self._cam.host, self._cam.port)

    def snapshot(self):
        return {"running": self.running, "error": self.error, "frames": self.frames,
                "fps": round(self.fps, 1), "size": self.size if self.frames else None}
