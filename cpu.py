from float8 import add_float8


class CPU:
    def __init__(self, memory=None, start=0, trace=False, step_limit=1000, memory_handler=None):
        self.memory = memory
        self.registers = [0] * 16
        self.pc = start & 0xFF
        self.ir = 0
        self.running = True
        self.stop_reason = ""
        self.steps = 0
        self.overflow = False
        self.trace_enabled = trace
        self.step_limit = step_limit
        self.memory_handler = memory_handler
        self.trace_lines = []
        self.output_lines = []
        self.stop_pc = self.pc

    def fetch(self, memory):
        high = memory[self.pc]
        low = memory[(self.pc + 1) % 256]
        self.ir = high * 256 + low
        self.pc = (self.pc + 2) % 256

    def decode(self):
        opcode = self.ir // 4096
        operand1 = (self.ir - (opcode * 4096)) // 256
        operand2 = (self.ir // 16) % 16
        operand3 = self.ir % 16
        return (opcode, operand1, operand2, operand3)

    def execute(self, memory):
        (opcode, operand1, operand2, operand3) = self.decode()
        self.steps += 1
        self.overflow = False

        # Rol A komutlari: 1, 2, 3, D (13), E (14), F (15)
        if opcode in (1, 2, 3, 13, 14, 15):
            if self.memory_handler is None:
                self.running = False
                self.stop_reason = "INVALID INSTRUCTION"
                return None
            try:
                effect = self.memory_handler(self.ir, self.registers, memory)
                if effect and effect.output_lines:
                    self.output_lines.extend(effect.output_lines)
                return effect
            except Exception:
                self.running = False
                self.stop_reason = "INVALID INSTRUCTION"
                return None

        match opcode:
            case 4:
                if operand1 != 0:
                    self.running = False
                    self.stop_reason = "INVALID INSTRUCTION"
                    return None
                self.registers[operand3] = self.registers[operand2]
            case 5:
                a = self.registers[operand2]
                b = self.registers[operand3]
                if a > 127:
                    a -= 256
                if b > 127:
                    b -= 256
                total = a + b
                if total > 127 or total < -128:
                    self.overflow = True
                self.registers[operand1] = (self.registers[operand2] + self.registers[operand3]) % 256
            case 6:
                res, float_ovf = add_float8(self.registers[operand2], self.registers[operand3])
                if float_ovf:
                    self.running = False
                    self.stop_reason = "FLOAT OVERFLOW"
                    return None
                self.registers[operand1] = res
            case 7:
                self.registers[operand1] = self.registers[operand2] | self.registers[operand3]
            case 8:
                self.registers[operand1] = self.registers[operand2] & self.registers[operand3]
            case 9:
                self.registers[operand1] = self.registers[operand2] ^ self.registers[operand3]
            case 10:
                if operand2 != 0:
                    self.running = False
                    self.stop_reason = "INVALID INSTRUCTION"
                    return None
                value = self.registers[operand1]
                rot = operand3
                while rot > 0:
                    last_bit = value % 2
                    value //= 2
                    value += last_bit * 128
                    rot -= 1
                self.registers[operand1] = value
            case 11:
                if self.registers[operand1] == self.registers[0]:
                    self.pc = operand2 * 16 + operand3
            case 12:
                self.running = False
                self.stop_reason = "HALT"
            case _:
                self.running = False
                self.stop_reason = "INVALID INSTRUCTION"
        return None

    def run(self, memory=None, trace=None):
        mem = memory if memory is not None else self.memory
        use_trace = trace if trace is not None else self.trace_enabled

        while self.running and self.steps < self.step_limit:
            old_pc = self.pc
            self.stop_pc = old_pc
            old_registers = self.registers.copy()
            old_memory = [mem[i] for i in range(256)]

            self.fetch(mem)
            instruction = self.disassemble()
            effect = self.execute(mem)

            changes = []
            if self.pc != (old_pc + 2) % 256:
                changes.append(f"PC={self.pc:02X}")
            for i in range(16):
                if old_registers[i] != self.registers[i]:
                    changes.append(f"R{i:X}={self.registers[i]:02X}")
            for i in range(256):
                if old_memory[i] != mem[i]:
                    changes.append(f"[{i:02X}]={mem[i]:02X}")
            if self.overflow:
                changes.append("OVERFLOW")
            if effect and effect.output_lines:
                for out in effect.output_lines:
                    shown = out if out.isprintable() else repr(out)
                    changes.append(f"output: {shown}")

            if use_trace:
                effect_str = ", ".join(changes) if changes else "-"
                trace_line = f"  {self.steps:<4} {old_pc:02X} {self.ir:04X}  {instruction:<22} {effect_str}"
                self.trace_lines.append(trace_line)

        if self.steps >= self.step_limit and self.running:
            self.running = False
            self.stop_reason = "STEP LIMIT REACHED"

        return {
            "registers": self.registers,
            "stop_pc": self.stop_pc,
            "output_lines": self.output_lines,
            "trace_lines": self.trace_lines,
            "stop_reason": self.stop_reason,
            "steps": self.steps,
        }

    def disassemble(self):
        (opcode, operand1, operand2, operand3) = self.decode()
        match opcode:
            case 1:
                return f"LOAD R{operand1:X} <- [{operand2:X}{operand3:X}]"
            case 2:
                return f"LOAD R{operand1:X} <- {operand2:X}{operand3:X}"
            case 3:
                return f"STORE [{operand2:X}{operand3:X}] <- R{operand1:X}"
            case 4:
                return f"MOVE R{operand3:X} <- R{operand2:X}"
            case 5:
                return f"ADD R{operand1:X} <- R{operand2:X} + R{operand3:X}"
            case 6:
                return f"FLOAT ADD R{operand1:X} <- R{operand2:X} + R{operand3:X}"
            case 7:
                return f"OR R{operand1:X} <- R{operand2:X} | R{operand3:X}"
            case 8:
                return f"AND R{operand1:X} <- R{operand2:X} & R{operand3:X}"
            case 9:
                return f"XOR R{operand1:X} <- R{operand2:X} ^ R{operand3:X}"
            case 10:
                return f"ROTATE R{operand1:X} RIGHT {operand3:X}"
            case 11:
                return f"JUMP {operand2:X}{operand3:X} IF R{operand1:X}==R0"
            case 12:
                return "HALT"
            case 13:
                return f"LOAD R{operand1:X} <- [R{operand3:X}]"
            case 14:
                return f"STORE [R{operand3:X}] <- R{operand1:X}"
            case 15:
                return f"OUT R{operand1:X} MODE {operand3:X}"
            case _:
                return "INVALID INSTRUCTION"