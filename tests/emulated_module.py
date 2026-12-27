"""Serial port whose other end is the firmware image on an emulated Raspberry Pi Pico.

``firmware/emulation/module.mjs`` runs ``celestia-fw.uf2`` on an emulated RP2040
wired to a DS3231 and an AT24C32 modelled from their data sheets. This module
starts it and presents it as the serial port ``timesource.rtc`` expects, on the
simulated clock: ``clock[0]`` is the host monotonic counter in ns, and
``mono0_ns`` is its value when the module is powered.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

REPOSITORY = Path(__file__).resolve().parents[1]
EMULATION = REPOSITORY / "firmware" / "emulation"
ARM_COMPILER = "arm-none-eabi-gcc"
REQUIRED_VARIABLE = "CELESTIA_EMULATION_REQUIRED"
IMAGE_VARIABLE = "CELESTIA_FIRMWARE_UF2"


def firmware_image() -> Path:
    """Return where the firmware image is expected (it may not exist)."""
    return Path(os.environ.get(IMAGE_VARIABLE, REPOSITORY / "build-fw" / "celestia-fw.uf2"))


def missing() -> str:
    """Return what the emulation lacks on this machine, or an empty string."""
    if shutil.which("node") is None:
        return "Node.js absent"
    if not (EMULATION / "node_modules" / "rp2040js").is_dir():
        return "rp2040js absent (npm ci dans firmware/emulation)"
    if shutil.which(ARM_COMPILER) is None:
        return f"{ARM_COMPILER} absent"
    if not firmware_image().is_file():
        return f"image du firmware absente ({firmware_image()})"
    return ""


def assemble_rom(folder: Path) -> Path:
    """Assemble the stand-in boot ROM (firmware/emulation/rom.S) into ``folder``."""
    elf = folder / "rom.elf"
    rom = folder / "rom.bin"
    subprocess.run(
        [ARM_COMPILER, "-mcpu=cortex-m0plus", "-mthumb", "-nostdlib", "-nostartfiles",
         "-Wl,-Ttext=0", "-Wl,--build-id=none", "-Wl,-e,_start", "-Wl,--no-warn-rwx-segments",
         "-o", str(elf), str(EMULATION / "rom.S")],
        check=True,
    )  # fmt: skip
    subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", str(elf), str(rom)], check=True)
    return rom


class EmulatedModule:
    """The emulated module, seen from the host as a serial port on the simulated clock."""

    def __init__(
        self, rom: Path, clock: list[int], mono0_ns: int, timeout_ns: int, **options: object
    ) -> None:
        self.clock = clock
        self.mono0_ns = mono0_ns
        self.timeout_ns = timeout_ns
        arguments = [f"--{name.replace('_', '-')}={value}" for name, value in options.items()]
        self.process = subprocess.Popen(
            ["node", str(EMULATION / "module.mjs"), f"--rom={rom}", f"--image={firmware_image()}",
             *arguments],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        )  # fmt: skip
        self.out: list[tuple[int, bytes]] = []
        """Lines that reached the host and were not read yet: (host counter, bytes)."""
        self.log: list[tuple[int, str]] = []
        """Every line the module sent: (module microseconds, text)."""
        self.written: list[bytes] = []
        self.pending = b""
        self.emulated_us = 0
        self.closed = False
        assert self.process.stdout is not None
        banner = self.process.stdout.readline()
        assert banner.rstrip().endswith("blocs"), banner

    def _ask(self, directive: str) -> Any:
        assert self.process.stdin is not None
        assert self.process.stdout is not None
        self.process.stdin.write(directive + "\n")
        self.process.stdin.flush()
        state: Any = None
        while True:
            line = self.process.stdout.readline().rstrip("\n")
            if line.startswith("> "):
                _, at, text = line.split(" ", 2)
                self.out.append((self.mono0_ns + int(at) * 1000, (text + "\r\n").encode("latin1")))
                self.log.append((int(at), text))
            elif line.startswith("= "):
                state = json.loads(line[2:])
            elif line.startswith("# "):
                self.emulated_us = int(line[2:])
                return state
            else:
                raise AssertionError(f"émulation : {line or 'arrêtée'}")

    def _catch_up(self) -> None:
        target = (self.clock[0] - self.mono0_ns) // 1000
        if target > self.emulated_us:
            self._ask(f"RUN {target}")

    def module_us(self) -> int:
        """Return the counter of the microcontroller at ``clock[0]``."""
        return (self.clock[0] - self.mono0_ns) // 1000

    def ask(self, directive: str) -> Any:
        """Bring the emulation to ``clock[0]``, then send it ``directive``."""
        self._catch_up()
        return self._ask(directive)

    def lines(self, prefix: str = "") -> list[str]:
        """Return the lines sent by the module up to ``clock[0]`` that start with ``prefix``."""
        self._catch_up()
        return [text for _, text in self.log if text.startswith(prefix)]

    @property
    def in_waiting(self) -> int:
        self._catch_up()
        return sum(len(data) for at, data in self.out if at <= self.clock[0])

    def read(self, size: int = 1) -> bytes:
        self._catch_up()
        if not self.out:
            self._ask(f"NEXT {self.timeout_ns // 1000}")
        if self.out and self.out[0][0] <= self.clock[0] + self.timeout_ns:
            at, data = self.out.pop(0)
            self.clock[0] = max(self.clock[0], at)
            return data
        self.clock[0] += self.timeout_ns
        return b""

    def write(self, data: bytes) -> int:
        self.written.append(data)
        self._catch_up()
        *lines, self.pending = (self.pending + data).split(b"\n")
        for raw in lines:
            self._ask("LINE " + raw.decode("latin1"))
        return len(data)

    def close(self) -> None:
        self.closed = True

    def stop(self) -> None:
        assert self.process.stdin is not None
        self.process.stdin.close()
        self.process.wait(timeout=10)
