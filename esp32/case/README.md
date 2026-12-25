# Wristband case (3D print)

Files made by `make_case.py`:

| File | What it is | Time on a Bambu A1 |
|---|---|---|
| `fit_test.stl` | only the bottom 15 mm: both sensor pockets, the heart sensor's ledges, strap slots and channel, and both USB openings. Print it first | ~40 min |
| `pod_print.stl` | **the base and the lid side by side: prints both in one go** | ~3.5 h |
| `pod_assembly.glb` | the whole band with every part, pin, jumper plug, wire and the strap (fluffy and hook sides in different greens). To look at, not to print (opens in Windows 3D Viewer) | |

Size: **54 × 65 × 38 mm** (69 mm along the strap, counting the strap bars). Fits a 38 mm velcro strap and uses about 292 mm of your 300 mm.

WHY so tall: every board has pins with push-on jumper plugs (about 14 mm each). The plugs stand up, so they set the height.

This version uses the sizes you measured after the first fit test: heart sensor 19 × 14, motion board 25 × 16 (10 pins),
4 mm tall boards (parts underneath), battery 42 × 30 × 3, charger 28 × 17, and 15 × 10 mm USB openings.

## Print settings (Bambu Studio)

- **Filament:** PLA. **Nozzle:** 0.4 mm. **Layer height:** 0.2 mm. **Infill:** 15%. **Walls:** 3.
- **Supports: on**: Support → Enable support, type **normal (auto)**, **On build plate only**. WHY: the strap channel under
  the base is a 40 mm bridge, and without supports it left strings under your first print. "On build plate only" keeps
  supports out of the pockets and USB openings. Pull the support out of the channel after printing (pliers help).
- **Orientation:** as loaded. The base sits on its floor, and the lid sits next to it on its flat plate with the rim up.
  If Bambu Studio asks whether to load it as one object with several parts, either answer works.
- Print `fit_test.stl` first. Check that:
  - the heart sensor sits on its two ledges by its bare left and right edges, with its parts down in the opening and
    the sensor chip level with the bottom of the pod;
  - the motion board drops into its pocket (with 3 mm foam under it, it sits a bit above the pocket's edge);
  - the velcro slides through both slots and along the channel underneath;
  - a USB-C cable plugs through both openings in the end wall.

## If something doesn't fit

Open `make_case.py`, change one number at the top, and run it again:

```powershell
python esp32/case/make_case.py
```

| Problem | Number to change |
|---|---|
| Heart sensor too tight or too loose | `MAX_SPARE` (now 0.3 mm per side) |
| Heart sensor's parts sit on a ledge | `LEDGE` (now 0.5 mm under each bare edge) |
| Motion board too tight or too loose | `MPU_SPARE` (now 0.75 mm per side) |
| Battery too tight or too loose | `SPARE` (now 0.5 mm per side) |
| USB-C cable doesn't reach the port | `USB_HOLE` (now 15 × 10 mm) |
| Velcro won't go through | `STRAP_SLOT` (now 4.5) |
| Lid too tight or too loose | `LID_GAP` (now 0.2). A loose lid can also take a strip of tape |
| Jumper plugs are longer or shorter than 14 mm | `PLUG` (the pod's height follows it) |
| Velcro is thicker than 2 mm | `STRAP_THICK` (the channel follows it) |

Then run `python -m unittest tests.test_case` to check that everything still fits.

## Putting it together

Every board has a pin header soldered on, with the long pins on the side away from the chips. All four boards lie
**chips down**, so the long pins point up and the jumper plugs push on from above.

**Before you start:** cut the short pin ends (under the MAX30102 and the motion board) as flush as you can. Under the
heart sensor they would poke out of the bottom of the pod onto your skin.

Directions below: look down into the open pod with the USB end wall away from you.

From the skin up:

1. **MAX30102** goes into the left pocket, **parts facing down** (towards the skin), pin row towards the battery.
   It rests on two thin ledges by its bare left and right edges; its parts, sensor chip included, sit in the opening
   and touch your skin. Fix it with a drop of hot glue on each ledge, never over the sensor.
2. **Motion board** (GY-9250, 10 pins) goes into the right pocket, chips down, pin row towards the battery.
   First stick two strips of **3 mm double-sided foam tape** under it, on bare board at the two short ends, not on the
   chips. Press it down onto the pocket floor. It must not wobble, or the step count gets noisy.
3. **Battery** lies flat at the USB end, **against the right wall**. Put tape over it (Kapton or electrical) before
   anything sits on top. Its red and black wires come out of its left end: run them towards you along the left
   wall (under the charger), up just before the battery's edge, and over to the charger's B+ and B− pins.
4. **TP4056** and **ESP32-C3** go chips down on top of the battery.
   - Each one rests on its own USB-C socket at the wall end. Put a pad of double-sided foam tape (about 3 mm) under
     the other end so the board lies level.
   - Each USB-C socket sticks out about 1 mm past its board: push it into its opening in the end wall, the charger on
     the left, the ESP32 on the right.
   - The C3's BOOT and RESET buttons now face down. You program it over USB, so you don't need them.
5. **Wiring** (push-on jumper wires, no boost module):

   | From | To |
   |---|---|
   | battery red | TP4056 **B+** |
   | battery black | TP4056 **B−** |
   | TP4056 **OUT+** | C3 **5V** |
   | C3 **GND** | motion board GND, MAX30102 GND, TP4056 **OUT−** (one splice) |
   | C3 **3V3** | motion board VCC, MAX30102 VIN (one splice) |
   | C3 **GPIO8** (SDA) | motion board SDA, MAX30102 SDA (one splice) |
   | C3 **GPIO9** (SCL) | motion board SCL, MAX30102 SCL (one splice) |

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
   3. Put it on: the heart sensor half of the pod sits on your skin, the strap goes round under your wrist. Pass the hook
      end through the buckle, pull it snug, **fold it back**, and press the hook end onto the fluffy side.

   The 3D page has a **Fasten** slider that shows this last fold.

## Honest limits

- The sizes are the ones you measured. The parts under each board are drawn as simple blocks, not their real shapes.
- The box has square corners. Sand the edges that touch the skin if they rub.
- The bottom is flat, not curved to the wrist. The velcro holds it snug enough for a demo.
- The heart sensor's parts touch your skin, with no plastic in between. Keep the bottom dry, and wipe off sweat after
  wearing it.
- Wi-Fi: the C3's antenna sits over the battery inside a plastic box. If Wi-Fi is weak, test with the lid off first.
- Without the boost module, the C3 browns out when the battery is nearly empty (below about 3.4 V). Charge it before a demo.
