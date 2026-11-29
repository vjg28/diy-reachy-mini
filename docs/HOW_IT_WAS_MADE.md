# How it was made

<p align="center"><img src="../site/story/img/still_1228.jpg" alt="The finished robot, rendered" width="100%"></p>

<p align="center"><b>I rebuilt Pollen Robotics' Reachy Mini with hobby servos and parts I could buy in India.</b><br>It looks like a Reachy Mini, moves like one, follows your face and talks.</p>

<table>
  <tr>
    <td align="center" width="25%"><h3><!--var:cost_inr-->~₹8,800<!--/var--></h3><sub>for every part</sub></td>
    <td align="center" width="25%"><h3>9</h3><sub>hobby servos</sub></td>
    <td align="center" width="25%"><h3>1</h3><sub>USB cable to your laptop</sub></td>
    <td align="center" width="25%"><h3>0</h3><sub>custom circuit boards</sub></td>
  </tr>
</table>

A short film of the whole thing: [How it was designed](../media/video/film_how_it_was_designed.mp4) (53 s, with music).

## The idea

Pollen publishes the Reachy Mini as simulation meshes, not editable CAD. So I kept their shells and redesigned only the parts inside that hold the motors, bearing and boards. Pollen's software still drives it, because every new part sits on the same joints as Pollen's.

<table>
  <tr>
    <td align="center" width="50%"><img src="../site/story/img/still_0120.jpg" alt="The finished robot from outside" width="100%"><br><b>Outside: Pollen's design</b><br><sub>the shells, with a few small changes to the head</sub></td>
    <td align="center" width="50%"><img src="../site/story/img/still_0300.jpg" alt="Every new part in orange, inside see-through shells" width="100%"><br><b>Inside: new</b><br><sub>every orange part holds an affordable part I could buy</sub></td>
  </tr>
</table>

## How I did it

<table>
  <tr>
    <td width="50%" valign="top"><img src="../media/made/design.jpg" alt="The Stewart plate, designed in code" width="100%"><br><b>1. Designed it as code</b><br>I used Claude Code with <a href="https://github.com/earthtojake/text-to-cad">text-to-cad</a>, open-sourced by Jake Fitzgerald. I describe a part and it's written as a small Python program, placed on the exact joint axes from Pollen's model.</td>
    <td width="50%" valign="top"><img src="../media/made/simulate.jpg" alt="The robot in the MuJoCo simulator" width="100%"><br><b>2. Tested it in the computer</b><br>Every change re-ran a fit check against Pollen's shells, a sweep of each arm, a torque check and a run in the MuJoCo simulator. Only then did I buy or print anything.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="../media/made/parts.jpg" alt="A TowerPro MG90S hobby servo" width="100%"><br><b>3. Bought affordable parts</b><br>Hobby servos instead of smart ones, an RP2040 board, a USB hub and sound card, and a bearing that costs a few hundred rupees instead of thousands. When a part was out of stock, I changed the design to fit what I could get.</td>
    <td width="50%" valign="top"><img src="../media/made/print.jpg" alt="A plate of grey parts on the printer" width="100%"><br><b>4. Printed it</b><br>A test plate first to check the fits, then every part in grey PLA+ on an ordinary 220 mm printer.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="../media/made/mesh.jpg" alt="An antenna fitting of Pollen's mesh, rebuilt" width="100%"><br><b>5. Fixed only what broke</b><br>A few of Pollen's meshes printed faceted. Smoothing everything rounded every curve, so I rebuilt only the broken spots, at Pollen's sizes.</td>
    <td width="50%" valign="top"><img src="../media/made/solder.jpg" alt="The header card soldered onto the RP2040" width="100%"><br><b>6. Soldered one small card</b><br>My first soldering. One small card for the nine servo plugs, and everything else plugs in. Then the whole thing was tested on the desk.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="../media/made/build.jpg" alt="The Stewart platform built in the body" width="100%"><br><b>7. Built it</b><br>Six servos push six rods that tilt, turn and lift the head. Hobby servos can't report where they are, so I levelled each arm by eye and in software.</td>
    <td width="50%" valign="top"><img src="../media/made/head.jpg" alt="The open head next to its CAD on the laptop" width="100%"><br><b>8. Checked it against the CAD</b><br>Where the real part and the model disagreed, I measured the real one and changed the model.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="../media/made/colour.jpg" alt="All the parts primed and painted, laid out" width="100%"><br><b>9. Gave it colour</b><br>Primer and spray paint on the grey prints. Coloured filament works too: the print plates are grouped by colour.</td>
    <td width="50%" valign="top"><img src="../media/made/software.jpg" alt="The finished robot next to its app on the laptop" width="100%"><br><b>10. Gave it software</b><br>The same API as Pollen's, Pollen's emotions and dances, face tracking, an app, and a mode where it listens, looks and talks back.</td>
  </tr>
</table>

## What I learned

<table>
  <tr>
    <td width="50%" valign="top"><b>Keep what you can't improve.</b><br>Pollen's shells are great. I only redesigned what I had to.</td>
    <td width="50%" valign="top"><b>Check stock before you design.</b><br>Several parts cost me a redesign because they weren't sold here.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><b>Measure the real part.</b><br>Datasheet sizes are guesses until the part is in your hand.</td>
    <td width="50%" valign="top"><b>Ask the AI to explain before it edits.</b><br>That rule saved me more prints than any check.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><b>Unplug before you rewire.</b><br>I cooked a sound card learning this one.</td>
    <td width="50%" valign="top"><b>Write down every mistake.</b><br>The build guide is better for every one of them.</td>
  </tr>
</table>

## Build your own

<table>
  <tr>
    <td align="center" width="20%"><a href="../1-parts/BOM.md"><img src="../media/readme/step1.jpg" alt="The parts" width="100%"></a><br><b><a href="../1-parts/BOM.md">Parts</a></b></td>
    <td align="center" width="20%"><a href="../2-print/README.md"><img src="../media/readme/step2.jpg" alt="The printed parts" width="100%"></a><br><b><a href="../2-print/README.md">Print</a></b></td>
    <td align="center" width="20%"><a href="../3-electronics/WIRING.md"><img src="../media/readme/step3.jpg" alt="The header card" width="100%"></a><br><b><a href="../3-electronics/WIRING.md">Solder &amp; test</a></b></td>
    <td align="center" width="20%"><a href="../4-assembly/ASSEMBLY.md"><img src="../media/readme/step4.jpg" alt="The Stewart platform" width="100%"></a><br><b><a href="../4-assembly/ASSEMBLY.md">Assemble</a></b></td>
    <td align="center" width="20%"><a href="../5-software/SETUP.md"><img src="../media/readme/step5.jpg" alt="The robot with its app" width="100%"></a><br><b><a href="../5-software/SETUP.md">Set up &amp; run</a></b></td>
  </tr>
</table>
