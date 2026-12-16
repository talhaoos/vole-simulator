class CPU:
    def __init__(self):
        self.registers = [0] * 16
        self.pc = 0
        self.ir = 0
        self.running = True
        self.stop_reason = ""
        self.steps = 0
        self.overflow = False
        self.trace = []
        self.stop_pc = 0
    def fetch(self, memory):
        high = memory[self.pc]
        low = memory[(self.pc + 1) % 256]
        self.ir = high * 256 + low
        self.pc = (self.pc + 2) % 256
    def decode(self):
        opcode = self.ir // 4096
        operand1 = (self.ir - (opcode * 4096) )// 256
        operand2 = (self.ir // 16) % 16
        operand3 = self.ir % 16
        return (opcode , operand1 , operand2 , operand3)
    def execute(self):
        (opcode , operand1 , operand2 , operand3) = self.decode()
        self.steps += 1
        self.overflow = False
        match opcode:
            case 4:
                self.registers[operand3] = self.registers[operand2]
            case 5:
                a = self.registers[operand2]
                b =  self.registers[operand3]
                if a > 127:
                    a -= 256
                if b > 127:
                    b -= 256
                total = a + b
                if total > 127 or total < -128:
                    self.overflow = True
                self.registers[operand1] = self.registers[operand2] + self.registers[operand3]
                self.registers[operand1] = self.registers[operand1] % 256
                
            case 7:
                self.registers[operand1] = self.registers[operand2] | self.registers[operand3]
            case 8:
                self.registers[operand1] = self.registers[operand2] & self.registers[operand3]
            case 9:
                self.registers[operand1] = self.registers[operand2] ^ self.registers[operand3]
            case 10:
                value = self.registers[operand1]
                while operand3 > 0:
                    last_bit = value % 2
                    value //= 2
                    value += last_bit * 128
                    operand3 -= 1
                self.registers[operand1] = value
            case 11:
                if self.registers[operand1] == self.registers[0]:
                    self.pc = operand2 * 16 + operand3
            case 12:
                self.running = False
                self.stop_reason = "HALT"
            case 0:
                self.running = False
                self.stop_reason = "INVALID INSTRUCTION"
    def run(self, memory, trace=False):
        while self.running == True and self.steps < 1000:
            old_pc = self.pc
            self.stop_pc = old_pc
            old_registers = self.registers.copy()
            old_memory = memory.copy()
            self.fetch(memory)
            instruction = self.disassemble()
            self.execute()
            changes = []
            if self.pc != (old_pc + 2) % 256:
                changes.append(f"PC = {self.pc:02x}")
            for i in range(16):
                if old_registers[i] != self.registers[i]:
                    changes.append(f"R{i:X} = {self.registers[i]:02X}")
            for i in range(256):
                if old_memory[i] != memory[i]:
                    changes.append(f"MEMORY[{i:02X}] = {memory[i]:02X}")
            if self.overflow == True:
                changes.append(f"OVERFLOW")
            trace_line = f"STEP {self.steps} PC = {old_pc:02X} IR = {self.ir:04X} {instruction}"
            trace_line += " | " + " , ".join(changes)
            if trace == True:
               self.trace.append(trace_line)
        if self.steps == 1000 and self.running == True:
            self.running = False
            self.stop_reason = "STEP LIMIT REACHED"
    def disassemble(self):
        (opcode, operand1, operand2, operand3) = self.decode()
        match opcode:
            case 4:
                return f"MOVE R{operand3} <- R{operand2}"
            case 5:
                return f"ADD R{operand1} <- R{operand2} + R{operand3}"
            case 7:
                return f"OR R{operand1} <- R{operand2} | R{operand3}"
            case 8:
                return f"AND R{operand1} <- R{operand2} & R{operand3}"
            case 9:
                return f"XOR R{operand1} <- R{operand2} ^ R{operand3}"
            case 10:
                return f"ROTATE R{operand1} RIGHT {operand3} TIMES"
            case 11:
                return f"JUMP TO {operand2 :X}{operand3 :X} IF R{operand1 :X} == R0"
            case 12:
                return "HALT"
            case 0:
                return "INVALID INSTRUCTION"
            case 1:
                return f"LOAD R{operand1} <- MEMORY[{operand2 :X}{operand3 :X}]"
            case 2:
                return f"LOAD R{operand1} <- {operand2 :X}{operand3 :X}"
            case 3:
                return f"STORE MEMORY[{operand2 :X}{operand3 :X}] <- R{operand1}"
            case 6:
                return f"FLOAT ADD R{operand1} <- R{operand2} + R{operand3}"
            case 13:
                return f"INDIRECT LOAD R{operand1} <- MEMORY[R{operand3}]"
            case 14:
                return f"INDIRECT STORE MEMORY[R{operand3}] <- R{operand1}"
            case 15:
                return f"OUTPUT R{operand1} MODE {operand3}"