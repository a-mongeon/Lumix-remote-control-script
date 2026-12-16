# Lumix remote control script

A Python script to remotely control a **Panasonic Lumix GX8** camera over its Wi-Fi, by talking directly to the camera's `cam.cgi` HTTP API — without going through the official mobile app.

It can pair with the camera, trigger a shot, and run an intervalometer session (handy for astrophotography and timelapses).

## Background

This script comes from a reverse-engineering study of the **Panasonic Image App**, published on info-sec.fr: [Rétro-ingénierie de l'application Panasonic Image App](https://www.info-sec.fr/index.php/2023/12/07/retro-ingenierie-de-lapplication-panasonic-image-app/) (in French). Analysing the network traffic between the app and the camera made it possible to reconstruct the protocol: SSDP discovery, pairing, then shooting commands, all over plain HTTP.

## Features

- Automatic discovery of the camera on the network (SSDP / UPnP).
- Pairing with the camera.
- Triggering a shot remotely.
- Configurable intervalometer (total duration and interval between shots).

## Requirements

- Python 3
- The [`requests`](https://pypi.org/project/requests/) and [`ssdpy`](https://pypi.org/project/ssdpy/) libraries

```bash
pip install requests ssdpy
```

## Usage

1. Enable Wi-Fi remote mode on the GX8, then **connect your machine to the Wi-Fi access point created by the camera**.
2. Run the script:
   ```bash
   python3 lumix-remote-control.py
   ```
3. Pick an option from the menu:
   - `1` — Pair with the camera
   - `2` — Take a shot
   - `3` — Set up an intervalometer session
   - `4` — Quit

> **First pairing:** the very first time a machine connects, the camera shows a confirmation prompt on its screen. Accept it, then run the pairing again (option `1`). Subsequent connections are automatic.

## How it works

The camera exposes a web server that responds on `cam.cgi`. The script chains:

1. **Discovery** — an SSDP `M-SEARCH` request locates the camera and retrieves its UPnP description document (IP address, UDN).
2. **Pairing** — `cam.cgi?mode=accctrl&type=req_acc` registers the client (identified by an ID in the form `4D454930-0100-1000-8001-<MAC>`), followed by `setsetting&type=device_name` to finalise the connection.
3. **Shooting** — `cam.cgi?mode=camcmd&value=capture` releases the shutter. The intervalometer repeats this command at a fixed interval.

## Security notes

This project has an educational focus on IoT security. Notable points observed during the reverse engineering:

- After pairing, authentication relies solely on an identifier (UUID and/or MAC address) sent **in clear text**.
- Actions are triggered by plain **GET requests with no application-level authentication**.
- The camera's MAC address leaks in the SSDP exchange, the URL and the UDN.
- The only real barrier is the **WPA** password of the camera's Wi-Fi access point.

## Known limitations

- Developed and used with a **Lumix GX8**. Other Wi-Fi Lumix bodies share the same `cam.cgi` API, but compatibility has not been verified.
- The camera accepts **only one device** connected to its Wi-Fi access point.
- On a very long intervalometer session, the stability of the connection with the camera remains to be confirmed depending on the model.

## Disclaimer

Unofficial project, not affiliated with Panasonic, provided as-is for experimentation and learning. Use at your own risk.

## Author

[a-mongeon](https://github.com/a-mongeon)
