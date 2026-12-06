# Seven-button USB controller

Flash a **Pico or Pico H (RP2040)** with the Pico build of GP2040-CE. Hold **BOOTSEL**, connect it to the computer with a USB data cable, then release BOOTSEL when the RPI-RP2 drive appears. Copy the Pico UF2 from the release to that drive. This build used version 0.7.12 in XInput mode. [Firmware and source](https://github.com/OpenStickCommunity/GP2040-CE/releases/tag/v0.7.12) · [Wiring documentation](https://gp2040-ce.info/controller-build/wiring/)

## Wire the switches

![Pico H pin positions from both sides](pico-pinout.png)

Put the USB port at the top with **BOOTSEL facing you**. All physical pins below are on the **left header**, counted from the top. Looking at the opposite face with USB still at the top puts these same pins on the right. [Official Pico layout](https://www.raspberrypi.com/documentation/microcontrollers/pico-series.html#non-wireless-board-layout)

| Button | GPIO | Physical pin |
| --- | --- | --- |
| Up | GP2 | 4 |
| Down | GP3 | 5 |
| Right | GP4 | 6 |
| Left | GP5 | 7 |
| Common ground | GND | 8 |
| Red / A | GP6 | 9 |
| Green / B | GP7 | 10 |
| Blue / X | GP10 | 14 |

Each switch closes a circuit between its assigned GPIO and GND when pressed. Identify the two separate contacts on each four-leg switch before soldering. Solder one contact to signal and the other to a ground rail. Join the two boards' chosen ground rails with one jumper, then run a single lead from that shared ground to Pico physical pin 8. Use USB for power and data.

```text
Pico GPIO ─── switch contact 1   contact 2 ─── local ground rail
D-pad rail ─── action-button rail
D-pad rail ─── Pico GND pin 8
```

**D-pad side switches:** Keep their centers and height aligned with the cap. The original direct-solder Left/Right holes on the Perma-Proto tied both contacts together through the board copper. Use two leads on verified separate switch contacts and keep the switch terminals electrically isolated from the PCB strips. Secure the switches mechanically so they sit at the same height as Up and Down. A switch mounted across the inner rail and J row worked as a bench test. Confirm fit under the cap before adopting that position in the case. [Adafruit Perma-Proto layout](https://learn.adafruit.com/breadboards-for-beginners/perma-protos)

## Test in this order

1. With the Pico disconnected, continuity from each signal lead to common ground should be open at rest and closed only while that switch is pressed.
2. On Windows, run `joy.cpl`, select the Xbox 360 controller and open **Properties → Test**. Verify each direction in **Point of View Hat**, each action button, and neutral on release.
3. Plug the Pico into a Raspberry Pi 4B USB-A port. Verify navigation in BMO and input in a game you supplied. The project Pi recorded all four distinct directions returning to neutral over USB during its live D-pad test.
