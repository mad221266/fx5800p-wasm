import tkinter as tk
import tkinter.ttk as ttk
import tkinter.messagebox
import logging

# https://stackoverflow.com/a/16198198
class VerticalScrolledFrame(tk.Frame):
	def __init__(self, parent, *args, **kw):
		tk.Frame.__init__(self, parent, *args, **kw)

		vscrollbar = tk.Scrollbar(self, orient = 'vertical')
		vscrollbar.pack(fill = 'y', side = 'right')
		canvas = tk.Canvas(self, bd = 0, highlightthickness = 0, yscrollcommand = vscrollbar.set)
		canvas.pack(side = 'left', fill = 'both', expand = True)
		vscrollbar.config(command = canvas.yview)

		canvas.xview_moveto(0)
		canvas.yview_moveto(0)

		self.interior = interior = tk.Frame(canvas)
		interior_id = canvas.create_window(0, 0, window = interior, anchor = 'nw')

		def _configure_interior(event):
			size = (interior.winfo_reqwidth(), interior.winfo_reqheight())
			canvas.config(scrollregion = '0 0 %s %s' % size)
			if interior.winfo_reqwidth() != canvas.winfo_width():
				canvas.config(width=interior.winfo_reqwidth())
		interior.bind('<Configure>', _configure_interior)

		def _configure_canvas(event):
			if interior.winfo_reqwidth() != canvas.winfo_width():
				canvas.itemconfigure(interior_id, width=canvas.winfo_width())
		canvas.bind('<Configure>', _configure_canvas)

class BrkpointFrame(tk.Frame):
	sizenames = {2: "", 4: "D", 8: "Q"}

	def __init__(self, master, gui, **kw):
		tk.Frame.__init__(self, master, **kw)
		self.gui = gui

		self.current_bp_key = None 

		self.show_exec_labels = len(self.gui.sim.labels) != 0
		self.show_data_labels = len(self.gui.sim.dis.data_labels) != 0

		if self.show_exec_labels: self.labels = self.gui.sim.labels
		if self.show_data_labels: self.data_labels = self.gui.sim.dis.data_labels

		self.type = tk.IntVar(value=0)
		self.csr_mask = 2 if self.gui.sim.sim.c_config.hwid == 3 and self.gui.sim.sim.c_config.real_hw else 0x10

		ttk.Button(self, text = 'X', width = 2, command = self.destroy).pack(side = 'right')
		ttk.Label(self, text = '    ').pack(side = 'right')
		ttk.Radiobutton(self, text = 'Execute', variable = self.type, value = 0, command = self.change_type).pack(side = 'right')
		ttk.Radiobutton(self, text = 'Write', variable = self.type, value = 2, command = self.change_type).pack(side = 'right')
		ttk.Radiobutton(self, text = 'Read', variable = self.type, value = 1, command = self.change_type).pack(side = 'right')

		self.enabled = tk.BooleanVar(value = True)
		ttk.Checkbutton(self, text = ' ', variable = self.enabled, command = self.set_breakpoint_state).pack(side = 'left')

		self.vcmd = self.register(self.gui.sim.validate_hex)

		self.csr = ttk.Entry(self, width = 3, justify = 'left', validate = 'key', validatecommand = (self.vcmd, '%S', '%P', '%d', range(0x10)))
		self.csr.bind('<KeyPress>', self.cap_input)
		self.csr.pack(side = 'left')

		ttk.Label(self, text = ':').pack(side = 'left')

		self.pc = ttk.Entry(self, width = 6, justify = 'left', validate = 'key', validatecommand = (self.vcmd, '%S', '%P', '%d', range(0, 0x10000, 2)))
		self.pc.bind('<KeyPress>', self.cap_input)
		self.pc.pack(side = 'left')

		ttk.Label(self, text = 'H    ').pack(side = 'left')

		self.label = tk.StringVar()
		self.labelselect = ttk.Combobox(self, width = 27, textvariable = self.label)
		if self.show_exec_labels: self.labelselect['values'] = [f'{k >> 16:X}:{k & 0xfffe:04X}H - {v[1]}' for k, v in self.labels.items() if not v[1].startswith('_$')]
		self.labelselect.pack(side = 'left')
		self.labelselect.bind('<<ComboboxSelected>>', self.update_address)

		self.bind('<FocusOut>', self.focusout)

	def update_address(self, e = None):
		s = self.label.get().split(':')
		csr = s[0]
		pc = s[1].split('H')[0]
		self.csr.delete(0, 'end')
		self.csr.insert(0, csr)
		self.pc.delete(0, 'end')
		self.pc.insert(0, pc)
		self.focusout()

	def change_type(self, clear_label = True):
		self.remove_from_core()
		
		self.labelselect.pack_forget()
		csr = self.csr.get()
		csr = int(csr, 16) if csr else 0
		pc = self.pc.get()
		pc = int(pc, 16) if pc else 0

		if self.type.get() == 0:
			csr %= self.csr_mask
			pc &= 0xfffe
			self.pc.delete(0, 'end')
			self.pc.insert(0, f'{pc:04X}')
			self.pc['validatecommand'] = (self.vcmd, '%S', '%P', '%d', range(0, 0x10000, 2))

			self.csr.delete(0, 'end')
			self.csr.insert(0, f'{csr:X}')
			self.csr['validatecommand'] = (self.vcmd, '%S', '%P', '%d', range(self.csr_mask))

			if self.show_exec_labels:
				if clear_label: self.label.set('')
				self.labelselect['values'] = [f'{k >> 16:X}:{k & 0xfffe:04X}H - {v[1]}' for k, v in self.labels.items() if not v[1].startswith('_$')]
				self.labelselect.pack(side = 'left')
		else:
			self.csr['validatecommand'] = (self.vcmd, '%S', '%P', '%d', range(0x100))
			self.pc['validatecommand'] = (self.vcmd, '%S', '%P', '%d', range(0x10000))

			if self.show_data_labels:
				if clear_label: self.label.set('')
				self.labelselect['values'] = [f'{k >> 16:02X}:{k & 0xffff:04X}H - {v}' for k, v in self.data_labels.items()]
				self.labelselect.pack(side = 'left')
				
		self.set_breakpoint_state()

	def cap_input(self, event):
		if event.char.lower() in '0123456789abcdef':
			event.widget.insert('end', event.char.upper())
			return 'break'

	def focusout(self, event = None):
		if not self.pc.get(): self.pc.insert(0, f"{int(self.pc.get() or '0', 16):04X}")
		if not self.csr.get(): self.csr.insert(0, f"{int(self.csr.get() or '0', 16):X}")

		csr_str, pc_str = self.csr.get(), self.pc.get()
		csr = int(csr_str, 16) if csr_str else 0
		pc = int(pc_str, 16) if pc_str else 0
		
		v = self.labels.get((csr << 16) | pc, [0, '_$'])
		if not v[1].startswith('_$'): 
			self.label.set(f'{format(csr, "X" if self.type.get() == 0 else "02X")}:{pc:04X}H - {v[1]}')
		else: 
			self.label.set('')

		self.set_breakpoint_state()

	def remove_from_core(self):
		if self.current_bp_key and self.current_bp_key in self.gui.sim.brkpoints: del self.gui.sim.brkpoints[self.current_bp_key]
		self.current_bp_key = None

	def set_breakpoint_state(self):
		self.remove_from_core()

		if not self.enabled.get(): return

		csr_str, pc_str = self.csr.get(), self.pc.get()
		if not csr_str or not pc_str: return

		addr = (int(csr_str, 16) << 16) + int(pc_str, 16)
		bp_type = self.type.get()
		
		self.current_bp_key = (addr, bp_type)
		self.gui.sim.brkpoints[self.current_bp_key] = True 
		
		self.gui.sim.has_breakpoints = len(self.gui.sim.brkpoints) > 0
		logging.debug(f'Synced BP to core -> addr: {addr:08X}, type: {bp_type}')

	def destroy(self):
		self.remove_from_core()
		super().destroy()
		self.gui.update_clear_button_state()


