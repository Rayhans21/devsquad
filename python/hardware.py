"""Hardware abstraction for UNO Q 8x13 LED Matrix, onboard RGB LEDs, and mock mode."""

import glob
import threading
import time
from typing import Any

try:
    from arduino.app_utils import Bridge  # VERIFY ON BOARD

    HAS_BOARD_BRIDGE = True
except ImportError:
    Bridge = None
    HAS_BOARD_BRIDGE = False

ROWS = 8
COLS = 13
FRAME_SIZE = ROWS * COLS
ON = 255
OFF = 0

# Static 8x13 bitmaps (row-major: 8 rows x 13 cols)
BITMAP_CHECK = [
    ".............",
    "..........##.",
    ".........##..",
    "..##....##...",
    "...##..##....",
    "....####.....",
    ".....##......",
    ".............",
]

BITMAP_EQUAL = [
    ".............",
    ".............",
    "...#######...",
    ".............",
    ".............",
    "...#######...",
    ".............",
    ".............",
]

BITMAP_CROSS = [
    ".............",
    "...##...##...",
    "....##.##....",
    ".....###.....",
    ".....###.....",
    "....##.##....",
    "...##...##...",
    ".............",
]

BITMAP_SPARKLE = [
    "......#......",
    "......#......",
    "...#..#..#...",
    "....#####....",
    "..#########..",
    "....#####....",
    "...#..#..#...",
    "......#......",
]

# 3x5 digits for 0-9
FONT_3X5 = {
    "0": ["###", "#.#", "#.#", "#.#", "###"],
    "1": [".#.", "##.", ".#.", ".#.", "###"],
    "2": ["###", "..#", "###", "#..", "###"],
    "3": ["###", "..#", "###", "..#", "###"],
    "4": ["#.#", "#.#", "###", "..#", "..#"],
    "5": ["###", "#..", "###", "..#", "###"],
    "6": ["###", "#..", "###", "#.#", "###"],
    "7": ["###", "..#", "..#", "..#", "..#"],
    "8": ["###", "#.#", "###", "#.#", "###"],
    "9": ["###", "#.#", "###", "..#", "###"],
}

RGB_COLORS = {
    "hijau": (0, 255, 0),
    "kuning": (255, 180, 0),
    "merah": (255, 0, 0),
    "biru": (0, 80, 255),
    "ungu": (180, 0, 255),
}


def _pattern_to_frame(lines: list[str], brightness: int = ON) -> list[int]:
    """Convert an 8x13 ASCII pattern to a 104-byte frame."""
    frame = [OFF] * FRAME_SIZE
    for r in range(min(ROWS, len(lines))):
        row_str = lines[r]
        for c in range(min(COLS, len(row_str))):
            if row_str[c] == "#":
                frame[r * COLS + c] = brightness
    return frame


def frame_progress_bar(hadir: int, total: int) -> list[int]:
    """Build 13-column progress bar across all 8 rows."""
    lit_cols = round(COLS * hadir / total) if total > 0 else 0
    lit_cols = max(0, min(COLS, lit_cols))
    frame = [OFF] * FRAME_SIZE
    for r in range(ROWS):
        for c in range(lit_cols):
            frame[r * COLS + c] = ON
    return frame


def frame_two_digits(value: int) -> list[int]:
    """Render a 2-digit number (00-99) using the 3x5 font centered on 8x13."""
    clamped = max(0, min(99, value))
    text = f"{clamped:02d}"
    frame = [OFF] * FRAME_SIZE
    start_row = 1
    offsets = [3, 7]  # col 3..5 and col 7..9
    for digit_char, col_offset in zip(text, offsets):
        glyph = FONT_3X5[digit_char]
        for r in range(5):
            for c in range(3):
                if glyph[r][c] == "#":
                    frame[(start_row + r) * COLS + (col_offset + c)] = ON
    return frame


def frame_blank() -> list[int]:
    """Return an all-off 104-byte frame."""
    return [OFF] * FRAME_SIZE


def _find_rgb_led_paths() -> dict[str, list[str]]:
    """Discover /sys/class/leds entries prefixed with red:, green:, blue:."""
    found: dict[str, list[str]] = {"red": [], "green": [], "blue": []}
    try:
        for path in glob.glob("/sys/class/leds/*"):
            name = path.rsplit("/", 1)[-1]
            for channel in ("red", "green", "blue"):
                if name.startswith(f"{channel}:"):
                    found[channel].append(f"{path}/brightness")
    except Exception:
        pass
    return found


