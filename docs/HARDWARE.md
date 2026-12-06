# Parts and assembly

| Qty | Part | What it does |
| --- | --- | --- |
| 1 | Raspberry Pi 4 Model B | Runs the BMO launcher and emulators |
| 1 | 52Pi 7-inch Portable Screen V2, EP-0186, 1024 × 600 | Display and USB touch input |
| 1 | 32 GB or larger microSD card | Raspberry Pi OS and storage. The prototype uses 64 GB. |
| 1 | Pi 4-compatible 5.1 V / 3 A USB-C power supply | Powers the Pi |
| 1 set | Pi 4 micro-HDMI connection, screen touch USB data lead, and screen power lead as needed by your screen configuration | Connects the display, touch, and power |
| 1 | Raspberry Pi Pico H (RP2040) | Turns the switches into a USB controller |
| 1 | USB-A to micro-USB data cable | Connects the Pico H to the Pi or test PC |
| 7 | Normally open 6 × 6 × 4.3 mm tactile switches | Four directions and three action buttons |
| 2 | Adafruit half-size Perma-Proto boards | One for the D-pad and one for the action buttons |
| 1 set | Flexible insulated wire and female 2.54 mm jumper sockets | Switch signals and common ground |
| 1 set | Matching printed PLA enclosure, caps, D-pad pivot, button carrier, screen brackets and rear cover | Mounts and protects the hardware |
| 1 set | Fasteners for the enclosure revision you receive | See the prototype details below |

A soldering iron, solder, wire cutters, wire stripper, screwdriver and multimeter cover the electronics assembly. Use an M3 heat-set tip if your carrier revision uses brass inserts. Use insulating spacers or washers anywhere metal hardware can touch PCB copper.

## Fit and assembly order

1. Connect the screen outside the enclosure and verify picture and touch. Follow the screen's wiring documentation. The prototype measured about 30 mm overall with the Pi attached and about 10 mm from the glass to the top of a rear brass screen post. Dry-fit the exact hardware and cables you plan to use. [52Pi EP-0186 documentation](https://wiki.52pi.com/index.php?title=EP-0186)
2. Fit the glass behind the front opening. Attach the screen brackets to the screen's threaded posts and the printed front. The prototype used M2.5 machine screws at the screen and M3 at the bracket-to-plastic joint. Choose screw lengths after checking the bracket stack and available thread depth.
3. Dry-fit both button boards and caps. The switch plungers face the front and the D-pad bridge pivot faces the back of the cross-shaped cap. Each arm must press one switch and release freely. Complete the [controller test](CONTROLLER.md) before closing the body.
4. The tested carrier hardware uses M2 × 12 mm screws at PCB and bridge points. The through-hole version uses matching M2 nuts. Some front revisions use short M3 × 4 mm heat-set inserts with 4.2 mm nominal outside diameter and M3 × 12 mm carrier screws. Try an insert in a coupon first. Fit the front-to-shell and rear cover screws to the revision received, checking screw depth before tightening.
5. Route the cables with the removable port inserts and rear cover in place. Keep connectors accessible and relaunch BMO for a final direction and touch test.

## Hardware for the all-PLA shell

Use the following quantities as a starting list for the rigid-limb shell. Confirm them against the enclosure revision you receive before ordering.

| Part | Quantity | Use |
| --- | --- | --- |
| PLA | About 1 kg, plus extra for fit tests | X2D project estimate including supports and brim |
| M2.5 screws and washers | 4 each | Screen posts. Verify thread depth with the supplied brackets. |
| M3 screws and washers | 4 each | Screen bracket roots. Match the printed posts. |
| 0.5 mm nonconductive silicone sheet | Small strips | Screen border pad |
| M3 × 12 screws, M3 washers, M3 nuts | 8 each | Split side port covers |
| M3 × 35 screws, M3 washers, M3 nuts | 4 screws, 6 washers, 4 nuts | Rigid arms and feet. Verify grip on the actual print. |
| M2 × 12 screws and insulating M2 rings | 6 screws plus rings as needed | Four PCB mounts and two D-pad bridge mounts |
| M2 nuts | 6 | Through-hole carrier variant |
| M3 × 12 screws and short M3 × 4 × 4.2 brass inserts | 4 each | Insert-ready carrier-to-front joint |
| M3 × 16 and M4 × 6 case fasteners | Up to 8 each, revision-dependent | Original case joints. Confirm captive mounting or insert provisions. |
| Cable ties and soft edge liner | As needed | Cable routing and edge protection |

The front-to-shell joint is separate from the button carrier. Early shell revisions have smooth front holes. Check the supplied retention method before assembly. The source M3 × 16 length alone does not create a threaded joint.

For the X2D, the all-PLA baseline uses a 0.4 mm nozzle, 0.20 mm layers, four walls and 15% infill. Print a screen/bracket and button test first. Use the orientation and supports supplied with your enclosure revision.

For enclosure files and revision-specific print plates, DM [@IVENEVER3DPRINTED](https://www.instagram.com/ivenever3dprinted/).
