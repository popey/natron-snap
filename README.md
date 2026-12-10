# natron-snap

[![natron](https://github.com/popey/natron-snap/actions/workflows/test-snap-can-build.yml/badge.svg)](https://github.com/popey/natron-snap/actions)
[![natron](https://snapcraft.io/natron/badge.svg)](https://snapcraft.io/natron)
[![natron](https://snapcraft.io/natron/trending.svg?name=0)](https://snapcraft.io/natron)

## Natron

Open-source compositing software. Node-graph based, similar in functionality to Adobe After Effects and Nuke by The Foundry.

This snap is a community-maintained unofficial build of [Natron](https://github.com/NatronGitHub/Natron).

[![Get it from the Snap Store](https://snapcraft.io/static/images/badges/en/snap-store-black.svg)](https://snapcraft.io/natron)

## Install

Install on any [supported Linux](https://snapcraft.io/docs/installing-snapd) distribution:

```
snap install natron
```

## Reproducible release updates

The recipe pins the official Natron 2.5.0 Linux archive and its SHA-256. It no
longer queries `releases/latest` or checks out a moving build-trigger branch.
The reviewed release is `v2.5.0`, upstream commit
`53ee17e34438005425230468916ff223cfd8a403`, asset ID `86527617` (147079928 bytes).
The tag identifies the release; the archive checksum identifies the binary bytes.

Update `version`, the `natron` part's release URL and its `source-checksum`
together in a reviewed PR. GitHub supplies no digest for this older asset, so
Snapstead's automatic release-asset updater currently refuses it. Keep updates
manual and reviewed until a digest-bearing release or another reviewed evidence
policy is available. The asset pattern is
`Natron-{version}-Linux-x86_64-no-installer.tar.xz`.
CI builds with LXD, reviews the snap, then checks the installed version and rendered
launch/clean close/reopen in a disposable desktop. The tests do not claim project
editing or rendering coverage. Edge acceptance remains separate; stable is manual.
