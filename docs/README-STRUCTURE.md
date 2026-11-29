# Product README structure

A reusable structure for project entry pages. Inspired by the ordering of the [Herdr README](https://github.com/herdrdev/herdr), not by copying its text, assets or installation commands.

1. Existing approved logo, project name and one sentence explaining its purpose.
2. Real current screenshot or short demo, with source version and any test-data limitations stated.
3. Five or six supported features, with no unverified compatibility promises.
4. One default quick start using an available, verified release. Include prerequisites, actual access URL, initial login/password change, persistence and essential TLS/URL requirements.
5. First-use steps leading to one useful result.
6. Links to alternative deployment paths and custom configuration, with limits.
7. Documentation, help, security, contribution and license links.

English is the default public README; link the German equivalent and preserve information parity. Keep installation, update, migration, certificate, recovery and troubleshooting details in their existing guides. A README refactor must not change release pins, application behavior or deployments. Before merging, check links/anchors, command provenance, screenshot privacy and GitHub desktop/mobile rendering. A landing page can use this order without inventing extra functionality.

## Hue2Lox reference

The README quick start uses `v1.0.4/docker/compose.quickstart.yaml` from the release tag. It publishes HTTP port 18443 and creates a named `/data` volume. Source commit and image digests are recorded on the [1.0.4 release](https://github.com/square-com-de/hue2lox/releases/tag/v1.0.4) in `container-digests.json`.

`images/hue2lox-1.0.4.png` is an actual 1280×720 browser capture taken on 29 November 2026 from a local run of the 1.0.4 release source (Python 3.11, fresh empty state, default login, German UI). The build label was set to the release version for the capture; it is not a capture of the published container image. It contains no credentials, real device inventory or private network addresses and is not proof of a fresh-install or hardware test.

[Final 1.0.2 acceptance](https://github.com/square-com-de/hue2lox/issues/51) remains the last manual registry/browser acceptance. Historical fresh-OS/Portainer tests remain bound to 1.0.1 in their reports. This reference does not promote a new release, claim hardware results or change the runtime support matrix.
