# BMO v2 parts and assembly

This parts list matches the **Pi 4B + 52Pi EP-0186** with the two-board USB controller. Check connector positions, cap travel, and fastener depth on your own print before ordering or closing the case.

## Electronics and supplies

| Qty | Part | Build notes |
| ---: | --- | --- |
| 1 | Raspberry Pi 4 Model B | Runs Raspberry Pi OS and BMO. Allow room for ventilation and the cooler you use. |
| 1 | Pi 4-compatible 5.1 V / 3 A USB-C supply | Power the Pi at its USB-C input. |
| 1 | 32 GB or larger microSD | This build uses 64 GB. Choose more space if your library needs it. |
| 1 | 52Pi 7-inch Portable Screen V2, EP-0186, 1024×600 | Verified screen model. Micro Center SKU 787895. Connect micro-HDMI for picture and USB data for touch. |
| 1 set | Micro-HDMI-to-HDMI cable or matching screen adapter, touch USB data lead, screen power lead as required | Start with the included screen interconnects. Keep cable connectors accessible. |
| 1 | Raspberry Pi Pico H (RP2040) | Header-equipped USB controller. Micro Center SKU 412213. |
| 1 | USB-A to micro-USB **data** cable | Pico to Pi. Belkin charge/sync example, SKU 527861. |
| 7 | Normally open 6 × 6 × 4.3 mm tactile switches, plus spares | Four directional, three action buttons. Check leg pitch and height. The prototype used the Inland assortment, SKU 221788. |
| 2 | Adafruit half-size Perma-Proto boards | One D-pad board and one action board. Micro Center three-pack SKU 819748. |
| 1 set | Flexible insulated wire, 2.54 mm female jumper sockets, heat shrink | Seven signal leads, local ground jumpers, a board-to-board ground jumper, and a ground lead to the Pico. |
| 1 optional | Raspberry Pi Camera Module 3 with standard 15-pin to 15-pin CSI ribbon | Raspberry Pi 4 uses the full-width connector. Verify ribbon length and mount clearance. The preview code was tested on the Pi with sample frames. The installed camera feed and mount remain to be verified. |
| 1 optional | USB microphone | Connect directly to the Pi for voice. The prototype detected a heyday USB microphone. |
| 1 optional | USB or Bluetooth gamepad | Useful for games that need Start, Select, triggers, or analog sticks. Display speakers or a Bluetooth speaker can handle audio. |
| 1 set | Printed shell, faceplate, rear cover, removable port covers, brackets, bridge washers, button carrier, D-pad pivot, and caps | Use matched files from the same mechanical revision. |
| 1 set | Soldering iron, electronics solder, wire cutter/stripper, multimeter, screwdriver | Use the meter to check signals and rail continuity before connecting USB. Use a depth stop and an M3 heat-set tip for the insert-ready variant. |

## Fasteners and print material

| Part | Quantity for the documented build | Use |
| --- | --- | --- |
| 1.75 mm PLA | About 1 kg plus fit-test material | Prototype print estimate. Turquoise body, black lettering, yellow D-pad, red/green/blue caps, and blue rigid limbs. |
| M2.5 screws and metal washers | 4 each | Gold screen posts. Check usable thread depth with the bracket stack in place. |
| M3 screws and metal washers | 4 each | Screen bracket roots. Match the retention method on the front print. |
| 0.5 mm nonconductive silicone sheet | Small strips | Cushion the opaque glass border against the printed landing. |
| Printed bridge washers and screen brackets | 4 each | The bridge washer fits between the metal washer and bracket. The bracket foot rests on its frame post. |
| M2 × 8 or M2 × 10, M2 nuts, thin washers | 4 sets | Trial lengths for the direct-mount controller PCBs. M2 × 12 works only if the protruding ends clear the case and wiring. |
| M2 × 12 screws and M2 nuts | 2 sets | D-pad pivot bridge. Use insulating rings or spacers where fasteners could meet copper. |
| Short M3 × 4 mm brass inserts, about 4.2 mm OD | 4 | Insert-ready carrier; establish pilot fit on a print coupon first. |
| M3 × 12 screws and printed 2.4 mm spacers | 4 per insert-ready carrier | Match the specific carrier stack. Check blind depth and grip before tightening. |
| M3 × 12 screws, M3 washers, M3 nuts | 8 each | Two split side-port covers. |
| M3 × 35 screws, washers, M3 nuts | 4 screws, 6 washers, 4 nuts | Rigid arms and feet. Check against the printed joints. |
| M3 × 16 and M4 × 6 case fasteners | Up to 8 each, revision dependent | Check each joint for retention and clearance. |
| Cable ties or removable straps and soft edge liner | As needed | Support cables with slack and protect jackets at inserts. |

## Build in this order

1. **Bench-test the electronics.** Boot the Pi, connect HDMI and the USB touch lead, then verify picture and touch before mounting the screen. [52Pi EP-0186 documentation](https://wiki.52pi.com/index.php?title=EP-0186)
2. **Print a small fit test first.** The all-PLA X2D baseline uses a 0.4 mm nozzle, 0.20 mm layers, four walls, and 15% infill at 100% scale. Print the screen corner, insert coupon and button fit test before committing to the full shell.
3. **Dry-fit the screen.** The prototype measured about 10 mm from front glass to the rear end of a brass post, and about 30 mm overall with the Pi attached. Place silicone on the opaque border landing. From the screw head, the stack is metal washer → printed bridge washer → bracket → gold screen post. Seat the bracket foot on its frame post and check that nothing presses on the active glass.
4. **Build and mount the controller.** Follow the [illustrated wiring guide](CONTROLLER.md) and test every press and release. The labeled board faces and plungers face the caps. The copper and solder face the back. Dry-fit the carrier and pivot, and keep the exposed screw ends away from copper.
5. **Install optional camera and mic.** Follow [Camera setup](CAMERA.md) before closing the enclosure. Provide room for the CSI ribbon to turn gently, and verify camera detection with the rear open. Plug the mic into USB.
6. **Close the case last.** Route HDMI, touch, USB and camera leads with slack. Confirm the rear and side covers still open, verify picture and touch, test all seven inputs again, and check airflow while running a game.

![Exploded view of the three-piece BMO shell and removable access panels](images/enclosure-access.png)

The published build uses the all-PLA enclosure revision. For the matching shell, caps, and print plates, DM [@IVENEVER3DPRINTED](https://www.instagram.com/ivenever3dprinted/) and ask for the **Pi 4B / EP-0186 two-board carrier**. [Original enclosure source and license](https://github.com/KatzCreates/BMOctoprint)
