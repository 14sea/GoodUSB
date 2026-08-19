/*
 * USB HID keyboard for the STM32F103 "C8T6" minimal board.
 *
 * The board's silkscreen says C8T6 but the die reports 0x412 / 32 KiB, i.e.
 * an F103C6.  That is far too small for MicroPython, so this is bare metal
 * on libopencm3 -- the F411 board in this repo keeps the MicroPython bridge.
 *
 * Purpose: find out whether this board can enumerate as a USB HID keyboard
 * at all, given R10 pulls D+ up with 10K instead of the required 1.5K.
 *
 *   PC13  status LED, active low.  Slow blink = running but not enumerated,
 *         fast blink = host has configured us.
 *   PA0   tie to GND to type "Hello World!" (internal pull-up, no button
 *         fitted on this board).
 */

#include <stddef.h>
#include <stdbool.h>
#include <stdint.h>

#include <libopencm3/stm32/rcc.h>
#include <libopencm3/stm32/gpio.h>
#include <libopencm3/cm3/scb.h>
#include <libopencm3/usb/usbd.h>
#include <libopencm3/usb/hid.h>

#define LED_PORT	GPIOC
#define LED_PIN		GPIO13
#define BTN_PORT	GPIOA
#define BTN_PIN		GPIO0

static usbd_device *usbd_dev;
static volatile bool configured;

/* Boot-protocol keyboard: 8 modifier bits, one reserved byte, six keycodes.
 * The LED output report is deliberately omitted so we never have to answer a
 * Set_Report -- fewer moving parts while we are still proving the hardware. */
static const uint8_t hid_report_descriptor[] = {
	0x05, 0x01,		/* Usage Page (Generic Desktop) */
	0x09, 0x06,		/* Usage (Keyboard) */
	0xA1, 0x01,		/* Collection (Application) */
	0x05, 0x07,		/*   Usage Page (Keyboard) */
	0x19, 0xE0,		/*   Usage Minimum (LeftControl) */
	0x29, 0xE7,		/*   Usage Maximum (Right GUI) */
	0x15, 0x00,		/*   Logical Minimum (0) */
	0x25, 0x01,		/*   Logical Maximum (1) */
	0x75, 0x01,		/*   Report Size (1) */
	0x95, 0x08,		/*   Report Count (8) */
	0x81, 0x02,		/*   Input (Data, Variable, Absolute) */
	0x95, 0x01,		/*   Report Count (1) */
	0x75, 0x08,		/*   Report Size (8) */
	0x81, 0x01,		/*   Input (Constant) -- reserved byte */
	0x95, 0x06,		/*   Report Count (6) */
	0x75, 0x08,		/*   Report Size (8) */
	0x15, 0x00,		/*   Logical Minimum (0) */
	0x25, 0x65,		/*   Logical Maximum (101) */
	0x05, 0x07,		/*   Usage Page (Keyboard) */
	0x19, 0x00,		/*   Usage Minimum (0) */
	0x29, 0x65,		/*   Usage Maximum (101) */
	0x81, 0x00,		/*   Input (Data, Array) */
	0xC0			/* End Collection */
};

static const struct {
	struct usb_hid_descriptor hid_descriptor;
	struct {
		uint8_t bReportDescriptorType;
		uint16_t wDescriptorLength;
	} __attribute__((packed)) hid_report;
} __attribute__((packed)) hid_function = {
	.hid_descriptor = {
		.bLength = sizeof(hid_function),
		.bDescriptorType = USB_HID_DT_HID,
		.bcdHID = 0x0111,
		.bCountryCode = 0,
		.bNumDescriptors = 1,
	},
	.hid_report = {
		.bReportDescriptorType = USB_HID_DT_REPORT,
		.wDescriptorLength = sizeof(hid_report_descriptor),
	}
};

static const struct usb_endpoint_descriptor hid_endpoint = {
	.bLength = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType = USB_DT_ENDPOINT,
	.bEndpointAddress = 0x81,
	.bmAttributes = USB_ENDPOINT_ATTR_INTERRUPT,
	.wMaxPacketSize = 8,
	.bInterval = 10,
};

