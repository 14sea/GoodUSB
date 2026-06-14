# boot.py -- run on boot to configure USB and filesystem
# Put app code in main.py

import machine
import pyb

MAINTENANCE_USB_MODE = 'VCP+MSC'
APP_USB_MODE = 'VCP+HID'


def _switch_pressed_at_boot():
	try:
		return pyb.Switch()()
	except Exception:
		return False


def configure_usb_mode():
	mode = MAINTENANCE_USB_MODE if _switch_pressed_at_boot() else APP_USB_MODE
	pyb.usb_mode(mode, hid=pyb.hid_keyboard)
	return mode


ACTIVE_USB_MODE = configure_usb_mode()

#pyb.main('main.py') # main script to run after this one
#pyb.usb_mode('VCP+MSC') # act as a serial and a storage device
#pyb.usb_mode('VCP+HID', hid=pyb.hid_keyboard) # act as a serial device and a keyboard
#import network
#network.country('US') # ISO 3166-1 Alpha-2 code, eg US, GB, DE, AU or XX for worldwide
#network.hostname('...') # DHCP/mDNS hostname
