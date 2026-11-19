# Sources and licensing

Original ZYMYR source code is Apache-2.0. Original teaching materials and user-facing prose are CC BY 4.0, attributed to BULAN Lab. Research quotations, third-party diagrams and upstream files do not become relicensed by inclusion or reference.

No Clover source or lesson text was copied into this implementation. Architectural comparison is documented in reports. Future reuse must record source commit, file, licence, attribution and modifications.

The Docker build downloads PX4, px4_msgs and Micro-XRCE-DDS Agent at the commits in sim/Dockerfile. Their source licences remain in those checkouts. Ubuntu packages, ROS 2, Gazebo, OpenCV and their dependencies retain their licences. The world generator modifies the downloaded x500_flow SDF inside the build; upstream notices and source remain present. This inventory is not a complete distribution SBOM; generate and review one before publishing binaries.

## Blockly editor

Vendored Blockly **12.3.1** is Apache-2.0, distributed unchanged under
`sdk/python/zymyr/static/vendor/blockly/` with its upstream LICENSE.
The compressed core and message files come from the version-specific npm
distribution via unpkg. File hashes and exact source URLs are recorded in
`web/vendor-manifest.json`. Hashes record the downloaded files; they are not
an independent signature verification. Upstream source:
https://github.com/google/blockly/tree/blockly-v12.3.1 .

Registry metadata checked on 13 November 2026 reports 13.4.0 as latest.
This initial editor deliberately pins 12.3.1, the version exercised by its
browser checks; migration to 13.x requires rerunning integration and
localisation checks. This is not a claim that 12.x has current security support.
Do not interpret the original-code Apache notice as replacing upstream notices.
