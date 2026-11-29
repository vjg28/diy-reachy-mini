# Bill of materials

<h3 align="center">Everything for one robot: <!--var:cost_inr-->~₹8,800<!--/var--> (<!--var:cost_usd-->~$93<!--/var-->)</h3>

<table>
  <tr>
    <td align="center" width="16%"><a href="#electronics"><img src="../media/bom/mg90s-servo.jpg" alt="Electronics" width="100%"></a><br><b><a href="#electronics">Electronics</a></b><br><!--var:cost_inr_electronics-->₹4,228<!--/var--></td>
    <td align="center" width="16%"><a href="#sound"><img src="../media/bom/speaker-2in.jpg" alt="Sound" width="100%"></a><br><b><a href="#sound">Sound</a></b><br><!--var:cost_inr_sound-->₹874<!--/var--></td>
    <td align="center" width="16%"><a href="#power"><img src="../media/bom/adapter-5v-5a.jpg" alt="Power" width="100%"></a><br><b><a href="#power">Power</a></b><br><!--var:cost_inr_power-->₹1,021<!--/var--></td>
    <td align="center" width="16%"><a href="#cables"><img src="../media/bom/usb-c-cable-90deg.jpg" alt="Cables" width="100%"></a><br><b><a href="#cables">Cables</a></b><br><!--var:cost_inr_cables-->₹333<!--/var--></td>
    <td align="center" width="16%"><a href="#hardware"><img src="../media/bom/bearing-6012zz.jpg" alt="Hardware" width="100%"></a><br><b><a href="#hardware">Hardware</a></b><br><!--var:cost_inr_hardware-->₹1,264<!--/var--></td>
    <td align="center" width="16%"><a href="#body"><img src="../media/bom/pla-plus-light-gray.jpg" alt="Body" width="100%"></a><br><b><a href="#body">Body</a></b><br><!--var:cost_inr_body-->₹1,059<!--/var--></td>
  </tr>
</table>

> [!NOTE]
> **New to the robot?** Read [How it works](../docs/HOW_IT_WORKS.md) first. This list is much easier to follow once you know what each part does and where it goes.

I've kept this list as affordable as I could. Each row says where I bought the part, and most parts are sold in other shops too. If you can't get the exact same one, you may have to adjust a few things to make another fit.

> [!TIP]
> **Buy locally if you can.** Local shops are much cheaper for wires, screws, nuts and M3 threaded rod. Electronic boards cost about the same. No shops near you? Everything below is online.

## Before you start

You'll also need these. They aren't in the total.

| You'll need | For |
| --- | --- |
| **A 3D printer**, or somewhere to get parts printed | every printed part |
| **A soldering iron** and solder (a simple one is enough) | the header card and a few wires |
| **A multimeter** | checking the wiring before you power on |
| **Sandpaper** or sanding tools | finishing the prints |
| **A laptop** and a USB cable | running the robot |

## Electronics

