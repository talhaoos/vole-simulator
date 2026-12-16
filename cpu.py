class CPU:
    def __init(self):
        self.registers = [0] * 16
        self.pc = 0
        self.ir = 0
    def fetch(self, memory):
        high = memory[self.pc]
        low = memory[self.pc + 1]
        self.ir = high * 256 + low
        self.pc += 2
    def decode(self):
        opcode = self.ir // 4096
        operand1 = (self.ir - (opcode * 4096) )// 256
        operand2 = (self.ir // 16) % 16
        operand3 = self.ir % 16
        return (opcode , operand1 , operand2 , operand3)
    def execute(self):
        (opcode , operand1 , operand2 , operand3) = self.decode()
        match opcode:
            case 4:
                self.registers[operand3] = self.registers[operand2]
            case 5:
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
                    value // 2
                    value += last_bit * 128
                    operand -= 1
                self.registers[operand1] = value
            
                
        