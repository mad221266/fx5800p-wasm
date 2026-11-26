import tkinter as tk
import tkinter.ttk as ttk
import tkinter.font
import functools

class RegDisplay(tk.Toplevel):
	def __init__(self, sim, fg = None, bg = None, font = None):
		super(RegDisplay, self).__init__()
		self.sim = sim
		
		self.withdraw()
		self.geometry('400x800')
		self.title('Register display')
		self.protocol('WM_DELETE_WINDOW', self.withdraw)
		self['bg'] = bg

		self.info_label = tk.Label(self, font = font, fg = fg, bg = bg, justify = 'left', anchor = 'nw')
		self.info_label.pack(side = 'left', fill = 'both')

	@staticmethod
	@functools.lru_cache
	def fmt_x(val): return 'x' if int(val) else ' '

	def open(self):
		self.deiconify()
		self.print_regs()

	def print_regs(self):
		try: wm_state = self.wm_state()
		except Exception: return

		regs = self.sim.sim.regs
		last_swi = self.sim.sim.core.last_swi
		ins, ins_len = self.sim.decode_instruction()

		csr = regs.csr
		pc = regs.pc
		sp = regs.sp
		psw = regs.psw
		psw_f = format(psw, '08b')
		label = self.sim.get_instruction_label((csr << 16) + pc)
		nl = '\n'

		if wm_state == 'normal': self.info_label['text'] = f'''\
=== REGISTERS ===

General registers:
R0   R1   R2   R3   R4   R5   R6   R7
''' + '   '.join(f'{regs.gp[i]:02X}' for i in range(8)) + f'''
 
R8   R9   R10  R11  R12  R13  R14  R15
''' + '   '.join(f'{regs.gp[8+i]:02X}' for i in range(8)) + f'''

Control registers:
CSR:PC          {self.sim.get_addr_label(csr, pc)}
Previous CSR:PC {self.sim.prev_csr_pc} -- Prev. Prev.: {self.sim.prev_prev_csr_pc}
Opcode          ''' + ''.join(format(self.sim.read_cmem((pc + i*2) & 0xfffe, csr), '04X') for i in range(ins_len // 2)) + f'''
Instruction     {ins}
SP              {sp:04X}H
Words @ SP      ''' + ' '.join(format(self.sim.read_dmem(sp + i, 2), '04X') for i in range(0, 8, 2)) + f'''
                ''' + ' '.join(format(self.sim.read_dmem(sp + i, 2), '04X') for i in range(8, 16, 2)) + f'''
DSR:EA          {regs.dsr:02X}:{regs.ea:04X}H

                   C Z S OV MIE HC ELEVEL
PSW             {psw:02X} {self.fmt_x(psw_f[0])} {self.fmt_x(psw_f[1])} {self.fmt_x(psw_f[2])}  {self.fmt_x(psw_f[3])}  {self.fmt_x(psw_f[4])}   {self.fmt_x(psw_f[5])} {psw_f[6:]} ({int(psw_f[6:], 2)})

LCSR:LR         {self.sim.get_addr_label(regs.lcsr, regs.lr)}
ECSR1:ELR1      {self.sim.get_addr_label(regs.ecsr[0], regs.elr[0])}
ECSR2:ELR2      {self.sim.get_addr_label(regs.ecsr[1], regs.elr[1])}
ECSR3:ELR3      {self.sim.get_addr_label(regs.ecsr[2], regs.elr[2])}

EPSW1           {regs.epsw[0]:02X}
EPSW2           {regs.epsw[1]:02X}
EPSW3           {regs.epsw[2]:02X}

Other information:
STOP acceptor            1 [{'x' if self.sim.standby.stop_accept[0] else ' '}]  2 [{'x' if self.sim.standby.stop_accept[1] else ' '}]
STOP mode                [{'x' if self.sim.standby.stop_mode else ' '}]
Shutdown acceptor        [{'x' if self.sim.shutdown_accept else ' '}]
Shutdown state           [{'x' if self.sim.shutdown else ' '}]
Last SWI value           {last_swi if last_swi < 0x40 else 'None'}\
{nl+'Flash mode               ' + str(self.sim.sim.c_config.flash_mode) if self.sim.sim.c_config.hwid == 2 and self.sim.is_5800p else ''}\
{nl+'Counts until next WDTINT ' + str(self.sim.wdt.counter) if self.sim.sim.c_config.hwid == 6 else ''}\
{(nl+'Instructions per second  ' + (format(self.sim.ips, '.1f') if self.sim.ips is not None and not self.sim.single_step else 'None') if self.sim.enable_ips else '')}\
'''

class CallStackDisplay(tk.Toplevel):
	def __init__(self, sim, fg = None, bg = None, font = None):
		super(CallStackDisplay, self).__init__()
		self.sim = sim
		
		self.withdraw()
		self.geometry('400x800')
		self.title('Call stack display')
		self.protocol('WM_DELETE_WINDOW', self.withdraw)
		self['bg'] = bg

		self.info_label = tk.Label(self, font = font, fg = fg, bg = bg, justify = 'left', anchor = 'nw')
		self.info_label.pack(side = 'left', fill = 'both')

	def open(self):
		self.deiconify()
		self.print_regs()

	def print_regs(self):
		try: wm_state = self.wm_state()
		except Exception: return

		regs = self.sim.sim.core.regs

		nl = '\n'


		if wm_state == 'normal':
			a = []
			for j in range(len(self.sim.call_trace)):
				i = self.sim.call_trace[j]
				a.append(f'#{j}{nl}Function address  {self.sim.get_addr_label(i[0] >> 16, i[0] & 0xfffe)}{nl}Return address    {self.sim.get_addr_label(i[1] >> 16, i[1] & 0xfffe)}{nl*2}')

			self.info_label['text'] = f'''\
=== CALL STACK === ({len(self.sim.call_trace)} calls)
{''.join(a)}
'''

class Debugger(tk.Toplevel):
	def __init__(self, sim):
		super(Debugger, self).__init__()
		self.sim = sim

		mono_font = tk.font.nametofont('TkFixedFont')
		bold_mono = mono_font.copy()
		bold_mono.configure(weight = 'bold')

		self.disas_hi = 17

		self.withdraw()
		self.geometry('1200x600')
		self.resizable(False, False)
		self.title('Debugger')
		self.protocol('WM_DELETE_WINDOW', self.withdraw)

		self.bind('<F7>', lambda x: self.sim.set_step())
		self.bind('<F8>', lambda x: self.sim.set_step_over())
		self.bind('<F9>', lambda x: self.sim.set_single_step(False))

		self.vh_reg = self.register(self.sim.validate_hex)

		f_disas = tk.Frame(self, width = 800, height = 300)
		f_disas.grid(row = 0, column = 0, sticky = 'nsew')
		f_disas.pack_propagate(False)
		ttk.Label(f_disas, text = 'Disassembly').pack()
		self.disas = tk.Text(f_disas, state = 'disabled', height = self.disas_hi)
		self.disas.tag_config('curins', foreground = 'blue', font = bold_mono)
		self.disas.tag_config('comment', foreground = 'darkgray')
		self.disas.pack(fill = 'x')

		f_regs = tk.Frame(self, width = 800, height = 300)
		f_regs.grid(row = 1, column = 0, sticky = 'nsew')
		f_regs.pack_propagate(False)
		f_stepbuttons = tk.Frame(f_regs)
		self.buttons = (
			ttk.Button(f_stepbuttons, text = 'Run [F9]', command = lambda: self.sim.set_single_step(False)),
			ttk.Button(f_stepbuttons, text = 'Step Into [F7]', command = self.sim.set_step),
			ttk.Button(f_stepbuttons, text = 'Step Over [F8]', command = self.sim.set_step_over),
		)
		self.button_enabled = False
		for button in self.buttons: button.pack(side = 'left')
		f_stepbuttons.pack()

		r_frame_outer = tk.Frame(f_regs)
		r_frame = []; self.r_entry = []; self.r = []
		for i in range(16):
			r_frame.append(tk.Frame(r_frame_outer))
			self.r.append(tk.StringVar())
			self.r_entry.append(ttk.Entry(r_frame[i], width = 3, state = 'readonly', textvariable = self.r[i], validatecommand = (self.vh_reg, '%S', '%P', '%d', range(0x10))))
			self.r_entry[i].bind('<FocusOut>', lambda e, x = i: self.setvar(f'r{x}'))
			self.r_entry[i].pack()
			ttk.Label(r_frame[i], text = f'R{i}').pack(side = 'bottom')
			r_frame[i].pack(side = 'left', expand = True)
		r_frame_outer.pack(fill = 'x')
		
		sde_frame_outer = tk.Frame(f_regs)
		sp_frame = tk.Frame(sde_frame_outer)
		self.sp = tk.StringVar()
		self.sp_entry = ttk.Entry(sp_frame, width = 5, state = 'readonly', textvariable = self.sp, validatecommand = (self.vh_reg, '%S', '%P', '%d', range(0, 0xfffe, 2) if self.sim.sim.core.u16_mode else range(0x10000)))
		self.sp_entry.bind('<FocusOut>', lambda e: self.setvar('sp'))
		ttk.Label(sp_frame, text = 'SP ').pack(side = 'left')
		self.sp_entry.pack(side = 'right')
		sp_frame.pack(side = 'left', expand = True)
		dsr_frame = tk.Frame(sde_frame_outer)
		self.dsr = tk.StringVar()
		self.dsr_entry = ttk.Entry(dsr_frame, width = 3, state = 'readonly', textvariable = self.dsr, validatecommand = (self.vh_reg, '%S', '%P', '%d', range(0x100)))
		self.dsr_entry.bind('<FocusOut>', lambda e: self.setvar('dsr'))
		ttk.Label(dsr_frame, text = 'DSR ').pack(side = 'left')
		self.dsr_entry.pack(side = 'right')
		dsr_frame.pack(side = 'left', expand = True)
		ea_frame = tk.Frame(sde_frame_outer)
		self.ea = tk.StringVar()
		self.ea_entry = ttk.Entry(ea_frame, width = 5, state = 'readonly', textvariable = self.ea, validatecommand = (self.vh_reg, '%S', '%P', '%d', range(0x10)))
		self.ea_entry.bind('<FocusOut>', lambda e: self.setvar('ea'))
		ttk.Label(ea_frame, text = 'EA ').pack(side = 'left')
		self.ea_entry.pack(side = 'right')
		ea_frame.pack(side = 'left', expand = True)
		sde_frame_outer.pack(fill = 'x')

		psw_frame_outer = tk.Frame(f_regs)
		psw_frame = tk.Frame(psw_frame_outer)
		self.psw = tk.StringVar()
		self.psw_entry = ttk.Entry(psw_frame, width = 3, state = 'readonly', textvariable = self.psw)
		ttk.Label(psw_frame, text = 'PSW ').pack(side = 'left')
		self.psw_entry.pack(side = 'right')
		psw_frame.pack(side = 'left', expand = True)
		c_frame = tk.Frame(psw_frame_outer)
		self.c_flag = tk.BooleanVar()
		self.c_checkbox = ttk.Checkbutton(c_frame, text = 'C', variable = self.c_flag, command = lambda: self.setvar('c'))
		self.c_checkbox.state(['disabled'])
		self.c_checkbox.pack()
		c_frame.pack(side = 'left', expand = True)
		z_frame = tk.Frame(psw_frame_outer)
		self.z_flag = tk.BooleanVar()
		self.z_checkbox = ttk.Checkbutton(z_frame, text = 'Z', variable = self.z_flag, command = lambda: self.setvar('z'))
		self.z_checkbox.state(['disabled'])
		self.z_checkbox.pack()
		z_frame.pack(side = 'left', expand = True)
		s_frame = tk.Frame(psw_frame_outer)
		self.s_flag = tk.BooleanVar()
		self.s_checkbox = ttk.Checkbutton(s_frame, text = 'S', variable = self.s_flag, command = lambda: self.setvar('s'))
		self.s_checkbox.state(['disabled'])
		self.s_checkbox.pack()
		s_frame.pack(side = 'left', expand = True)
		ov_frame = tk.Frame(psw_frame_outer)
		self.ov_flag = tk.BooleanVar()
		self.ov_checkbox = ttk.Checkbutton(ov_frame, text = 'OV', variable = self.ov_flag, command = lambda: self.setvar('ov'))
		self.ov_checkbox.state(['disabled'])
		self.ov_checkbox.pack()
		ov_frame.pack(side = 'left', expand = True)
		mie_frame = tk.Frame(psw_frame_outer)
		self.mie_flag = tk.BooleanVar()
		self.mie_checkbox = ttk.Checkbutton(mie_frame, text = 'MIE', variable = self.mie_flag, command = lambda: self.setvar('mie'))
		self.mie_checkbox.state(['disabled'])
		self.mie_checkbox.pack()
		mie_frame.pack(side = 'left', expand = True)
		hc_frame = tk.Frame(psw_frame_outer)
		self.hc_flag = tk.BooleanVar()
		self.hc_checkbox = ttk.Checkbutton(hc_frame, text = 'HC', variable = self.hc_flag, command = lambda: self.setvar('hc'))
		self.hc_checkbox.state(['disabled'])
		self.hc_checkbox.pack()
		hc_frame.pack(side = 'left', expand = True)
		elevel_frame = tk.Frame(psw_frame_outer)
		self.elevel = tk.StringVar()
		self.elevel_entry = ttk.Entry(elevel_frame, width = 2, state = 'readonly', textvariable = self.elevel, validatecommand = (self.vh_reg, '%S', '%P', '%d', range(4)))
		self.elevel_entry.bind('<FocusOut>', lambda e: self.setvar('elevel'))
		ttk.Label(elevel_frame, text = 'ELEVEL ').pack(side = 'left')
		self.elevel_entry.pack(side = 'right')
		elevel_frame.pack(side = 'left', expand = True)
		psw_frame_outer.pack(fill = 'x')

		lr_frame_outer = tk.Frame(f_regs)
		lr_frame = []; self.lcsr_entry = []; self.lr_entry = []; self.lcsr = []; self.lr = []
		for i in range(4):
			lr_frame.append(tk.Frame(lr_frame_outer))
			self.lcsr.append(tk.StringVar())
			self.lr.append(tk.StringVar())
			ttk.Label(lr_frame[i], text = f'ECSR{i}:ELR{i} ' if i > 0 else 'LCSR:LR ').pack(side = 'left')
			self.lcsr_entry.append(ttk.Entry(lr_frame[i], width = 2, state = 'readonly', textvariable = self.lcsr[i]))
			self.lcsr_entry[i].bind('<FocusOut>', lambda e, x = i: self.setvar(f'ecsr{x}'))
			self.lcsr_entry[i].pack(side = 'left')
			ttk.Label(lr_frame[i], text = ':').pack(side = 'left')
			self.lr_entry.append(ttk.Entry(lr_frame[i], width = 5, state = 'readonly', textvariable = self.lr[i]))
			self.lr_entry[i].bind('<FocusOut>', lambda e, x = i: self.setvar(f'elr{x}'))
			self.lr_entry[i].pack(side = 'left')
			lr_frame[i].pack(side = 'left', expand = True)
		lr_frame_outer.pack(fill = 'x')

		epsw_frame_outer = tk.Frame(f_regs)
		epsw_frame = [None]; self.epsw_entry = [None]; self.epsw = [None]
		for i in range(1, 4):
			epsw_frame.append(tk.Frame(epsw_frame_outer))
			self.epsw.append(tk.StringVar())
			ttk.Label(epsw_frame[i], text = f'EPSW{i} ').pack(side = 'left')
			self.epsw_entry.append(ttk.Entry(epsw_frame[i], width = 3, state = 'readonly', textvariable = self.epsw[i]))
			self.epsw_entry[i].bind('<FocusOut>', lambda e, x = i: self.setvar(f'epsw{x}'))
			self.epsw_entry[i].pack(side = 'left')
			epsw_frame[i].pack(side = 'left', expand = True)
		epsw_frame_outer.pack(fill = 'x')

		f_call = tk.Frame(self, width = 400, height = 300)
		f_call.grid(row = 0, column = 1, sticky = 'we')
		f_call.pack_propagate(False)
		ttk.Label(f_call, text = 'Call stack', justify = 'center').pack()
		self.call_stack = tk.Text(f_call, state = 'disabled')
		scroll = tk.Scrollbar(f_call, orient = 'vertical', command = self.call_stack.yview)
		self.call_stack.configure(yscrollcommand = scroll.set)
		scroll.pack(side = 'right', fill = 'y')
		self.call_stack.pack(side = 'top', fill = 'both', expand = True)

		f_stack = tk.Frame(self, width = 400, height = 300)
		f_stack.grid(row = 1, column = 1, sticky = 'we')
		f_stack.pack_propagate(False)
		ttk.Label(f_stack, text = 'Raw stack data', justify = 'center').pack()
		ttk.Label(f_stack, text = '#     Address  Number  Bytes  Source', font = bold_mono, foreground = 'blue', justify = 'left').pack(anchor = 'w')
		self.stack_raw = tk.Text(f_stack)
		self.stack_raw['state'] = 'disabled'
		scroll2 = tk.Scrollbar(f_stack, orient = 'vertical', command = self.stack_raw.yview)
		self.stack_raw.configure(yscrollcommand = scroll2.set)
		scroll2.pack(side = 'right', fill = 'y')
		self.stack_raw.pack(side = 'bottom', fill = 'both', expand = True)

	def set_button_state(self, on):
		self.button_enabled = on
		d = '!disabled' if on else 'disabled'
		r = 'normal' if on else 'readonly'
		for button in self.buttons: button.state([d])
		for entry in self.r_entry: entry['state'] = r
		self.sp_entry['state'] = r
		self.dsr_entry['state'] = r
		self.ea_entry['state'] = r
		self.psw_entry['state'] = r
		self.c_checkbox.state([d])
		self.z_checkbox.state([d])
		self.s_checkbox.state([d])
		self.ov_checkbox.state([d])
		self.mie_checkbox.state([d])
		self.hc_checkbox.state([d])
		self.elevel_entry['state'] = r
		for entry in self.lcsr_entry: entry['state'] = r
		for entry in self.lr_entry: entry['state'] = r
		for entry in self.epsw_entry:
			if entry is None: continue
			entry['state'] = r

	def open(self):
		self.deiconify()
		self.update()

	def update(self):
		try: wm_state = self.wm_state()
		except Exception: return

		regs = self.sim.sim.regs

		if wm_state == 'normal':
			self.disas['state'] = 'normal'
			cur_csr = regs.csr & (1 if self.sim.sim.c_config.hwid == 3 and self.sim.sim.c_config.real_hw else 0xf)
			cur_pc = regs.pc
			format_ins = lambda ins_len: f'{"" if i == 0 else "   "} {cur_csr:X}:{cur_pc:04X}H    {"".join(format(self.sim.read_cmem((cur_pc + i*2) & 0xfffe, cur_csr), "04X") for i in range(ins_len // 2)):<13}    '
			self.disas.delete('1.0', 'end')
			self.disas.insert('end', '>>>', 'curins')
			for i in range(self.disas_hi):
				ins, ins_len = self.sim.decode_instruction(cur_csr, cur_pc)
				inst = ins.split('  ;')
				comment = '  ;' + inst[1] if len(inst) > 1 else ''
				inst = inst[0].split(' ', 1)
				self.disas.insert('end', format_ins(ins_len), 'comment')
				self.disas.insert('end', inst[0], 'curins')
				if len(inst) > 1: self.disas.insert('end', ' ' + inst[1])
				self.disas.insert('end', comment, 'comment')
				self.disas.insert('end', '\n')
				cur_pc = (cur_pc + ins_len) & 0xfffe

			self.disas['state'] = 'disabled'

			for i in range(16):
				if self.r[i].get() != f'{regs.gp[i]:02X}': self.r[i].set(f'{regs.gp[i]:02X}')

			if self.sp.get() != f'{regs.sp:04X}': self.sp.set(f'{regs.sp:04X}')
			if self.dsr.get() != f'{regs.dsr:02X}': self.dsr.set(f'{regs.dsr:02X}')
			if self.ea.get() != f'{regs.ea:04X}': self.ea.set(f'{regs.ea:04X}')

			if self.psw.get() != f'{regs.psw:02X}': self.psw.set(f'{regs.psw:02X}')
			if self.c_flag.get() != regs.psw & (1 << 7): self.c_flag.set(regs.psw & (1 << 7))
			if self.z_flag.get() != regs.psw & (1 << 6): self.z_flag.set(regs.psw & (1 << 6))
			if self.s_flag.get() != regs.psw & (1 << 5): self.s_flag.set(regs.psw & (1 << 5))
			if self.ov_flag.get() != regs.psw & (1 << 4): self.ov_flag.set(regs.psw & (1 << 4))
			if self.mie_flag.get() != regs.psw & (1 << 3): self.mie_flag.set(regs.psw & (1 << 3))
			if self.hc_flag.get() != regs.psw & (1 << 2): self.hc_flag.set(regs.psw & (1 << 2))
			if self.elevel.get() != str(regs.psw & 3): self.elevel.set(str(regs.psw & 3))

			if self.lcsr[0].get() != f'{regs.lcsr:X}': self.lcsr[0].set(f'{regs.lcsr:X}')
			if self.lr[0].get() != f'{regs.lcsr:04X}': self.lr[0].set(f'{regs.lr:04X}')
			for i in range(1, 4):
				if self.lcsr[i].get() != f'{regs.ecsr[i-1]:X}': self.lcsr[i].set(f'{regs.ecsr[i-1]:X}')
				if self.lr[i].get() != f'{regs.elr[i-1]:04X}': self.lr[i].set(f'{regs.elr[i-1]:04X}')
				if self.epsw[i].get() != f'{regs.epsw[i-1]:02X}': self.epsw[i].set(f'{regs.epsw[i-1]:02X}')

			call_trace_bak = self.sim.call_trace
			a = [f'#{j}\n⇨ {self.sim.get_addr_label(i[0] >> 16, i[0] & 0xfffe)}\n⇦ {self.sim.get_addr_label(i[1] >> 16, i[1] & 0xfffe)}\n\n' for j, i in enumerate(call_trace_bak)]
			self.call_stack['state'] = 'normal'
			self.call_stack.delete('1.0', 'end')
			self.call_stack.insert('1.0', f'''\
{len(call_trace_bak)} calls

{''.join(a)}
''')
			self.call_stack['state'] = 'disabled'

			b = []
			for i, data in enumerate(self.sim.stack_raw):
				sp = data[0]
				reg = data[1]
				num = self.sim.read_dmem(sp, 1 if data[2] else 2)
				if data[2]: b.append(f'\n#{i+1:<3}  {sp:05X}H     {num:03X}H  {num:02X}     {reg}')
				else: b.append(f'#{i+1:<3}  {sp:05X}H   {num:05X}H  {num & 0xff:02X} {num >> 8:02X}  {reg}')

			self.stack_raw['state'] = 'normal'
			self.stack_raw.delete('1.0', 'end')
			self.stack_raw.insert('1.0', '\n'.join(b))
			self.stack_raw['state'] = 'disabled'

	def setvar(self, name):
		try: wm_state = self.wm_state()
		except Exception: return
		if wm_state != 'normal': return
		if name.startswith('r'):
			i = int(name[1:])
			self.sim.sim.core.regs.gp[i] = int(self.r[i].get(), 16)
			self.r[i].set(f'{self.sim.sim.core.regs.gp[i]:02X}')
		elif name == 'sp':
			old_sp = self.sim.sim.core.regs.sp
			self.sim.sim.core.regs.sp = int(self.sp.get(), 16)
			self.sp.set(f'{self.sim.sim.core.regs.sp:04X}')
			if self.sim.sim.core.regs.sp != old_sp:
				self.sim.stack_raw = []
				self.stack_raw['state'] = 'normal'
				self.stack_raw.delete('1.0', 'end')
				self.stack_raw['state'] = 'disabled'
		elif name == 'dsr':
			self.sim.sim.core.regs.dsr = int(self.dsr.get(), 16)
			self.dsr.set(f'{self.sim.sim.core.regs.dsr:02X}')
		elif name == 'ea':
			self.sim.sim.core.regs.ea = int(self.ea.get(), 16)
			self.ea.set(f'{self.sim.sim.core.regs.ea:04X}')
		elif name == 'c':
			if self.c_flag.get(): self.sim.sim.core.regs.psw |= (1 << 7)
			else: self.sim.sim.core.regs.psw &= ~(1 << 7)
			self.psw.set(f'{self.sim.sim.core.regs.psw:02X}')
		elif name == 'z':
			if self.z_flag.get(): self.sim.sim.core.regs.psw |= (1 << 7)
			else: self.sim.sim.core.regs.psw &= ~(1 << 7)
			self.psw.set(f'{self.sim.sim.core.regs.psw:02X}')
		elif name == 's':
			if self.s_flag.get(): self.sim.sim.core.regs.psw |= (1 << 7)
			else: self.sim.sim.core.regs.psw &= ~(1 << 7)
			self.psw.set(f'{self.sim.sim.core.regs.psw:02X}')
		elif name == 'ov':
			if self.ov_flag.get(): self.sim.sim.core.regs.psw |= (1 << 7)
			else: self.sim.sim.core.regs.psw &= ~(1 << 7)
			self.psw.set(f'{self.sim.sim.core.regs.psw:02X}')
		elif name == 'mie':
			if self.mie_flag.get(): self.sim.sim.core.regs.psw |= (1 << 7)
			else: self.sim.sim.core.regs.psw &= ~(1 << 7)
			self.psw.set(f'{self.sim.sim.core.regs.psw:02X}')
		elif name == 'hc':
			if self.hc_flag.get(): self.sim.sim.core.regs.psw |= (1 << 7)
			else: self.sim.sim.core.regs.psw &= ~(1 << 7)
			self.psw.set(f'{self.sim.sim.core.regs.psw:02X}')
		elif name == 'elevel':
			self.sim.sim.core.regs.psw &= ~3
			self.sim.sim.core.regs.psw |= self.elevel.get()
			self.elevel.set(str(self.sim.sim.core.regs.psw & 3))
			self.psw.set(f'{self.sim.sim.core.regs.psw:02X}')
		if name.startswith('ecsr0'):
			self.sim.sim.core.regs.lcsr = int(self.lcsr[0].get(), 16)
			self.lcsr[0].set(f'{self.sim.sim.core.regs.lcsr:X}')
		if name.startswith('elr0'):
			self.sim.sim.core.regs.lr = int(self.lr[0].get(), 16)
			self.lr[0].set(f'{self.sim.sim.core.regs.lr:04X}')
		if name.startswith('ecsr'):
			i = int(name[4:])
			self.sim.sim.core.regs.ecsr[i-1] = int(self.lcsr[i].get(), 16)
			self.lcsr[i].set(f'{self.sim.sim.core.regs.ecsr[i-1]:X}')
		if name.startswith('elr'):
			i = int(name[3:])
			self.sim.sim.core.regs.elr[i-1] = int(self.lr[i].get(), 16)
			self.lr[i].set(f'{self.sim.sim.core.regs.elr[i-1]:04X}')
		if name.startswith('epsw'):
			i = int(name[4:])
			self.sim.sim.core.regs.epsw[i-1] = int(self.epsw[i].get(), 16)
			self.epsw[i].set(f'{self.sim.sim.core.regs.epsw[i-1]:02X}')
