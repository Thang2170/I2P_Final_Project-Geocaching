# Wristband case (3D print)

Files made by `make_case.py`:

| File | What it is | Time on a Bambu A1 |
|---|---|---|
| `fit_test.stl` | only the bottom 5 mm: sensor pockets, skin window, strap slots and channel. Print it first | ~15 min |
| `pod_print.stl` | **the base and the lid side by side: prints both in one go** | ~3–3.5 h |
| `pod_assembly.glb` | the whole band with every part, pin, jumper plug, wire and the strap (fluffy and hook sides in different greens). To look at, not to print (opens in Windows 3D Viewer) | |

Size: **50 × 64 × 38 mm** (65 mm along the strap, counting the strap bars). Fits a 38 mm velcro strap and uses about 285 mm of your 300 mm.

WHY so tall: every board has pins with push-on jumper plugs (about 14 mm each). The plugs stand up, so they set the height.
If you print an older `pod_print.stl` (21 mm tall), the plugs will not fit: print this one.

## Print settings (Bambu Studio)

- **Filament:** PLA. **Nozzle:** 0.4 mm. **Layer height:** 0.2 mm. **Infill:** 15%. **Walls:** 3.
- **Supports: off.** Nothing needs them. The USB-C openings are short bridges, and the strap channel under the base is a 40 mm bridge (PLA bridges that fine).
- **Orientation:** as loaded. The base sits on its floor, and the lid sits next to it on its flat plate with the rim up.
  If Bambu Studio asks whether to load it as one object with several parts, either answer works.
- Print `fit_test.stl` first. Check that:
  - the heart sensor and the motion board drop into their pockets;
  - the velcro slides through both slots and along the channel underneath;
  - the sensor chip shows through the window.

## If something doesn't fit

Open `make_case.py`, change one number at the top, and run it again:

```powershell
python esp32/case/make_case.py
```

| Problem | Number to change |
|---|---|
| A board is too tight or too loose | `SPARE` (now 0.5 mm per side), or the board's own size |
| Velcro won't go through | `STRAP_SLOT` (now 4.5) |
| Lid too tight or too loose | `LID_GAP` (now 0.2). A loose lid can also take a strip of tape |
| The sensor chip is not over the window | `WINDOW` (now 13 × 10 mm), centred on the board |
| Jumper plugs are longer or shorter than 14 mm | `PLUG` (the pod's height follows it) |
| Velcro is thicker than 2 mm | `STRAP_THICK` (the channel follows it) |

Then run `python -m unittest tests.test_case` to check that everything still fits.

## Putting it together

Every board has a pin header soldered on, with the long pins on the side away from the chips. All four boards lie
**chips down**, so the long pins point up and the jumper plugs push on from above.

**Before you start:** cut the short pin ends (under the MAX30102 and the MPU6050) as flush as you can. The floor has a
0.6 mm groove under each pin row, but not more.

From the skin up:

1. **MAX30102** goes into the pocket over the window, **sensor chip facing down** (towards the skin), pins up.
   Fix it with a drop of hot glue at the edges, never over the sensor.
2. **MPU6050** goes into the pocket next to it, chips down, pins up, held with hot glue. It must not wobble, or the
   step count gets noisy.
3. **Battery** lies flat at the USB end. Put tape over it (Kapton or electrical) before anything sits on top.
   Its red and black wires come out at the sensor end.
4. **TP4056** and **ESP32-C3** go chips down on top of the battery.
   - Each one rests on its own USB-C socket at the wall end. Put a pad of double-sided foam tape (about 3 mm) under
     the other end so the board lies level.
   - Push each USB-C socket against its opening in the end wall: the charger on the left, the ESP32 on the right.
   - The C3's BOOT and RESET buttons now face down. You program it over USB, so you don't need them.
5. **Wiring** (push-on jumper wires, no boost module):

   | From | To |
   |---|---|
   | battery red | TP4056 **B+** |
   | battery black | TP4056 **B−** |
   | TP4056 **OUT+** | C3 **5V** |
   | C3 **GND** | MPU6050 GND, MAX30102 GND, TP4056 **OUT−** (one splice) |
   | C3 **3V3** | MPU6050 VCC, MAX30102 VIN (one splice) |
   | C3 **GPIO8** (SDA) | MPU6050 SDA, MAX30102 SDA (one splice) |
   | C3 **GPIO9** (SCL) | MPU6050 SCL, MAX30102 SCL (one splice) |

   - **Battery wires:** cut a female–female jumper in half and solder one half onto each battery wire, with heat-shrink.
   - **Splices:** one ESP32 pin takes only one plug. For each shared line, cut jumpers, twist the bare ends
     together (one end for the ESP32, one per sensor), solder, and cover with heat-shrink. That makes four Y-wires.
   - The C3's own regulator makes 3.3 V from the 3.7–4.2 V battery. In `config.py`, set `I2C_SDA = 8` and `I2C_SCL = 9`.
6. Press the lid on.
   - **No switch:** to turn the band off, pop the lid and unplug the battery's red wire.
   - You charge through the TP4056's port and program through the C3's port, without opening the case.
7. **Thread the strap** (one-piece velcro: plastic buckle, fluffy middle, short hook end):
   1. Hold the pod lid up. Take the hook end of the strap, **fluffy side up**.
   2. Lay it over one strap bar from the outside, push it down through the slot beside that bar (between the bar
      and the wall), slide it along the channel under the pod, come up through the other slot, and go over that bar
      to the outside. The strap now runs **under the battery half** of the pod, fluffy side against the pod, like a
      watch strap. The buckle is too wide for the slots, so always thread the hook end.
      Slide the pod along the strap until the buckle sits at the side of your wrist.
   3. Put it on: the window half of the pod sits on your skin, the strap goes round under your wrist. Pass the hook
      end through the buckle, pull it snug, **fold it back**, and press the hook end onto the fluffy side.

   The 3D page has a **Fasten** slider that shows this last fold.

## Honest limits

- Measured sizes come from you. The TP4056 and C3 sizes are the usual sizes for those boards. Check them against yours before the full print.
- The box has square corners. Sand the edges that touch the skin if they rub.
- The bottom is flat, not curved to the wrist. The velcro holds it snug enough for a demo.
- The pin positions of the TP4056 and C3 in the 3D model are the usual ones. Check the labels printed on your boards.
- Wi-Fi: the C3's antenna sits over the battery inside a plastic box. If Wi-Fi is weak, test with the lid off first.
- Without the boost module, the C3 browns out when the battery is nearly empty (below about 3.4 V). Charge it before a demo.
