# BULAN ZYMYR — engineering sample and integration request

Draft for BULAN Lab to send to Hobbywing. Prepared 2026-11-13. Not sent. This is an engineering enquiry, not a purchase order or approved BOM change.

BULAN Lab is developing ZYMYR, an educational indoor quadcopter manufactured in Kazakhstan. Our baseline is a guarded 250 mm X-frame, approximately 5-inch propellers, BULAN 4S battery, 800 g target take-off mass and 1 kg maximum. The autopilot is Pixhawk 6C Mini with upstream PX4; Raspberry Pi 5 and two USB cameras use a separate regulator. We would like to prioritise suitable Hobbywing components under our partnership.

## ESC candidates

Please confirm current AM32 production versions of XRotor FPV G2 45A, SKU 30902065, and G2 65A, SKU 30902064. We propose one sample of each for comparison, subject to your recommendation. Please provide hardware revision, firmware version and target, factory settings, lifecycle, and supported update/recovery tools without requiring a Betaflight flight controller.

The public catalogue still associates the 45A name with 30902045, while the current detail page states 30902065. The 65A page also lists 60A in its specification table. Please resolve these differences and specify continuous and peak conditions, cooling requirements, peak duration, and total input connector/current limits.

We need STEP and dimensioned drawings including connectors, solder joints and mounting hardware; bare and fully supplied mass; connector manufacturer/part number and pinout; supported 3.3 V DShot300 input; telemetry options; current-sensor scaling; and the required capacitor specification and placement for our 4S harness. Please identify any current compact individual AM32 ESC alternative for easier classroom repairs.

## Motor and propeller combination

Please recommend a currently manufactured motor for guarded 5-inch propellers on 4S. XRotor 2306 Race Pro appears discontinued, while the current 2207.5 1780/1980KV specifications describe 6S. Is there a supported 4S successor, a validated 2207.5 configuration on 4S, or an OEM winding option?

Please provide exact SKUs and thrust/current/power/temperature data at full and minimum working 4S voltage, particularly around 200–250 gf continuous thrust per motor. State propeller SKU, firmware settings, test duration and cooling. We need dimensions, hole positions, allowable screw engagement, hub/shaft dimensions and supplied mass. Our proposed project target is at least twice the take-off weight in available total static thrust at minimum working voltage with guards, without exceeding thermal or electrical limits; this is not a claim already achieved.

For an accepted candidate, we would like to discuss four test motors and two spares. Please recommend low-pitch propellers and confirm actual diameter, hub dimensions, CW/CCW supply, production lifecycle and whether Azure Power items are covered by our partnership. We will validate both bare and guarded operation.

## Pi power and other suitable components

Please confirm current availability and revisions of UBEC 5A AIR 30607000 and UBEC 10A 2–6S 30603000, specifically versions supporting 5 V. We do not intend to use a Car version lacking 5 V output. Please provide 4S-input regulation tolerance, ripple, startup overshoot, load-step behaviour, thermal derating, peak duration, reverse-current behaviour and complete installed dimensions/mass. Is a fixed 5.1/5.2 V OEM version available with separate specifications?

Please advise whether you offer a compact 4S power distribution/current measurement module suitable for measuring the whole battery load, including the Pi, with documented Pixhawk-compatible analogue outputs. Do not substitute an ESC current sensor that excludes the computer load.

## Supply and documentation

Please quote engineering samples and indicative volumes of 10, 100 and 500 drone sets, including MOQ, lead time, Kazakhstan delivery, warranty, spare parts, revision control, PCN/EOL notification and expected supply horizon. Please state permissions for redistributing relevant manuals and firmware within an open educational kit. We will retain upstream PX4 on the Pixhawk unless a separately verified alternative is proposed.

BULAN will validate wiring and motor control without propellers, then guarded thrust, power integrity and thermal performance on a protected bench before cage flights. Component selection and final CAD interfaces will be frozen only after reviewing your engineering data and testing samples.