static const struct usb_interface_descriptor hid_iface = {
	.bLength = USB_DT_INTERFACE_SIZE,
	.bDescriptorType = USB_DT_INTERFACE,
	.bInterfaceNumber = 0,
	.bAlternateSetting = 0,
	.bNumEndpoints = 1,
	.bInterfaceClass = USB_CLASS_HID,
	.bInterfaceSubClass = USB_HID_SUBCLASS_BOOT_INTERFACE,
	.bInterfaceProtocol = USB_HID_INTERFACE_PROTOCOL_KEYBOARD,
	.iInterface = 0,
	.endpoint = &hid_endpoint,
	.extra = &hid_function,
	.extralen = sizeof(hid_function),
};

static const struct usb_interface ifaces[] = {{
	.num_altsetting = 1,
	.altsetting = &hid_iface,
}};

static const struct usb_config_descriptor config = {
	.bLength = USB_DT_CONFIGURATION_SIZE,
	.bDescriptorType = USB_DT_CONFIGURATION,
	.wTotalLength = 0,
	.bNumInterfaces = 1,
	.bConfigurationValue = 1,
	.iConfiguration = 0,
	.bmAttributes = 0x80,
	.bMaxPower = 0x32,	/* 100 mA */
	.interface = ifaces,
};

static const struct usb_device_descriptor dev_descr = {
	.bLength = USB_DT_DEVICE_SIZE,
	.bDescriptorType = USB_DT_DEVICE,
	.bcdUSB = 0x0200,
	.bDeviceClass = 0,
	.bDeviceSubClass = 0,
	.bDeviceProtocol = 0,
	.bMaxPacketSize0 = 64,
	.idVendor = 0x1209,	/* pid.codes, the open hardware VID */
	.idProduct = 0x0001,	/* their "test PID", fine for bench work */
	.bcdDevice = 0x0100,
	.iManufacturer = 1,
	.iProduct = 2,
	.iSerialNumber = 3,
	.bNumConfigurations = 1,
};

static const char *usb_strings[] = {
	"GoodUSB",
	"F103 HID Keyboard",
	"F103C6-TEST",
};

static uint8_t usbd_control_buffer[128];

static enum usbd_request_return_codes
hid_control_request(usbd_device *dev, struct usb_setup_data *req,
		    uint8_t **buf, uint16_t *len,
		    void (**complete)(usbd_device *, struct usb_setup_data *))
{
	(void)dev;
	(void)complete;

	/* Only the Get_Descriptor(Report) request needs a real answer. */
	if (req->bmRequestType != 0x81 ||
	    req->bRequest != USB_REQ_GET_DESCRIPTOR ||
	    req->wValue != 0x2200) {
		return USBD_REQ_NOTSUPP;
	}

	*buf = (uint8_t *)hid_report_descriptor;
	*len = sizeof(hid_report_descriptor);
	return USBD_REQ_HANDLED;
}

static void set_config(usbd_device *dev, uint16_t wValue)
{
	(void)wValue;

	usbd_ep_setup(dev, 0x81, USB_ENDPOINT_ATTR_INTERRUPT, 8, NULL);
	usbd_register_control_callback(dev,
		USB_REQ_TYPE_STANDARD | USB_REQ_TYPE_INTERFACE,
		USB_REQ_TYPE_TYPE | USB_REQ_TYPE_RECIPIENT,
		hid_control_request);
	configured = true;
}

static void delay_ms(uint32_t ms)
{
	/* 72 MHz, ~4 cycles per loop iteration.  Close enough for blinking and
	 * for pacing keystrokes; nothing here is timing critical. */
	for (uint32_t i = 0; i < ms * 18000; i++) {
		__asm__("nop");
	}
}

static void send_report(uint8_t modifier, uint8_t keycode)
{
	uint8_t report[8] = {modifier, 0, keycode, 0, 0, 0, 0, 0};

	/* Retry the write until the endpoint buffer accepts it (returns len),
	 * then wait ~2 poll intervals (bInterval = 10 ms) for the host to
	 * collect it.  ~25 ms per report instead of the old 200 ms -- that
	 * 400 ms/char was the whole reason typing crawled. */
	while (usbd_ep_write_packet(usbd_dev, 0x81, report, sizeof(report)) == 0) {
		usbd_poll(usbd_dev);
	}
	for (int i = 0; i < 25; i++) {
		usbd_poll(usbd_dev);
		delay_ms(1);
	}
}

