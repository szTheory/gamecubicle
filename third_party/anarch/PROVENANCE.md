# Anarch, vendored

This note is GameCubicle project text. The nine files beside it are Anarch, a game by Miloslav Ciz (drummyfish),
copied unchanged from the upstream repository.

- Repository: https://gitlab.com/drummyfish/anarch
- Commit: `6f90562161200682459e772f1dacb747f23c5f95`
- Tree: `894d653e863d7dec7f198fe4a1fff7bd06715293`

| File | Bytes | SHA-256 |
|------|------:|---------|
| `LICENSE` | 7048 | `a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499` |
| `constants.h` | 16408 | `795aa5ba5570d09557d95d27141408a9f0783140dbf3660a91b971765351d3e5` |
| `game.h` | 140943 | `26ab105c4c77cf0c13b9fbadc399d55678398f0d4da19b0e99b9c1fbc3d4c5a2` |
| `images.h` | 97098 | `d97a931b1d0c40a7434cd0e05f1b36200c81d1b9680cc97addaec40223a7ead3` |
| `levels.h` | 218761 | `1dd3db21a8c1277762dba71fa4344ae713d681a29b0f6cb1b0892f5b9de140db` |
| `palette.h` | 5051 | `df04389530c60492f66e2fea76a0ca069caa217a57c623ada78eaf930d429fa3` |
| `raycastlib.h` | 61754 | `88887430a029d9fb5eaf89e5e6fac5d5748ddd4ff0fbc98b7c2f05265bb04a8c` |
| `settings.h` | 13805 | `214fd56147cc50e095abeabf4dd40fc37eabd6b64cd56dcf3491e003a44ab351` |
| `texts.h` | 1948 | `8d27a16062e374fe1f3121e361c612d86791267cdf4d634e2541e6969f854456` |

The eight headers are what `game.h` needs; nothing else of the repository is here.

## How they were taken

A partial clone with no checkout, made in an empty directory. Each file was written with `git cat-file blob`. No
upstream script or build file was run, and nothing was copied from `media/` or `bin/`.

The files are unchanged. The project's platform code is separate, in `games/anarch/anarch.c`.
`python3 -I tools/anarch_reference.py --check` reports a changed, missing or added file.

## License

`LICENSE` is the CC0 1.0 Universal legal code (SPDX `CC0-1.0`). Its section 4a does not waive patent or trademark
rights.

The upstream `README.md` adds a waiver of other rights. The README is not copied here; lines 383 to 391 of it, at the
commit above, are quoted verbatim below. SHA-256 of the whole README:
`c6c3223430a812f54caac4e67784800a533fdf40dce7aa4f1ce4a741ed95ef03`.

```text
**tl;dr: everything in this repository is CC0 + a waiver of all rights, completely public domain as much as humanly possible, do absolutely anything you want**

I, Miloslav Číž (drummyfish), have created everything in this repository, including but not limited to code, graphics, sprites, palettes, fonts, sounds, music, storyline and texts, even the font in the video trailer and drum sound samples for the soundtrack, completely myself from scratch, using completely and exclusive free as in freedom software, without accepting any contributions, with the goal of creating a completely original art which is not a derivative work of anyone else's existing work, so that I could assure that by waiving my intellectual property rights the work will become completely public domain with as little doubt as posible.

This work's goal is to never be encumbered by any exclusive intellectual property rights, it is intended to always stay completely and forever in the public domain, available for any use whatsoever.

I therefore release everything in this repository under CC0 1.0 (public domain, https://creativecommons.org/publicdomain/zero/1.0/) + a waiver of all other IP rights (including patents), which is as follows:

*Each contributor to this work agrees that they waive any exclusive rights, including but not limited to copyright, patents, trademark, trade dress, industrial design, plant varieties and trade secrets, to any and all ideas, concepts, processes, discoveries, improvements and inventions conceived, discovered, made, designed, researched or developed by the contributor either solely or jointly with others, which relate to this work or result from this work. Should any waiver of such right be judged legally invalid or ineffective under applicable law, the contributor hereby grants to each affected person a royalty-free, non transferable, non sublicensable, non exclusive, irrevocable and unconditional license to this right.*
```
