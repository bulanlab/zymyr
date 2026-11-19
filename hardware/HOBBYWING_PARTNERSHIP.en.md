# BULAN ZYMYR — partnership and prototype sample request

Prepared for BULAN Lab · 14 November 2026 · Draft, not sent.

Subject: BULAN ZYMYR educational drone — technical partnership and prototype samples

Dear Hobbywing team,

We would like to build on our existing relationship and explore a technical partnership for BULAN ZYMYR, a new educational drone platform being developed by BULAN Lab in Astana, Kazakhstan.

BULAN develops drones, batteries and educational kits. With ZYMYR, our aim is to give upper-secondary schools, colleges and universities one platform for learning programming, computer vision and autonomous flight. Students will start with browser-based visual programming and Python, then progress to ROS 2 and PX4. The learning system is designed to provide explanations and feedback while students develop and run their missions.

The first platform is an indoor quadcopter with propeller guards, flying in a protective cage without GPS. It will use optical flow, a rangefinder and floor-mounted visual markers. Our current prototype baseline is a 250 mm frame, approximately 5-inch propellers, BULAN 4S batteries, a target take-off mass of 800 g and a maximum of 1 kg. The flight controller is a Pixhawk 6C Mini running upstream PX4; a separately powered Raspberry Pi 5 handles vision and educational software. The mechanical design and software are under development; the complete aircraft has not yet passed integration and flight validation.

We want Hobbywing to become a technical and component partner for this product, particularly for motors, ESCs and suitable power electronics. We are interested in a repeatable, well-documented propulsion combination that can be supported throughout the educational kit's lifecycle. In the longer term, we also intend to develop our own student competitions and league around the platform.

Would Hobbywing consider supporting the first prototype with complimentary engineering samples? This would reduce the initial development cost and allow us to validate the combination before committing to a production design. Subject to your engineering recommendation, our proposed sample set is:

- Four suitable 4S motors, plus two spare motors if possible.
- One XRotor FPV G2 45A AM32 4-in-1 ESC, candidate SKU 30902065.
- One XRotor FPV G2 65A AM32 4-in-1 ESC, candidate SKU 30902064, for comparison if useful.
- One UBEC 5A AIR, candidate SKU 30607000, supporting a 5 V output.
- Matching low-pitch propellers, cables and the recommended capacitor; a programming adapter only if required for the selected hardware.

These are proposed candidates, not a fixed purchase specification. In particular, we need your advice on a currently supported 4S motor: the earlier XRotor 2306 Race Pro appears discontinued, while the published XRotor 2207.5 specifications describe 6S operation.

If a complimentary sample set is not possible, would you consider a partially sponsored kit, an engineering discount or a sample credit against a later order? Please also clarify shipping arrangements to Kazakhstan and which transport or import costs BULAN would need to cover.

Our proposed contribution is structured integration feedback: power and temperature measurements, guarded-propeller tests, PX4 control verification, installation observations and a prototype test report. We would also be happy to discuss agreed partner acknowledgement in our product documentation and future demonstrations, subject to your branding approval. We are not requesting exclusivity, and cannot yet commit to production volumes or launch dates before validation.

To select the correct samples, could your engineering team help with the questions below?

1. Which current motor and propeller combination do you recommend for 4S, guarded 5-inch operation and an 800–1000 g quadcopter? Is there a supported successor to the 2306 Race Pro, validated 2207.5 operation on 4S, or an appropriate OEM option?
2. Can you provide thrust, current and temperature measurements at full and minimum working 4S voltage, including continuous operation around 200–250 gf per motor? Please identify the propeller, test conditions and settings.
3. Which exact ESC SKUs, hardware revisions and AM32 versions are currently supplied? Please resolve the differing 45A catalogue SKU and the 60A/65A ratings appearing in public documentation.
4. Can you provide STEP files and dimensioned drawings for motors and ESCs, including mounting holes, permitted motor screw engagement, connectors, capacitor and cable clearance, and complete installed mass?
5. Can the selected ESC accept 3.3 V DShot300 from Pixhawk? What pinout, common-ground arrangement, telemetry, programming and recovery workflow do you recommend without requiring a Betaflight controller?
6. What capacitor and cooling are required for our 4S wiring arrangement? What are the continuous and transient limits of the complete ESC input assembly?
7. Which regulator do you recommend for a Raspberry Pi 5 with two USB cameras? We need a documented 5 V-compatible output, load-step performance, thermal limits and protection behaviour; a 6 V-only output is unsuitable.
8. What sample support, engineering contact, production lead times, minimum order quantities, indicative pricing at 10/100/500 sets, warranty and spare-parts support could you offer? These volumes are quotation scenarios, not forecasts or commitments.
9. Can component revisions be held consistent, with advance product-change and end-of-life notification? May we redistribute approved integration diagrams and relevant manuals with our educational documentation?

We would welcome your recommendation for an initial combination and the next steps for a joint prototype evaluation. A more detailed engineering request is available alongside this letter.

Best regards,
BULAN Lab
Astana, Kazakhstan
