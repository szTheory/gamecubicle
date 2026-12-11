# Super Methane Brothers fixture notices

The GameCube homebrew conversion is reviewed at commit
`52d931fae033186d791331ad20fd1eb443421f6a`. The upstream `COPYING` contains the GNU
General Public License version 2. Selected C++ sources and headers, including
embedded data and the GameCube/Wii GX port, specify version 2 or any later
version. The upstream README records Mark Page's account of Apache Software
Ltd's permission to release the conversion as a GPL game. The commercial
Amiga release retains its original terms and is excluded.

The upstream credits name Mark Page for programming and maintenance,
Lloyd Murphy, Tony Gaitskell and Debbie Sorrell for graphics, Matthew Owens for
music and sound effects, and Infact for the GameCube/Wii port. Preserve source
notices and credits for any later redistributable fixture. The fixture terms
are independent of the GameCubicle core's Apache-2.0 license. This review
covers the selected conversion files for temporary storage and local
inspection. Durable storage, modification and redistribution require separate
dispositions.

## Input scope

`Makefile.gx DEVICE=gc` selects source and headers under `source`,
`source/data` and `source/gx`. Graphics and stage maps are embedded in the
tracked C++ data files. The asset inputs are the six MOD files and 32 GameCube
PCM files selected by the two data directories. The roster excludes unrelated
targets and non-build assets. Both the Makefile and GX audio driver's generated
header includes connect the listed audio files to the conversion.

The public devkitPro image offer identifies the proposed producer. The image
is blocked for acquisition or storage while expected libogc video source
provenance remains unresolved. The package rows identify public source and
expected component families. Actual binaries and linked members still require
exact identities and applicable terms before use.

## Evidence

### conversion

Upstream original programmer Mark Page reports company permission to release the conversion as a game under the GPL. The port repository points to COPYING and to that upstream release.

- [Source 1](https://github.com/carstene1ns/super-methane-brothers/blob/52d931fae033186d791331ad20fd1eb443421f6a/README)
- [Source 2](https://github.com/carstene1ns/super-methane-brothers/blob/52d931fae033186d791331ad20fd1eb443421f6a/README.md)
- [Source 3](https://github.com/carstene1ns/super-methane-brothers/blob/52d931fae033186d791331ad20fd1eb443421f6a/COPYING)

### credits

Upstream AUTHORS credits graphics and music/sound makers. Credits support attribution. The conversion notice supplies the permission basis.

- [Source 1](https://github.com/carstene1ns/super-methane-brothers/blob/52d931fae033186d791331ad20fd1eb443421f6a/AUTHORS)

### source

The selected C++ and header files carry GPL version 2 or later notices inspected against their individual blob identities.

- [Source 1](https://github.com/carstene1ns/super-methane-brothers/tree/52d931fae033186d791331ad20fd1eb443421f6a/source)

### graphics

Embedded graphics and stage maps have file-specific GPL notices. The conversion history identifies graphics integrated into the GPL release.

- [Source 1](https://github.com/carstene1ns/super-methane-brothers/blob/52d931fae033186d791331ad20fd1eb443421f6a/HISTORY)
- [Source 2](https://github.com/carstene1ns/super-methane-brothers/commit/4850010861b8fb396c2f907777ba287628a49ee3)

### mods

The homebrew repository adds these modules in its conversion resource import. The pinned GX recipe and driver include them as game music, within the conversion release documented in README and COPYING.

- [Source 1](https://github.com/carstene1ns/super-methane-brothers/commit/4850010861b8fb396c2f907777ba287628a49ee3)
- [Source 2](https://github.com/carstene1ns/super-methane-brothers/blob/52d931fae033186d791331ad20fd1eb443421f6a/source/gx/audiodrv.cpp)

### samples

The tracked GameCube PCM files entered with Infact's GameCube conversion. That commit records extracted and converted effects and identifies the port as GPL under COPYING. The GX driver includes the matching generated headers for those same PCM files.

- [Source 1](https://github.com/carstene1ns/super-methane-brothers/commit/a379b9fe2d182cd9f3fbc00d76c9a35dffbd69c2)
- [Source 2](https://github.com/carstene1ns/super-methane-brothers/blob/a379b9fe2d182cd9f3fbc00d76c9a35dffbd69c2/README-GAMECUBE)
- [Source 3](https://github.com/carstene1ns/super-methane-brothers/blob/52d931fae033186d791331ad20fd1eb443421f6a/source/gx/audiodrv.cpp)

### image_offer

devkitPro offers this exact platform image for download on Docker Hub. Its declared package groups provide a source lead for the image contents.

- [Source 1](https://hub.docker.com/r/devkitpro/devkitppc/tags)
- [Source 2](https://github.com/devkitPro/docker/blob/master/devkitppc/Dockerfile)

### image_contents

The image bundles GameCube development packages. The public package recipe points to a libogc release that retains video inputs named in an unresolved SDK provenance dispute. The publisher's pull instruction leaves component provenance open.

- [Source 1](https://github.com/devkitPro/pacman-packages/commit/0e2555fa232b442965677d277c3788b21f08b591)
- [Source 2](https://github.com/devkitPro/libogc/issues/204)

### libogc_terms

The referenced release has a permissive upstream license and dedicated RTEMS-derived attribution. The license text and attribution apply to the covered authors' material.

- [Source 1](https://github.com/devkitPro/libogc/blob/959871c08ed80d1a63b258bc207218623ea1b0e5/LICENSE)
- [Source 2](https://www.rtems.org/news/2025-05-06-rtems-devkit-libogc-response/)

### libogc_video

The likely public package revision retains the field and mode-table comment cited in the SDK provenance report. The candidate exercises libogc video and GX APIs. The issue response supplies a historical account without documenting lawful ancestry for these exact inputs.

- [Source 1](https://github.com/devkitPro/libogc/issues/204)
- [Source 2](https://github.com/devkitPro/libogc/blob/959871c08ed80d1a63b258bc207218623ea1b0e5/libogc/video.c#L91-L96)
- [Source 3](https://github.com/devkitPro/libogc/blob/959871c08ed80d1a63b258bc207218623ea1b0e5/gc/ogc/gx_struct.h#L47-L72)

### tools

Public package and build-rule metadata identifies expected tools and runtime families. Installed versions, digests, complete licenses and membership still require independent closure before use.

- [Source 1](https://github.com/devkitPro/pacman-packages/commit/b9e8b0de6a6423557fd2a57dc100bf327c79dd4a)
- [Source 2](https://github.com/devkitPro/devkitppc-rules/tree/bdc9dcb88c6e85fe7d5745154ed83f5f309480c1)
- [Source 3](https://github.com/devkitPro/buildscripts)
