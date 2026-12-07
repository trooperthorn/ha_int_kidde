# Decisions

Dated decisions with the alternative considered and why.

## CO sensor uses `SensorDeviceClass.CO`, not `CARBON_MONOXIDE`

Home Assistant's `SensorDeviceClass` enum has no `CARBON_MONOXIDE` member;
the carbon monoxide device class is `SensorDeviceClass.CO` (value
`"carbon_monoxide"`). Using `SensorDeviceClass.CARBON_MONOXIDE` raises an
`AttributeError` at import time. Both `co_level` (older models) and `co_ppm`
(DETECT-series) sensor descriptions in `sensor.py` use `SensorDeviceClass.CO`.

## Releases are cut automatically from every merge to main

A merge to `main` is the only release path. `Release` publishes the version already
written in `manifest.json`, validated through `.release.json`, with the signed archive,
SBOM, checksums, and attestations; `Prepare release` writes the next CalVer into the
manifest in a reviewed, auto-merged PR when release-bearing files changed. `operations.md`
has the full path. Nobody sets the version or pushes a tag by hand.

Rejected on 2026-09-04: the previous flow, where the release job computed the next
version, committed the manifest bump straight to `main` with `[skip ci]`, and tagged it.
That flow needed a partial-failure recovery rule (a bump pushed but never tagged), could
not coexist with branch protection, and put unreviewed bytes on the default branch.

## Minimum Home Assistant is 2026.12.0, and the suite stays on plain pytest

Recorded 2026-12-07. `hacs.json` sets `homeassistant` to 2026.12.0, the current stable
core. The cloud coordinator raises `UpdateFailedUnreachable`, which core added in
2026.12, so an older core cannot import the integration. CI runs on Python 3.14 and
fails on anything older than 3.14.2, the `REQUIRED_PYTHON_VER` of core 2026.12.0.

The suite still imports no Home Assistant runtime and keeps plain `pytest`, for the
reason in `operations.md`. Core now publishes its own harness, `pytest-homeassistant`,
but nothing in this suite needs it.

Rejected: keeping the 2026.9.0 floor, which would offer this release to cores that lack
`UpdateFailedUnreachable`.
