# Camera Module 3

The **Camera** block in Home displays the local CSI camera at 960×540 and 15 fps. It stops the camera when you leave. The launcher keeps frames in memory and does not save a recording.

1. Exit any game, shut the Pi down, and unplug its power.
2. Use the standard **15-pin to 15-pin** ribbon for a Pi 4. The **CAMERA** connector is between the micro-HDMI connectors and the AV jack. Lift the latch, seat the cable straight with the metal contacts facing away from the latch, and close it. Keep the ribbon clear of the enclosure screws. [Official Camera Module 3 quick-start guide](https://www.raspberrypi.com/quickstart/raspberry-pi-camera-module-3/)
3. Power the Pi on. Run **rpicam-hello --list-cameras** in Terminal. Camera Module 3 should be listed as **imx708**. Raspberry Pi OS normally detects it at boot with **camera_auto_detect=1**.
4. Open **Home → Camera**, or say **“Open the camera.”** BMO shows **Live** after it receives the first frame.

If the tools are missing, install **rpicam-apps** with the Raspberry Pi OS package manager. If you see **No cameras available**, power down and reseat both ends of the ribbon. Check the CAMERA connector and latch orientation. If BMO says **Camera is busy**, close other camera apps and select **Retry**.
