# Wristband case (3D print)

Files made by `make_case.py`:

| File | What it is | Time on a Bambu A1 |
|---|---|---|
| `fit_test.stl` | only the bottom 5 mm: sensor pockets, skin window, strap slots. Print it first | ~15 min |
| `pod_print.stl` | **the base and the lid side by side: prints both in one go** | ~2–2.5 h |
| `pod_assembly.glb` | the whole band with every part, wire and the strap. To look at, not to print (opens in Windows 3D Viewer) | |

Size: **50 × 64 × 21 mm** (65 mm along the strap, counting the strap bars). Fits a 38 mm velcro strap.

## Print settings (Bambu Studio)

- **Filament:** PLA. **Nozzle:** 0.4 mm. **Layer height:** 0.2 mm. **Infill:** 15%. **Walls:** 3.
- **Supports: off.** Nothing needs them. The USB-C openings are short bridges.
- **Orientation:** as loaded. The base sits on its floor, and the lid sits next to it on its flat plate with the rim up.
  If Bambu Studio asks whether to load it as one object with several parts, either answer works.
- Print `fit_test.stl` first. Check that:
  - the heart sensor and the motion board drop into their pockets;
  - the velcro slides through both slots;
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
| Pins + wires don't fit under the lid | `INNER` height (now 17 mm) |

Then run `python -m unittest tests.test_case` to check that everything still fits.

## Putting it together

From the skin up:

1. **MAX30102** goes into the pocket over the window, **sensor facing down** (towards the skin) and pins pointing up.
   - If the pins were soldered on the sensor side, the board can't lie flat. Unsolder them, or cut them flush on that side.
   - Fix it with a drop of hot glue at the edges, never over the sensor.
2. **MPU6050** goes into the pocket next to it, pins up, held with hot glue. It must not wobble, or the step count gets noisy.
3. **Battery** lies flat at the USB end. Put tape over it (Kapton or electrical) before anything sits on top.
4. **TP4056** and **ESP32-C3** go on top of the battery, with double-sided tape.
   - Push each board's USB-C port against its opening in the end wall: the charger on the left, the ESP32 on the right.
   - With the end wall facing you, the window (sensor end) is at the far end.
5. **Wiring (no boost module):**
   - battery → TP4056 **B+ / B−**;
   - TP4056 **OUT+** → C3 **5V** pin, **OUT−** → **GND**.

   The C3's own regulator makes 3.3 V from the 3.7–4.2 V battery. Both sensors go to **3V3, GND, SDA, SCL**.
6. Press the lid on.
   - **No switch:** to turn the band off, pop the lid and unplug the battery connector.
   - You charge through the TP4056's port and program through the C3's port, without opening the case.
7. **Thread the strap** (one-piece velcro with a plastic buckle):
   1. Lay it across the lid, fluffy side up.
   2. Push the hook end down through one slot (between the bar and the wall), round under the wrist, and up through the other slot. The buckle end is too wide for the slots, so always thread the hook end.
   3. On the wrist, pass the hook end through the buckle, pull it snug, fold it back and press it onto the fluffy side.

   The strap never runs under the pod, so the heart sensor touches the skin, and it holds the lid on.

## Honest limits

- Measured sizes come from you. The TP4056 and C3 sizes are the usual sizes for those boards. Check them against yours before the full print.
- The box has square corners. Sand the edges that touch the skin if they rub.
- The bottom is flat, not curved to the wrist. The velcro holds it snug enough for a demo.
- Without the boost module, the C3 browns out when the battery is nearly empty (below about 3.4 V). Charge it before a demo.
