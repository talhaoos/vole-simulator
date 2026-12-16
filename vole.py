"""Role A command-line entry point."""

import argparse
import re
import sys

from memory import InstructionError, ProgramLoadError, execute_memory_instruction, load_program


def hex_address(text):
    if re.fullmatch(r"[0-9a-fA-F]{2}", text) is None:
        raise argparse.ArgumentTypeError("address must contain exactly two hex digits (00-FF)")
    return int(text, 16)


def build_parser():
    parser = argparse.ArgumentParser(description="Vole machine simulator", allow_abbrev=False)
    parser.add_argument("program", help="program text file")
    parser.add_argument("--trace", action="store_true", help="display instruction trace")
    parser.add_argument("--start", type=hex_address, default=0, metavar="XY")
    return parser


def render_result(result, memory, trace=False):
    """Formatting is centralized so the reference video's layout can be applied."""
    registers = result["registers"]
    stop_pc = result["stop_pc"]
    if len(registers) != 16 or any(not isinstance(x, int) or not 0 <= x <= 255 for x in registers):
        raise ValueError("CPU returned invalid registers")
    if not isinstance(stop_pc, int) or not 0 <= stop_pc <= 255:
        raise ValueError("CPU returned an invalid stopping address")

    lines = ["OUTPUT:"]
    lines.extend(f"  {line}" for line in result["output_lines"])
    if trace:
        lines.append("TRACE:")
        lines.append("  STEP PC IR    INSTRUCTION            EFFECT")
        lines.extend(result["trace_lines"])

    lines.append("FINAL STATE:")
    stop = f'  {result["stop_reason"]} at PC={stop_pc:02X}'
    if "steps" in result:
        stop += f' after {result["steps"]} steps'
    lines.append(stop)
    for first in (0, 8):
        row = [f"R{r:X}={registers[r]:02X}" for r in range(first, first + 8)]
        lines.append("  " + " ".join(row))
    changes = [f"[{addr:02X}]={new:02X}" for addr, old, new in memory.changed_cells()]
    lines.append("  Changed memory: " + (" ".join(changes) or "none"))
    return "\n".join(lines)


def main(argv=None, cpu_class=None):
    args = build_parser().parse_args(argv)
    try:
        memory = load_program(args.program)
    except ProgramLoadError as error:
        print("LOAD ERRORS:")
        for message in error.errors:
            print(f"  {message}")
        print(f"{len(error.errors)} error(s) found. Program not run.")
        return 1

    if cpu_class is None:
        try:
            from cpu import CPU as cpu_class
        except ImportError as error:
            print(f"Cannot load the team CPU: {error}", file=sys.stderr)
            print("For an isolated role A check, use python3 kontrol.py instead of vole.py.",
                  file=sys.stderr)
            return 2

    try:
        cpu = cpu_class(
            memory=memory,
            start=args.start,
            trace=args.trace,
            step_limit=1000,
            memory_handler=execute_memory_instruction,
        )
        result = cpu.run()
        print(render_result(result, memory, trace=args.trace))
        return 0 if result["stop_reason"] == "HALT" else 1
    except InstructionError as error:
        print(f"INTEGRATION ERROR: CPU must catch instruction errors and return a final state: {error}")
        return 2
    except Exception as error:
        # The user-facing CLI never emits an unhandled traceback.
        print(f"SIMULATOR ERROR: {type(error).__name__}: {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
