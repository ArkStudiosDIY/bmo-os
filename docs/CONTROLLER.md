# Wire the seven-button controller

The Pico H is a USB controller for the Pi 4B. Use normally open tactile switches on two half-size Perma-Proto boards. Each switch connects one Pico GPIO to shared ground while pressed. GP2040-CE provides the input pull-ups, and USB powers the Pico.

## 1. Identify the switch contacts

![Top view of a four-leg tactile switch. The two A legs are permanently connected and the two B legs are permanently connected. Pressing joins A to B.](images/tactile-switch.png)

With USB unplugged, use a multimeter in continuity mode. Find two legs that do not conduct at rest and conduct only when pressed. Those are the two contacts you need. If the meter beeps even when released, you have picked two legs on the same contact or the board is bridging them. Test the switch before choosing a solder position.

## 2. Read the Perma-Proto copper

![Perma-Proto copper map showing separate five-hole groups, the center gap and the long power rails.](images/perma-proto-copper.png)

- At one numbered column, **A–E** share one copper strip and **F–J** share another. The center gap separates them. Neighboring numbered columns are separate.
- The long outer lines of holes are separate rails. Trace the exact row of holes and check continuity before soldering. A printed stripe is a label.
- **Ground can go in any free hole on the same connected ground rail.** The column number is just a convenient location. A neighboring parallel rail, the other half of a split rail, and the rail on another board need a jumper to join them electrically.
- When a switch is soldered directly to the board, both contact groups must stay separate in the released state. If the cap position forces each contact onto the same strip, use insulated pigtails from separate switch contacts and mount the switch so the legs stay electrically isolated from that strip.

The copper diagram shows one representative rail from each side. The real board has two parallel rails per side.

## 3. Flash the Pico and test one button

1. Hold **BOOTSEL** while plugging a **data-capable** micro-USB cable into the Pico H and your computer.
2. Copy the RP2040 **Pico** UF2 to the **RPI-RP2** drive. This build used **GP2040-CE 0.7.12** in XInput mode. [Pico firmware release](https://github.com/OpenStickCommunity/GP2040-CE/releases/tag/v0.7.12) · [GP2040-CE install guide](https://gp2040-ce.info/installation/)
3. Unplug USB. Connect one switch contact to **GP6, physical pin 9**, and the other to **GND, physical pin 8**. Plug it back in.
4. On Windows, open **Win+R → joy.cpl → Xbox 360 controller → Properties → Test**. The button should register only while held. On the Pi, a direction should return to center after release. Finish this first-button check before soldering the rest.

## 4. Wire all seven signals

![Pico H pin positions viewed from both sides](pico-pinout.png)

Orient the Pico with USB at the top and **BOOTSEL facing you**. Count physical pins down the left header from 1. If you flip it over with USB still up, these positions are on the right. [Official Pico layout](https://www.raspberrypi.com/documentation/microcontrollers/pico-series.html#non-wireless-board-layout)

| Physical control | Pico GPIO | Physical pin | Xbox mode | BMO launcher |
| --- | --- | ---: | --- | --- |
| D-pad up | GP2 | 4 | Up | Move up |
| D-pad down | GP3 | 5 | Down | Move down |
| D-pad right | GP4 | 6 | Right | Move right |
| D-pad left | GP5 | 7 | Left | Move left |
| Large red circle | GP6 | 9 | A | Select |
| Small green circle | GP7 | 10 | B | Back |
| Blue triangle | GP10 | 14 | X | Talk on BMO screens or open the RetroArch pause menu |
| Shared ground | GND | 8 | Ground | Connect both board ground networks here |

### Action board shown in the build photos

Read coordinates from the **labeled side** with J at the top and column 1 at the left. The photos show one specific assembly. Use the rail-row positions and continuity checks if your boards or mounts differ.

| Cap | Signal solder pad | Ground contact |
| --- | --- | --- |
| Blue triangle | **I8 → GP10** | Upper inner rail, just above the red stripe |
| Red circle | **B13 → GP6** | Lower inner rail, just below the blue stripe |
| Green circle | **F23 → GP7** | Verify **F21 to F23** is open when released and closed when pressed, then jumper **F21** to the upper inner rail. Hole 20 is an example. |

![Action switch locations and their solder pads marked on the assembled Perma-Proto](images/1-action-solder-pads.png)

### Join the grounds

1. Jumper the action board’s **upper inner ground rail** to its **lower inner ground rail**. The photo uses hole 29 on each.
2. Jumper the action board’s **lower inner rail** to the exact ground rail already used on the D-pad board. The photo uses action-board hole 28 as one convenient landing point.
3. Run a lead from the D-pad ground rail to **Pico GND, physical pin 8**. Check continuity from each chosen ground point to that pin with the Pico unplugged.

![Ground jumper from the action board to the D-pad board, then to Pico GND pin 8](images/2-ground-jumpers.png)

### Wire each signal separately

![Three colored action-button signals routed to Pico pins 9, 10 and 14](images/3-action-to-pico.png)

![Four D-pad signals from the working build routed to Pico pins 4 through 7](images/4-dpad-to-pico.png)

For direct mounting, solder the switch legs from the copper side and take the wire from a free hole on the same contact strip. On the tested D-pad, preserve the electrically isolated Left and Right contact arrangement. Avoid relying on older prototype hole lists when the switch orientation or ground-rail row differs from these photos.

## 5. Verify before closing the case

1. With USB unplugged, check each **signal to shared ground**. It should be open at rest and continuous only while its button is pressed. Confirm neighboring signals are isolated.
2. Connect the Pico to a Pi USB-A port. Press every direction and circular button separately, and check release. The prototype D-pad passed the Pi's four-direction test and BMO received all three action-button inputs.
3. Fit the carrier loosely, then check each cap clicks and returns without rubbing. Pressing the center of the D-pad should meet its pivot without pressing a directional switch.
4. Add strain relief and route wires away from screw tips and pinch points. Recheck the controls after you fit the back.

Games that need more than seven front inputs can use an external controller or the touchscreen game overlay. Follow the [assembly and supplies guide](HARDWARE.md) for revision-specific mounts and fasteners.