class Brkpoint(tk.Toplevel):
	def __init__(self, sim):
		super(Brkpoint, self).__init__()
		self.sim = sim
		
		self.ui_widgets = [] 

		self.withdraw()
		self.geometry('800x600')
		self.resizable(False, False)
		self.title('Breakpoint manager')
		self.protocol('WM_DELETE_WINDOW', self.withdraw)
		self.vh_reg = self.register(sim.validate_hex)
		ttk.Label(self, text = 'Breakpoint list\n').pack()

		buttonframe = tk.Frame(self)
		addbtn = ttk.Button(buttonframe, text = 'Add breakpoint', command = self.add)
		addbtn.pack(side = 'left')

		self.clearbutton = ttk.Button(buttonframe, text = 'Delete all', command = self.clear_all, state = 'disabled')
		self.clearbutton.pack(side = 'left')
		buttonframe.pack()

		self.brkpointframe = VerticalScrolledFrame(self)
		self.brkpointframe.pack(fill = 'both', expand = True)

	def add(self):
		widget = BrkpointFrame(self.brkpointframe.interior, self)
		widget.pack(fill = 'x')
		self.ui_widgets.append(widget)
		self.update_clear_button_state()

	def update_clear_button_state(self):
		self.ui_widgets = [w for w in self.ui_widgets if w.winfo_exists()]
		state = 'normal' if len(self.ui_widgets) > 0 else 'disabled'
		self.clearbutton['state'] = state
		
		self.sim.has_breakpoints = len(self.sim.brkpoints) > 0

	def clear_all(self, confirm = True):
		if confirm and not tk.messagebox.askyesno('Warning', 'Are you sure you want to delete all breakpoints?', icon = 'warning'): return
			
		for widget in list(self.ui_widgets):
			if widget.winfo_exists(): widget.destroy()
				
		self.sim.brkpoints.clear()
		self.update_clear_button_state()
