import os
import sys
import importlib.util
import json

sdl_keynames = {
	'backspace': 'Backspace',
	'tab': 'Tab',
	'return': 'Return',
	'escape': 'Escape',
	'space': 'Space',
	'quoteright': "'",
	'parenleft': '(',
	'parenright': ')',
	'asterisk': '*',
	'plus': '+',
	'comma': ',',
	'minus': '-',
	'period': '.',
	'slash': '/',
	'0': '0',
	'1': '1',
	'2': '2',
	'3': '3',
	'4': '4',
	'5': '5',
	'6': '6',
	'7': '7',
	'8': '8',
	'9': '9',
	'colon': ':',
	'semicolon': ';',
	'equal': '=',
	'at': '@',
	'leftbracket': '[',
	'backslash': '\\',
	'rightbracket': ']',
	'asciicircum': '^',
	'underscore': '_',
	'quoteleft': '`',
	'a': 'A',
	'b': 'B',
	'c': 'C',
	'd': 'D',
	'e': 'E',
	'f': 'F',
	'g': 'G',
	'h': 'H',
	'i': 'I',
	'j': 'J',
	'k': 'K',
	'l': 'L',
	'm': 'M',
	'n': 'N',
	'o': 'O',
	'p': 'P',
	'q': 'Q',
	'r': 'R',
	's': 'S',
	't': 'T',
	'u': 'U',
	'v': 'V',
	'w': 'W',
	'x': 'X',
	'y': 'Y',
	'z': 'Z',
	'asciitilde': '~',
	'delete': 'Delete',
	'capslock': 'CapsLock',
	'f1': 'F1',
	'f2': 'F2',
	'f3': 'F3',
	'f4': 'F4',
	'f5': 'F5',
	'f6': 'F6',
	'f7': 'F7',
	'f8': 'F8',
	'f9': 'F9',
	'f10': 'F10',
	'f11': 'F11',
	'f12': 'F12',
	'printscreen': 'PrintScreen',
	'scrolllock': 'ScrollLock',
	'pause': 'Pause',
	'insert': 'Insert',
	'home': 'Home',
	'prior': 'PageUp',
	'end': 'End',
	'next': 'PageDown',
	'right': 'Right',
	'left': 'Left',
	'down': 'Down',
	'up': 'Up',
	'numlockclear': 'Numlock',
	'kp_divide': 'Keypad /',
	'kp_multiply': 'Keypad *',
	'kp_minus': 'Keypad -',
	'kp_plus': 'Keypad +',
	'kp_enter': 'Keypad Enter',
	'kp_1': 'Keypad 1',
	'kp_2': 'Keypad 2',
	'kp_3': 'Keypad 3',
	'kp_4': 'Keypad 4',
	'kp_5': 'Keypad 5',
	'kp_6': 'Keypad 6',
	'kp_7': 'Keypad 7',
	'kp_8': 'Keypad 8',
	'kp_9': 'Keypad 9',
	'kp_0': 'Keypad 0',
	'kp_period': 'Keypad .',
}

def config_get(key, default = None):
	if hasattr(config, key): return getattr(config, key)
	return default

def data_copy(key, default = None, ckey = None):
	val = config_get(ckey if ckey else key)
	if val:
		data[key] = val
		return True
	elif default:
		data[key] = default
		return True
	return False

def smart_dump_nested(obj, fp, indent="\t", ensure_ascii=False):
	def _format(o, depth=0):
		pad = indent * depth
		next_pad = indent * (depth + 1)
		if isinstance(o, dict):
			if len(o) < 5 and all(type(v) in (str, int, float) for v in o.values()):
				return json.dumps(o, ensure_ascii=ensure_ascii)
			lines = [f"{next_pad}{json.dumps(k, ensure_ascii=ensure_ascii)}: {_format(v, depth + 1)}" for k, v in o.items()]
			return "{\n" + ",\n".join(lines) + f"\n{pad}}}"
		if isinstance(o, list):
			if all(type(v) in (str, int, float) for v in o):
				return json.dumps(o, ensure_ascii=ensure_ascii)
			lines = [f"{next_pad}{_format(v, depth + 1)}" for v in o]
			return "[\n" + ",\n".join(lines) + f"\n{pad}]"
		return json.dumps(o, ensure_ascii=ensure_ascii)

	fp.write(_format(obj))

if __name__ == '__main__':
	if len(sys.argv) != 3:
		print(f'usage: {sys.argv[0]} [py config input] [json config output]')
		sys.exit()

	spec = importlib.util.spec_from_file_location('config', sys.argv[1])
	if spec is None:
		print('invalid or non-existant config file')
		sys.exit()
	else:
		config = importlib.util.module_from_spec(spec)
		sys.modules['config'] = config
		spec.loader.exec_module(config)

	if hasattr(config, 'rom8') and config.rom8:
		print('ROM8 mode not supported on emX-U8')
		sys.exit()

	try:
		data = {}

		data['rom_file'] = config.rom_file
		data_copy('flash_rom_file')
		data_copy('ram_file', f'ram/{os.path.splitext(os.path.basename(config.rom_file))[0]}.bin')
		data_copy('labels')

		data['hardware_id'] = config.hardware_id
		if 'solarii' in sys.argv[1] and data['hardware_id'] == 0: data['hardware_id'] = 1
		data['real_hardware'] = config.real_hardware
		data_copy('sample')
		data_copy('is_5800p')
		if hasattr(config, 'ko_mode'): data['old_esp'] = config_get('ko_mode', 0) == 1
		data_copy('pd_value')

		width = config_get('width', 0)
		height = config_get('height', 0)
		if width or height:
			data['width'] = width
			data['height'] = height
		data_copy('status_bar_path')
		data_copy('interface_path')
		data_copy('w_name', ckey = 'root_w_name')
		screen_tl_w = config_get('screen_tl_w', 0)
		screen_tl_h = config_get('screen_tl_h', 0)
		if screen_tl_w or screen_tl_h:
			data['screen_tl_w'] = screen_tl_w
			data['screen_tl_h'] = screen_tl_h
		data_copy('pix_w', ckey = 'pix')
		if not data_copy('pix_h', ckey = 'pix_hi'): data_copy('pix_h', ckey = 'pix_s')
		pix_color = config_get('pix_color')
		if pix_color: data['pix_color'] = {'r': pix_color[0], 'g': pix_color[1], 'b': pix_color[2]}
		status_bar_crops = list(config_get('status_bar_crops', []))
		if status_bar_crops:
			if config_get('is_graphlight', False):
				fx = status_bar_crops.pop(7)
				gx = status_bar_crops.pop(12)
				status_bar_crops.extend([fx, gx])
			data['status_bar_crops'] = [{'x': i[0], 'y': i[1], 'w': i[2], 'h': i[3]} for i in status_bar_crops]

		keymap = config_get('keymap', {})
		if keymap:
			data['keymap'] = {}
			for k, v in keymap.items():
				kstr = f'{k[0]:X}{k[1]:X}' if type(k) == tuple else ('on' if k is None else str(k))
				data['keymap'][kstr] = {'rect': {'x': v[0][0], 'y': v[0][1], 'w': v[0][2], 'h': v[0][3]}}
				keys = [sdl_keynames.get(i, None) for i in v[1:]]
				keys = [x for x in keys if x]
				if keys: data['keymap'][kstr]['keys'] = keys

		with open(sys.argv[2], 'w') as f:
			smart_dump_nested(data, f)
			f.write('\n')

	except Exception as e:
		print(f'ERROR: {str(e)}')