class HardwareController:
    """Manages LED matrix frames, RGB LEDs, and standby alternation."""

    def __init__(self) -> None:
        self.hardware_mode = "board" if HAS_BOARD_BRIDGE else "mock"
        self._lock = threading.Lock()
        self._rgb_paths = _find_rgb_led_paths()
        self._has_sys_rgb = any(self._rgb_paths.values())

        self._hadir = 0
        self._total = 12
        self._threshold_crossed = False

        self._mode = "standby_bar"
        self._color_name = "biru"
        self._rgb = RGB_COLORS["biru"]
        self._frame = frame_progress_bar(0, 12)
        self._override_until = 0.0
        self._standby_phase = 0
        self._last_phase_switch = time.monotonic()

        self._blink_active = False
        self._thread = threading.Thread(target=self._background_loop, daemon=True)
        self._thread.start()

    def _send_frame(self, frame: list[int]) -> None:
        if HAS_BOARD_BRIDGE and Bridge is not None:
            try:
                Bridge.call("draw", bytes(frame))  # VERIFY ON BOARD
            except Exception:
                pass

    def _apply_rgb(self, color_name: str) -> None:
        rgb = RGB_COLORS.get(color_name, RGB_COLORS["biru"])
        self._color_name = color_name
        self._rgb = rgb
        if not self._has_sys_rgb:
            return
        for channel, val in zip(("red", "green", "blue"), rgb):
            for brightness_path in self._rgb_paths.get(channel, []):
                try:
                    with open(brightness_path, "w", encoding="utf-8") as fh:
                        fh.write(str(val))
                except Exception:
                    pass

    def _set_output(self, mode: str, frame: list[int], color_name: str) -> None:
        self._mode = mode
        self._frame = frame
        self._apply_rgb(color_name)
        self._send_frame(frame)

    def update_attendance_counts(
        self, hadir: int, total: int, min_percent: float
    ) -> None:
        """Update attendance numbers and trigger 3x blink if threshold first crossed."""
        should_blink = False
        with self._lock:
            self._hadir = hadir
            self._total = total
            pct = (100.0 * hadir / total) if total > 0 else 0.0
            if pct >= min_percent and not self._threshold_crossed:
                self._threshold_crossed = True
                should_blink = True

        if should_blink:
            threading.Thread(target=self._run_threshold_blink, daemon=True).start()

    def _run_threshold_blink(self) -> None:
        with self._lock:
            self._blink_active = True
        try:
            full_bar = frame_progress_bar(self._total, self._total)
            blank = frame_blank()
            for _ in range(3):
                with self._lock:
                    self._set_output("threshold_blink", full_bar, "hijau")
                time.sleep(0.35)
                with self._lock:
                    self._set_output("threshold_blink", blank, "biru")
                time.sleep(0.35)
        finally:
            with self._lock:
                self._blink_active = False
                self._override_until = 0.0

    def trigger_status(self, status: str, duration_sec: float = 2.5) -> None:
        """Show transient status icon (OK, DUP, ERR, AI) then return to standby."""
        mapping = {
            "OK": ("status_ok", _pattern_to_frame(BITMAP_CHECK), "hijau"),
            "DUP": ("status_dup", _pattern_to_frame(BITMAP_EQUAL), "kuning"),
            "ERR": ("status_err", _pattern_to_frame(BITMAP_CROSS), "merah"),
            "AI": ("ai_done", _pattern_to_frame(BITMAP_SPARKLE), "ungu"),
        }
        mode, frame, color = mapping.get(
            status, ("status_err", _pattern_to_frame(BITMAP_CROSS), "merah")
        )
        with self._lock:
            self._override_until = time.monotonic() + duration_sec
            self._set_output(mode, frame, color)

    def _background_loop(self) -> None:
        while True:
            time.sleep(0.5)
            now = time.monotonic()
            with self._lock:
                if self._blink_active or now < self._override_until:
                    continue
                if now - self._last_phase_switch >= 3.0:
                    self._standby_phase = 1 - self._standby_phase
                    self._last_phase_switch = now
                if self._standby_phase == 0:
                    frame = frame_progress_bar(self._hadir, self._total)
                    self._set_output("standby_bar", frame, "biru")
                else:
                    frame = frame_two_digits(self._hadir)
                    self._set_output("standby_count", frame, "biru")

    def get_state(self) -> dict[str, Any]:
        """Return current LED matrix and RGB state for /api/led."""
        with self._lock:
            return {
                "hardware_mode": self.hardware_mode,
                "mode": self._mode,
                "color": self._color_name,
                "rgb": list(self._rgb),
                "rows": ROWS,
                "cols": COLS,
                "frame": list(self._frame),
                "hadir": self._hadir,
                "total": self._total,
            }


hardware = HardwareController()