<!--bom:Electronics-->
| | Item | Qty | ₹ | Where | Notes |
| --- | --- | --- | --- | --- | --- |
| <a href="https://robu.in/product/towerpro-mg90s-mini-digital-servo-motor-180-rotation-standard-quality/"><img src="../media/bom/mg90s-servo.jpg" alt="TowerPro MG90S servo, metal gear, 180° (not 360°)" width="80"></a> | TowerPro MG90S servo, metal gear, 180° (not 360°) | 9 | 1,134 | [Robu](https://robu.in/product/towerpro-mg90s-mini-digital-servo-motor-180-rotation-standard-quality/) | 6 head, 1 body, 2 antennas. Each comes with horns and pointy ear screws |
| <a href="https://thinkrobotics.com/products/ov4689-4mp-usb-camera-a-92-fov-type-c-sh1-0-4pin-header"><img src="../media/bom/ov4689-camera.jpg" alt="Waveshare OV4689 4 MP USB camera (A), M12 lens" width="80"></a> | Waveshare OV4689 4 MP USB camera (A), M12 lens | 1 | 2,249 | [ThinkRobotics](https://thinkrobotics.com/products/ov4689-4mp-usb-camera-a-92-fov-type-c-sh1-0-4pin-header), [Robu](https://robu.in/product/waveshare-ov4689-4mp-usb-camera-a-92deg-fov-supports-type-c-port-and-sh10-4pin-header-distortion-free-plug-and-play/) | 25 x 25 mm board, USB-C. Robu sells it for ₹2,449 (out of stock when I checked) |
| <a href="https://robu.in/product/rp2040-zero-for-raspberry-pi-microcontroller-with-soldering/"><img src="../media/bom/rp2040-zero.jpg" alt="Waveshare RP2040-Zero" width="80"></a> | Waveshare RP2040-Zero | 1 | 281 | [Robu](https://robu.in/product/rp2040-zero-for-raspberry-pi-microcontroller-with-soldering/) | the servo controller |
| <a href="https://robu.in/product/usb2-0-hub-ph2-0-usb-hub-splitter-module/"><img src="../media/bom/usb-hub.jpg" alt="USB 2.0 hub, 4 ports" width="80"></a> | USB 2.0 hub, 4 ports | 1 | 465 | [Robu](https://robu.in/product/usb2-0-hub-ph2-0-usb-hub-splitter-module/) | the board that arrives has a USB-C input, although the listing shows a PH2.0 plug. 46 x 29 x 15 mm |
| <a href="https://robu.in/product/usb-type-c-breakout-board-downstream-connection/"><img src="../media/bom/usb-c-breakout.jpg" alt="USB-C breakout with 5.1 kΩ CC resistors" width="80"></a> | USB-C breakout with 5.1 kΩ CC resistors | 1 | 99 | [Robu](https://robu.in/product/usb-type-c-breakout-board-downstream-connection/) | without the resistors a laptop won't turn its 5 V on |
<!--/bom-->

## Sound

<!--bom:Sound-->
| | Item | Qty | ₹ | Where | Notes |
| --- | --- | --- | --- | --- | --- |
| <a href="https://www.amazon.in/dp/B0D8BLDV8N"><img src="../media/bom/usb-sound-card.jpg" alt="USB sound card" width="80"></a> | USB sound card | 1 | 267 | [Amazon](https://www.amazon.in/dp/B0D8BLDV8N) | needs a mic input and a headphone output. Cards from ₹199 to ₹487 all work, e.g. a Zeitel (₹487) |
| <a href="https://robu.in/product/pam8403-5v-two-channel-stereo-mini-class-d-3w3w-audio-amplifier/"><img src="../media/bom/pam8403-amp.jpg" alt="PAM8403 amplifier board" width="80"></a> | PAM8403 amplifier board | 1 | 19 | [Robu](https://robu.in/product/pam8403-5v-two-channel-stereo-mini-class-d-3w3w-audio-amplifier/), [Robocraze](https://robocraze.com/products/pam8403-digital-power-amplifier) | no volume knob: volume is set in software |
| <a href="https://www.amazon.in/dp/B09SXWMJQB"><img src="../media/bom/aux-cable.jpg" alt="3.5 mm stereo AUX cable" width="80"></a> | 3.5 mm stereo AUX cable | 1 | 76 | [Amazon](https://www.amazon.in/dp/B09SXWMJQB) | one end is cut anyway, so a longer cable is fine: cut it to 50-60 cm and solder it to the amp's L/G/R pads. Check the colours with a multimeter |
| <a href="https://www.amazon.in/dp/B0C8TYHJBL"><img src="../media/bom/lapel-mic.jpg" alt="Lapel mic (Humble HB-M01)" width="80"></a> | Lapel mic (Humble HB-M01) | 1 | 258 | [Amazon](https://www.amazon.in/dp/B0C8TYHJBL) | plugs into the sound card through the Y splitter |
| <a href="https://www.amazon.in/dp/B08BCKN299"><img src="../media/bom/y-splitter.jpg" alt="3.5 mm 2-to-1 Y splitter (Sounce)" width="80"></a> | 3.5 mm 2-to-1 Y splitter (Sounce) | 1 | 123 | [Amazon](https://www.amazon.in/dp/B08BCKN299) | lets the mic plug into the sound card without soldering |
| <a href="https://www.amazon.in/dp/B0BN44HPF9"><img src="../media/bom/speaker-2in.jpg" alt="2&quot; 4 Ω 5 W speaker, round, metal" width="80"></a> | 2" 4 Ω 5 W speaker, round, metal | 1 | 131 | [Amazon](https://www.amazon.in/dp/B0BN44HPF9) | the speaker tray is made for this one. The listing's description says 1 inch, but the speaker that arrives is 2 inch |
<!--/bom-->

## Power

<!--bom:Power-->
| | Item | Qty | ₹ | Where | Notes |
| --- | --- | --- | --- | --- | --- |
| <a href="https://www.amazon.in/dp/B0H2Z87PXM"><img src="../media/bom/adapter-5v-5a.jpg" alt="5 V 5 A adapter, 5.5 x 2.1 mm plug (Callsa)" width="80"></a> | 5 V 5 A adapter, 5.5 x 2.1 mm plug (Callsa) | 1 | 649 | [Amazon](https://www.amazon.in/dp/B0H2Z87PXM) | a 5 V adapter with more current (6-8 A) works too |
| <a href="https://robu.in/product/2-1x5-5mm-dc-power-jack-dc-socket-panel-mount/"><img src="../media/bom/dc-jack.jpg" alt="Panel DC jack, 5.5 x 2.1 mm" width="80"></a> | Panel DC jack, 5.5 x 2.1 mm | 1 (pack of 5) | 29 | [Robu](https://robu.in/product/2-1x5-5mm-dc-power-jack-dc-socket-panel-mount/) | 3 lugs: centre +, sleeve −, switch (unused) |
| <a href="https://robu.in/product/kcd11-ac-250v-3a-2-pin-spst-snap-in-mini-boat-rocker-switch/"><img src="../media/bom/rocker-switch.jpg" alt="KCD11 mini rocker switch" width="80"></a> | KCD11 mini rocker switch | 1 (pack of 10) | 69 | [Robu](https://robu.in/product/kcd11-ac-250v-3a-2-pin-spst-snap-in-mini-boat-rocker-switch/) |  |
| <a href="https://robu.in/product/single-side-prototype-paper-copper-pcb-universal-experiment-matrix-circuit-board-5x7cm-brand/"><img src="../media/bom/perfboard.jpg" alt="Perfboard 5 x 7 cm" width="80"></a> | Perfboard 5 x 7 cm | 1 | 43 | [Robu](https://robu.in/product/single-side-prototype-paper-copper-pcb-universal-experiment-matrix-circuit-board-5x7cm-brand/) | cut to 15 x 5 holes |
| <a href="https://robu.in/product/2-54mm-1x40-pin-male-single-row-straight-short-header-strip-pack-of-3/"><img src="../media/bom/male-header.jpg" alt="1 x 40 straight male header" width="80"></a> | 1 x 40 straight male header | 1 (pack of 3) | 9 | [Robu](https://robu.in/product/2-54mm-1x40-pin-male-single-row-straight-short-header-strip-pack-of-3/) | three 1 x 9 strips make the 3 x 9 servo header |
| <a href="https://robu.in/product/kf301-2-pin-5-08mm-pitch-plug-in-screw-terminal-block-connector-pack-of-5/"><img src="../media/bom/screw-terminal.jpg" alt="KF301 2-pin screw terminal" width="80"></a> | KF301 2-pin screw terminal | 1 | 9 | [Robu](https://robu.in/product/kf301-2-pin-5-08mm-pitch-plug-in-screw-terminal-block-connector-pack-of-5/) | servo power in |
| <a href="https://www.amazon.in/dp/B0FBLG72DJ"><img src="../media/bom/servo-extension.jpg" alt="Servo extension leads, 30 cm" width="80"></a> | Servo extension leads, 30 cm | 2 | 60 | [Amazon](https://www.amazon.in/dp/B0FBLG72DJ) | antennas, down the neck. If you can't find them, female-to-male jumper wires work too |
| <a href="https://robu.in/product/bread-board-jumper-wire-20-cm-x-20-female-to-female/"><img src="../media/bom/jumper-wires.jpg" alt="Female-female jumper wires, 20 cm" width="80"></a> | Female-female jumper wires, 20 cm | 20 | 39 | [Robu](https://robu.in/product/bread-board-jumper-wire-20-cm-x-20-female-to-female/) |  |
| <a href="https://robu.in/product/18awg-high-voltage-silicone-wire-3000v-red/"><img src="../media/bom/silicone-wire.jpg" alt="18 AWG silicone wire, red + black" width="80"></a> | 18 AWG silicone wire, red + black | 1 m each | 114 | [Robu (red)](https://robu.in/product/18awg-high-voltage-silicone-wire-3000v-red/), [Robu (black)](https://robu.in/product/18awg-high-voltage-silicone-wire-3000v-black/) | adapter to the header card. Silicone stays flexible, so it bends easily inside the robot |
<!--/bom-->

## Cables

Three USB cables. The AUX cable is under Sound.

<!--bom:Cables-->
| | Item | Qty | ₹ | Where | Notes |
| --- | --- | --- | --- | --- | --- |
| <a href="https://www.amazon.in/dp/B0C5M5R1ML"><img src="../media/bom/usb-c-cable-25cm.jpg" alt="Short USB-A to USB-C cable, 25 cm (twance, PVC)" width="80"></a> | Short USB-A to USB-C cable, 25 cm (twance, PVC) | 1 | 139 | [Amazon](https://www.amazon.in/dp/B0C5M5R1ML) | camera to hub |
| <a href="https://www.amazon.in/dp/B0GKQ4VF41"><img src="../media/bom/usb-c-cable-90deg.jpg" alt="90° USB-A to USB-C cable, 50 cm (ikis)" width="80"></a> | 90° USB-A to USB-C cable, 50 cm (ikis) | 1 | 141 | [Amazon](https://www.amazon.in/dp/B0GKQ4VF41) | hub to the RP2040: a straight plug doesn't fit |
| <a href="https://robocraze.com/products/usb-a-to-type-c-fast-charging-high-speed-data-cable"><img src="../media/bom/usb-c-cable-1m.jpg" alt="USB-A to USB-C data cable, 1 m" width="80"></a> | USB-A to USB-C data cable, 1 m | 1 | 53 | [Robocraze](https://robocraze.com/products/usb-a-to-type-c-fast-charging-high-speed-data-cable), [Amazon](https://www.amazon.in/dp/B0CR7N9MD9) | cut it: the C end feeds the hub, the cut end goes to the USB-C board in the foot. It must carry data: a charge-only cable won't work |
<!--/bom-->

## Hardware

I found two online shops that sell screws by the piece: OnlyScrews and Omrook. If a screw isn't there, Robu has it too, but it costs much more. The counts below include a few spares. I used Phillips pan heads; Allen socket heads work too. Joint by joint in [screws.md](screws.md).

**A local hardware shop is much cheaper** for screws, nuts and threaded rod than anything online.

<!--bom:Hardware-->
| | Item | Qty | ₹ | Where | Notes |
| --- | --- | --- | --- | --- | --- |
| <a href="https://www.amazon.in/dp/B0BQR54WRB"><img src="../media/bom/bearing-6012zz.jpg" alt="6012ZZ ball bearing, 60 x 95 x 18 mm" width="80"></a> | 6012ZZ ball bearing, 60 x 95 x 18 mm | 1 | 449 | [Amazon](https://www.amazon.in/dp/B0BQR54WRB) | 6012-2RS works too |
| <a href="https://www.amazon.in/dp/B07QC24362"><img src="../media/bom/rc-ball-links.jpg" alt="M3 RC ball links + balls" width="80"></a> | M3 RC ball links + balls | 12 + 12 | 560 | [Amazon](https://www.amazon.in/dp/B07QC24362), [Flyrobo](https://www.flyrobo.in/6x15-m3-nylon-metal-ball-head-buckle-linkage-rod-tie) | Flyrobo is the cheaper one |
| <img src="../media/bom/m3-threaded-rod.jpg" alt="M3 threaded rod, 1 m" width="80"> | M3 threaded rod, 1 m | 1 | 100* | hardware shop, [Amazon](https://www.amazon.in/dp/B0D4QQ7M3B) | *the hardware-shop price (₹50-100 a metre). Online you pay a premium: the cheapest is \~₹1,256 on Amazon (uxcell, 8 x M3 x 80 mm), and nothing cheaper is sold online. Make all six rods the same length |
| <a href="https://onlyscrews.in/products/no-22-2mm-x-6-5mm-phillips-pan-head-self-tapping-wood-screw-mild-steel-with-zinc-plating"><img src="../media/bom/self-tapping-no2.jpg" alt="No.2 (2.2 mm) x 6.5 self-tapping, Phillips pan head" width="80"></a> | No.2 (2.2 mm) x 6.5 self-tapping, Phillips pan head | 20 | 20 | [OnlyScrews](https://onlyscrews.in/products/no-22-2mm-x-6-5mm-phillips-pan-head-self-tapping-wood-screw-mild-steel-with-zinc-plating) | horns (18 needed) |
| <a href="https://onlyscrews.in/products/m2-x-8mm-phillips-pan-head-ss-304-screw"><img src="../media/bom/m2x8-pan-head.jpg" alt="M2 x 8 Phillips pan head, SS304" width="80"></a> | M2 x 8 Phillips pan head, SS304 | 10 | 22 | [OnlyScrews](https://onlyscrews.in/products/m2-x-8mm-phillips-pan-head-ss-304-screw) | 8 needed |
| <a href="https://onlyscrews.in/products/m2-5-x-8mm-phillips-pan-head-ss-304-screw"><img src="../media/bom/m2-5x8-pan-head.jpg" alt="M2.5 x 8 Phillips pan head, SS304" width="80"></a> | M2.5 x 8 Phillips pan head, SS304 | 50 | 70 | [OnlyScrews](https://onlyscrews.in/products/m2-5-x-8mm-phillips-pan-head-ss-304-screw) | every M2.5 joint (43 needed) |
| <a href="https://onlyscrews.in/products/copy-of-chhd-m3-x-20mm-pack-of-20"><img src="../media/bom/m3x20-cheese-head.jpg" alt="M3 x 20 slotted cheese head, SS304" width="80"></a> | M3 x 20 slotted cheese head, SS304 | 15 | 33 | [OnlyScrews](https://onlyscrews.in/products/copy-of-chhd-m3-x-20mm-pack-of-20) | rod balls (12 needed) |
| <a href="https://onlyscrews.in/products/m3-hex-nut-mild-steel-dia-3mm"><img src="../media/bom/m3-hex-nut.jpg" alt="M3 hex nut, zinc-plated steel" width="80"></a> | M3 hex nut, zinc-plated steel | 15 | 10.50 | [OnlyScrews](https://onlyscrews.in/products/m3-hex-nut-mild-steel-dia-3mm) | 12 needed |
<!--/bom-->

## Body

Print everything in one colour of PLA+.

<!--bom:Body-->
| | Item | Qty | ₹ | Where | Notes |
| --- | --- | --- | --- | --- | --- |
| <a href="https://robu.in/product/numakers-pla-filament-light-gray-1-75-mm-1-kg/"><img src="../media/bom/pla-plus-light-gray.jpg" alt="PLA+ filament, 1 kg, one colour (Numakers, Light Gray)" width="80"></a> | PLA+ filament, 1 kg, one colour (Numakers, Light Gray) | 1 | 780 | [Robu](https://robu.in/product/numakers-pla-filament-light-gray-1-75-mm-1-kg/) | the robot takes \~870 g: one spool is tight, buy a second if a big print fails |
|  | Eye glass: two flat watch glasses, Ø39 and Ø29.5 mm | 2 | 200 | watch repair shop | not sold online. Any watch repair shop has them (the glass on top of a watch). The big one is 39 mm, the small one 29.5 mm |
| <a href="https://www.amazon.in/dp/B08GKPWLB9"><img src="../media/bom/zip-ties.jpg" alt="Zip ties, small" width="80"></a> | Zip ties, small | 1 (pack of 100) | 79 | [Amazon](https://www.amazon.in/dp/B08GKPWLB9) |  |
<!--/bom-->

## Total

| Section | Cost |
| --- | --- |
| Electronics | <!--var:cost_inr_electronics-->₹4,228<!--/var--> |
| Sound | <!--var:cost_inr_sound-->₹874<!--/var--> |
| Power | <!--var:cost_inr_power-->₹1,021<!--/var--> |
| Cables | <!--var:cost_inr_cables-->₹333<!--/var--> |
| Hardware | <!--var:cost_inr_hardware-->₹1,264<!--/var--> |
| Body | <!--var:cost_inr_body-->₹1,059<!--/var--> |
| **Robot** | **<!--var:cost_inr-->\~₹8,800<!--/var-->** |

**Want spares?** Many rows already include a few extra, like the screws, but there's no spare servo. One more MG90S is only ₹126, so order it if that gives you peace of mind, and a few extra screws too. Plan your spares before you order.

## Rods

Pollen's head geometry uses 85 mm between ball centres. Threaded rods with ball links are hard to make exactly 85 mm, so the software takes **any** length: make all six equal (within \~0.5 mm), measure, and set `rod_mm` in `5-software/calibration.json`. Longer rods lift the head: 105 mm rods lift it 22.6 mm and still reach the full range of moves.
