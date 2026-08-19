# STM32F103 「C8T6」最小系統板 — 現場筆記

TLS/YD STM32F103C8T6 核心板（原理圖日期 2017-03-22，Micro-USB）。
本檔記錄實測結果與踩到的坑，資料來源是隨板附的
`STM32F103C8T6最小系统板资料.zip`（未進版控，見 `.gitignore`）。

實測日期：2026-08-19

---

## 1. 晶片真實身分：不是 C8T6，是 C6 等級

絲印標 STM32F103C8T6，但 ISP bootloader 實際回報：

```
Bootloader version : 0x22
Chip id            : 0x412   →  low-density
Device UID         : FF30-05DA-37583030-43215545
Flash size         : 32 KiB
```

C8T6 應該是 `0x410`（medium-density）/ 64 KiB。兩層交叉驗證確認不是誤讀：

- 直接讀 flash size 暫存器 `0x1FFFF7E0`，原始值 `0x0020` = 32
- 試讀 `0x08008000`（32K 界線之後）→ bootloader 直接 NACK，無隱藏 flash

**結論：實際是 STM32F103C6 等級，32 KB Flash / 10 KB RAM。**

後果：

- MicroPython 跑不了（最小的 F103 build 也要 100 KB+）。只能寫裸機 C / HAL /
  libopencm3 / STM32duino。
- 10 KB RAM，USB device stack 加應用會很擠，但 HID 這種小 descriptor 仍可行。

---

## 2. R10 = 10K 的坑（USB D+ 上拉不合規格）

原理圖 USB 段落：

```
H3 (Micro-USB)                 STM32F103
  1 Vbus
  2 D-  --[R9  22R]----------> PA11
  3 D+  --[R11 22R]----------> PA12
                    |
                  [R10 10K]     ← USB 全速規格要求 1.5K
                    |
                 VCC3V3
```

USB 全速裝置規定 D+ 需以 **1.5K** 上拉至 3.3V。本板做成 10K，是經典的
Blue Pill 缺陷，會造成列舉不穩或失敗。

修法：在 R10 上疊焊一顆 **1.8K**（10K∥1.8K ≈ 1.53K，落在規格內），
或直接把 R10 換成 1.5K。

### 重要澄清：code 43 不等於 R10 的鍋

插上 Micro-USB 時 Windows 報：

```
ProblemCode : 43   A request for the USB device descriptor failed
LocationInfo: Port_#0003.Hub_#0004
Parent      : USB\VID_05E3&PID_0610   (Genesys Logic 外接 hub)
```

但當時板上跑的是原廠 PC13 閃爍 demo，**根本沒有初始化 USB 週邊**。D+ 的上拉
是 R10 硬接到 3.3V 的，所以主機看得到「有裝置插入」卻永遠等不到回應 —— 這個
現象在 R10 = 1.5K 的正常板子上同樣會發生。

**因此 code 43 完全能被「沒有 USB 韌體」解釋，尚未證明 R10 是元凶。**
要隔離出 R10 的影響，必須先燒進真正的 USB 韌體再看列舉結果。

### 實測結論：10K 上拉並沒有擋住列舉

燒入 `f103-hid/` 的 USB HID 鍵盤韌體後（2026-08-19），Windows 端：

```
Status     : OK          ← 無 problem code
InstanceId : USB\VID_1209&PID_0001\F103C6-TEST
```

序號字串 `F103C6-TEST` 被讀出，代表 descriptor 全套交握完成。Linux 端也註冊成
完整鍵盤：

```
N: Name="GoodUSB F103 HID Keyboard"
U: Uniq=F103C6-TEST
H: Handlers=sysrq kbd event0
```

**所以這片板子不必動烙鐵就能當 USB HID 用。** 先前的 code 43 純粹是沒有 USB
韌體造成的。

