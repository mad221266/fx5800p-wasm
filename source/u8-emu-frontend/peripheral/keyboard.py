class Keyboard:
	def __init__(self, sim):
		self.sim = sim

		# placeholder
		self.sim.sim.register_sfr(0x41, 4 if self.sim.sim.c_config.hwid == 2 else 6)
		self.sim.sim.sfr[0x50] = self.sim.sim.c_config.pd_value

	def check(self):
		if not self.sim.sim.sfr[0x46] and self.sim.factory_test:
			self.sim.sim.sfr[0x40] = 0b11100111
			return

		ki = 0xff
		if len(self.sim.keys_pressed) > 0:
			ko = self.sim.sim.sfr[0x44] ^ 0xff if self.sim.ko_mode else self.sim.sim.sfr[0x46]

			try:
				for val in self.sim.keys_pressed:
					if val == None: continue
					if ko & (1 << val[1]): ki &= ~(1 << val[0])
			except RuntimeError: pass

		self.sim.sim.sfr[0x40] = ki