/* Minimal ASCII -> HID usage id.  Returns 0 for anything we cannot type. */
static uint8_t ascii_to_keycode(char c, uint8_t *modifier)
{
	*modifier = 0;

	if (c >= 'a' && c <= 'z') {
		return 0x04 + (c - 'a');
	}
	if (c >= 'A' && c <= 'Z') {
		*modifier = 0x02;	/* Left Shift */
		return 0x04 + (c - 'A');
	}
	if (c >= '1' && c <= '9') {
		return 0x1E + (c - '1');
	}

	switch (c) {
	case '0': return 0x27;
	case ' ': return 0x2C;
	case '\n': return 0x28;	/* Enter */
	case '!': *modifier = 0x02; return 0x1E;
	case '.': return 0x37;
	case ',': return 0x36;
	case '-': return 0x2D;
	default:  return 0;
	}
}

static void type_text(const char *s)
{
	for (; *s; s++) {
		uint8_t modifier;
		uint8_t keycode = ascii_to_keycode(*s, &modifier);

		if (keycode == 0) {
			continue;
		}
		send_report(modifier, keycode);
		send_report(0, 0);	/* key release */
	}
}

int main(void)
{
	rcc_clock_setup_pll(&rcc_hse_configs[RCC_CLOCK_HSE8_72MHZ]);

	rcc_periph_clock_enable(RCC_GPIOA);
	rcc_periph_clock_enable(RCC_GPIOC);

	gpio_set_mode(LED_PORT, GPIO_MODE_OUTPUT_2_MHZ,
		      GPIO_CNF_OUTPUT_PUSHPULL, LED_PIN);
	gpio_set(LED_PORT, LED_PIN);	/* active low -- start off */

	gpio_set_mode(BTN_PORT, GPIO_MODE_INPUT,
		      GPIO_CNF_INPUT_PULL_UPDOWN, BTN_PIN);
	gpio_set(BTN_PORT, BTN_PIN);	/* pull-up */

	/* Force the host to re-enumerate: drive D+ low for a moment.  Standard
	 * practice on these boards, which have no software-controlled pull-up. */
	gpio_set_mode(GPIOA, GPIO_MODE_OUTPUT_2_MHZ,
		      GPIO_CNF_OUTPUT_PUSHPULL, GPIO12);
	gpio_clear(GPIOA, GPIO12);
	delay_ms(100);

	usbd_dev = usbd_init(&st_usbfs_v1_usb_driver, &dev_descr, &config,
			     usb_strings, 3,
			     usbd_control_buffer, sizeof(usbd_control_buffer));
	usbd_register_set_config_callback(usbd_dev, set_config);

	uint32_t tick = 0;
	bool prev_pressed = false;
	bool greeted = false;

	while (1) {
		usbd_poll(usbd_dev);

		/* Blink: slow while unconfigured, fast once the host has us. */
		uint32_t period = configured ? 10000 : 60000;
		if (++tick >= period) {
			tick = 0;
			gpio_toggle(LED_PORT, LED_PIN);
		}

		/* Type once, automatically, as soon as the host configures us --
		 * so a bare power-up or NRST press is a complete self-test with no
		 * jumper wire.  The short settle lets the host finish binding its
		 * keyboard driver before the first report, or it gets dropped. */
		if (configured && !greeted) {
			delay_ms(700);
			send_report(0, 0);	/* throwaway: absorbs the dropped first report */
			type_text("Hello World!\n");
			greeted = true;
		}

		bool pressed = (gpio_get(BTN_PORT, BTN_PIN) == 0);
		if (pressed && !prev_pressed && configured) {
			delay_ms(20);	/* debounce */
			if (gpio_get(BTN_PORT, BTN_PIN) == 0) {
				type_text("Hello World!");
			}
		}
		prev_pressed = pressed;
	}
}
