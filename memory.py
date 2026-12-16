"""Role A: byte memory, program loader, and instructions 1/2/3/D/E/F.

All values and addresses in the public API are integers, not hex strings.
"""

from dataclasses import dataclass
from pathlib import Path
import re


class ProgramLoadError(ValueError):
    def __init__(self, errors):
        self.errors = tuple(errors)
        super().__init__("\n".join(self.errors))


class InstructionError(ValueError):
    """The CPU must stop at the current instruction when this is raised."""


def _byte(value, name="value"):
    if not isinstance(value, int) or not 0 <= value <= 255:
        raise ValueError(f"{name} must be an integer from 0 to 255")
    return value


class Memory:
    def __init__(self):
        self._cells = bytearray(256)
        self._initial = bytes(self._cells)

    def __len__(self):
        return 256

    def read(self, address):
        return self._cells[_byte(address, "address")]

    def write(self, address, value):
        self._cells[_byte(address, "address")] = _byte(value)

    def __getitem__(self, address):
        return self.read(address)

    def __setitem__(self, address, value):
        self.write(address, value)

    def read_word(self, address):
        """Fetch from live memory, including the FF -> 00 byte boundary."""
        address = _byte(address, "address")
        return (self.read(address) << 8) | self.read((address + 1) & 0xFF)

    def mark_initial(self):
        """Call after loading, before execution."""
        self._initial = bytes(self._cells)

    def changed_cells(self):
        """Return (address, loaded_value, final_value), in address order."""
        return [
            (address, before, after)
            for address, (before, after) in enumerate(zip(self._initial, self._cells))
            if before != after
        ]


_RECORD = re.compile(r"([0-9a-fA-F]{2})\s*:\s*([0-9a-fA-F]{2}|[0-9a-fA-F]{4})")


def load_program(path):
    """Validate every line before committing any bytes to a new Memory.

    Empty/comment-only lines are allowed. Later records overwrite earlier
    records at the same address. A two-byte record cannot extend beyond FF.
    """
    try:
        source = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError, ValueError) as error:
        raise ProgramLoadError([f"Cannot read program file: {error}"]) from None

    errors = []
    records = []
    for line_number, raw_line in enumerate(source.splitlines(), 1):
        text = raw_line.split(";", 1)[0].strip()
        if not text:
            continue
        match = _RECORD.fullmatch(text)
        if match is None:
            address, colon, value = text.partition(":")
            if not colon:
                reason = "missing ':' in"
            elif not re.fullmatch(r"[0-9a-fA-F]{2}", address.strip()):
                reason = "invalid hex address"
            elif not re.fullmatch(r"[0-9a-fA-F]+", value.strip()):
                reason = "invalid hex value"
            else:
                reason = "expected 2 or 4 hex digits in"
            errors.append(f"Line {line_number}: {reason} '{text}'")
            continue
        address_text, value_text = match.groups()
        address = int(address_text, 16)
        values = bytes.fromhex(value_text)
        if address + len(values) > 256:
            errors.append(f"Line {line_number}: record extends beyond address FF")
            continue
        records.append((address, values))

    if errors:
        raise ProgramLoadError(errors)

    memory = Memory()
    for address, values in records:
        for offset, value in enumerate(values):
            memory.write(address + offset, value)
    memory.mark_initial()
    return memory


@dataclass(frozen=True)
class InstructionEffect:
    description: str
    changes: tuple = ()
    output_lines: tuple = ()


def _display_float8(value):
    """Decode solely for F/X=3 output; opcode 6 belongs to float8.py."""
    sign = -1 if value & 0x80 else 1
    exponent = ((value >> 4) & 0x07) - 4
    mantissa = value & 0x0F
    number = sign * (mantissa / 16) * (2 ** exponent)
    return str(float(number)) if mantissa else "0.0"


def format_output(value, mode):
    value = _byte(value)
    if mode == 0:
        return f"{value:02X}"
    if mode == 1:
        return str(value if value < 128 else value - 256)
    if mode == 2:
        if value > 127:
            raise InstructionError("INVALID ASCII VALUE")
        return chr(value)
    if mode == 3:
        return _display_float8(value)
    raise InstructionError("INVALID OUTPUT MODE")


def execute_memory_instruction(instruction, registers, memory):
    """CPU callback. Return None for instructions assigned to roles B/C.

    On success, this mutates registers/memory and returns an InstructionEffect.
    The CPU appends effect.output_lines and uses description/changes in trace.
    This function never fetches instructions or advances PC.
    """
    if not isinstance(instruction, int) or not 0 <= instruction <= 0xFFFF:
        raise InstructionError("INVALID INSTRUCTION")
    opcode = instruction >> 12
    if opcode not in (1, 2, 3, 0xD, 0xE, 0xF):
        return None
    if len(registers) != 16:
        raise ValueError("CPU must provide exactly 16 registers")
    r = (instruction >> 8) & 0xF
    xy = instruction & 0xFF
    middle = (instruction >> 4) & 0xF
    low = instruction & 0xF
    if opcode in (0xD, 0xE, 0xF) and middle != 0:
        raise InstructionError("INVALID INSTRUCTION")

    if opcode in (1, 2, 0xD):
        if opcode == 1:
            value = memory.read(xy)
            description = f"LOAD R{r:X} <- [{xy:02X}]"
        elif opcode == 2:
            value = xy
            description = f"LOAD R{r:X} <- {xy:02X}"
        else:
            address = _byte(registers[low], "address register")
            value = memory.read(address)
            description = f"LOAD R{r:X} <- [R{low:X}]"
        registers[r] = value
        return InstructionEffect(description, (f"R{r:X}={value:02X}",))

    if opcode in (3, 0xE):
        address = xy if opcode == 3 else _byte(registers[low], "address register")
        value = _byte(registers[r], "register")
        memory.write(address, value)
        target = f"[{address:02X}]" if opcode == 3 else f"[R{low:X}]"
        return InstructionEffect(
            f"STORE {target} <- R{r:X}",
            (f"[{address:02X}]={value:02X}",),
        )

    value = _byte(registers[r], "register")
    output = format_output(value, low)
    mode = ("hex", "signed", "character", "float")[low]
    # Escape control characters in TRACE only, keeping one line per step.
    shown = output if output.isprintable() else repr(output)
    return InstructionEffect(f"OUT R{r:X} as {mode}", (f"output: {shown}",), (output,))