韌體行為(`f103-hid/`）：列舉完成後自動打一次 `Hello World!` + Enter，
不需按鍵，插上或按 NRST 即完成端到端自我測試；PA0 接 GND 可重複觸發。

實作時踩到兩個 HID 常見坑，都已修正並驗證：

- **列舉後第一個 report 會遺失**（首字 `H` 被吞，其餘正常）。主機配置完成到
  鍵盤驅動真正開始輪詢之間有空窗。修法：開打前先送一個空 report 當「祭品」
  吸收掉那一下，並把開場延時設為 700 ms。
- **打字極慢**（約 5 秒打完一行）。原本每個 report 死等 200 ms、每字元兩個
  report = 400 ms/字元。改成「`usbd_ep_write_packet` 成功後只等 ~25 ms（約
  2 個 bInterval）」，降到 ~50 ms/字元。

實測（Windows 記事本）：完整 `Hello World!` 一次打出，速度正常。

R10 = 10K 仍然違反 USB 規格，屬於已知的邊際設計，若日後遇到偶發列舉失敗、
換線換孔就好壞不定，第一個該懷疑的就是它，屆時再疊焊 1.8K。但在目前的配置下
它沒有造成問題，不需要預防性動手。

另注意：F103 的出廠 ROM bootloader **只有 USART，沒有 USB DFU**（那是 F4 才有）。
所以在燒進自己的 USB 韌體之前，Micro-USB 口不可能拿來燒錄。

---

## 3. BOOT 模式（來源：附件 boot.docx）

| BOOT0 | BOOT1 | 模式 |
|-------|-------|------|
| 0 | X | FLASH（跑使用者程式）|
| 1 | 1 | SRAM |
| 1 | 0 | **ISP（USART1 序列 bootloader）** |

---

## 4. ISP 燒錄接線（實測可用）

USB-TTL（CH340，WSL 下為 `/dev/ttyUSB0`）：

| USB-TTL | 板子 | H5 排針位置 |
|---------|------|------------|
| 5V  | 5V   | pin 3 |
| GND | GND  | pin 2 |
| TX  | PA10 (RXD) | pin 14 |
| RX  | PA9  (TXD) | pin 15 |

外加 BOOT0 = 1、BOOT1 = 0。

- **不需要同時插 Micro-USB 供電**，二選一即可；兩個電源同時接容易燒毀 LDO 或轉接板。
- 餵 5V 進 pin3 走板上 ME6211-3.3 LDO（500 mA）比用轉接板的 3.3V 腳（僅數十 mA）穩。
- PA9 / PA10 在 datasheet 中標示為 `I/O FT`（5V tolerant），5V 電平的轉接板不會打壞。
  注意這與 F411 板上的 PA0–PA3（TTa，不耐 5V）**相反**，不同系列不可互相套用。

### 指令（stm32loader，純 Python，免 root，已裝在 .venv）

```bash
# 握手 + 讀晶片資訊
.venv/bin/python -m stm32loader -p /dev/ttyUSB0 -f F1

# 備份既有韌體
.venv/bin/python -m stm32loader -p /dev/ttyUSB0 -f F1 -r -a 0x08000000 -l 32768 backup.bin

# 抹除 + 燒錄 + 校驗
.venv/bin/python -m stm32loader -p /dev/ttyUSB0 -f F1 -e -w -v firmware.bin

# 不動跳線直接執行
.venv/bin/python -m stm32loader -p /dev/ttyUSB0 -f F1 -g 0x08000000
```

`.hex` 轉 `.bin`：

```bash
toolchain/*/bin/arm-none-eabi-objcopy -I ihex -O binary in.hex out.bin
```

過程中出現 `Bootloader activation timeout -- retrying` 屬正常 —— CH340 的
DTR/RTS 沒接到 BOOT0/NRST，第一次自動握手失敗、第二次成功。手動跳線模式下可忽略。

---

## 5. SWD

H2 排針：`VCC3V3 / SWIO(PA13) / SWCLK(PA14) / GND`。
WSL 內已有 openocd 0.12.0，config 用 `interface/cmsis-dap.cfg` + `target/stm32f1x.cfg`。

---

## 6. 排針腳位（原理圖 H4 / H5，各 20P）

```
H4: 1 VBAT   2 PC13  3 PC14  4 PC15  5 PA0   6 PA1   7 PA2   8 PA3
    9 PA4   10 PA5  11 PA6  12 PA7  13 PB0  14 PB1  15 PB10 16 PB11
   17 NRST  18 VCC3V3 19 GND 20 GND

H5: 1 VCC3V3 2 GND   3 5V    4 PB9   5 PB8   6 PB7   7 PB6   8 PB5
    9 PB4   10 PB3  11 PA15 12 PA12 13 PA11 14 PA10 15 PA9  16 PA8
   17 PB15  18 PB14 19 PB13 20 PB12
```

其他：ME6211-3.3 LDO、8 MHz 主晶振（Y2）、32.768 kHz RTC 晶振（Y1）、
PC13 接 LED2（680R）、NRST 按鍵 SW1（10K 上拉 + 104 電容）。

---

## 7. 板上現況與備份檔

- 出廠韌體是 PC13 閃爍 demo（1228 bytes），已完整備份為
  `F103C6-flash-backup-orig.bin`（32 KiB 全區）。
- 隨附資料的 `Project.hex` 轉出的 `F103-blink-demo.bin`（1216 bytes）已驗證可燒錄
  （抹除 + 燒錄 + 校驗全數通過）。
- 板上目前跑的是 `f103-hid/` 的 USB HID 鍵盤韌體（6876 B，佔 32 KB 的 21%）。

還原出廠韌體：

```bash
.venv/bin/python -m stm32loader -p /dev/ttyUSB0 -f F1 -e -w -v doc/F103C6-flash-backup-orig.bin
```
