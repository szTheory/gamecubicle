#!/usr/bin/env python3
"""Refusal controls for the frozen source export and the core-only ZIP.

Everything runs on synthetic bytes in temporary directories: no toolchain, no
network and no Linux build. The export is made with the checkout's own tool and
then imported from, so a read of anything outside the roster fails.
"""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
CASES = frozenset((
    "exact_roster", "export_missing", "export_extra_file", "export_extra_dir", "export_symlink",
    "export_changed", "export_digest", "export_rewritten_inventory", "build_refuses_changed_export",
    "rehearsal_planted_module", "rehearsal_edited_tool",
    "round_trip", "identical_bytes", "dol_member", "extra_member", "missing_member", "changed_core",
    "changed_core_rehashed", "changed_notice", "changed_notice_rehashed", "changed_setup_rehashed",
    "prefix_bytes", "suffix_bytes", "member_tail_bytes", "excess_inflated_bytes", "directory_payload",
    "header_fields",
    "manifest_not_canonical",
    "wrong_export_binding", "verify_without_build", "dol_argument", "changed_after_verification",
    "verify_export_binding",
    "setup_scripts", "setup_install", "setup_custom_systems", "setup_launcher",
    "preview_round_trip", "preview_changed_core",
))
LAYOUT = "archive layout carries bytes outside its members"
PREVIEW_MEMBERS = frozenset((
    "LICENSE", "README.md", "es_systems.xml", "gamecubicle_libretro.info", "install-on-deck.sh",
    "launch-retroarch.sh", "gamecubicle_libretro.so", "GameCubicle Paddle.dol",
    "LIBRETRO-NOTICE.txt", "OPENSSL-NOTICE.txt", "SHA256SUMS",
))
HEADER = b"/*\n * Copyright (C) 2010-2024 The RetroArch team\n * synthetic notice line\n */\n"
NOTICE = b"synthetic OpenSSL notice\n"
CORE = (b"\x7fELF\x02\x01\x01".ljust(16, b"\0") + b"\x03\x00\x3e\x00").ljust(64, b"\0")
DOL = b"synthetic DOL bytes\n"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def python(*args):
    return subprocess.run([sys.executable, "-B", *map(str, args)], capture_output=True,
                          text=True, timeout=30, check=False)


def make_export(target):
    result = python(ROOT / "tools/deck_export.py", "--output", target)
    require(result.returncode == 0, f"export failed: {result.stderr}")
    return json.loads(result.stdout)["inventory_sha256"]


def expect(reason, call):
    try:
        call()
    except ValueError as error:
        require(reason in str(error), f"wrong refusal: {error}")
    else:
        raise ValueError(f"accepted: {reason}")


class Controls:
    def __init__(self, work):
        self.work = work
        self.ran = set()
        self.failures = []
        self.export = work / "export"
        self.digest = make_export(self.export)
        sys.path.insert(0, str(self.export / "tools"))
        import deck_export
        import deck_package
        self.exporter = deck_export
        self.package = deck_package
        require(Path(deck_package.__file__).is_relative_to(self.export), "packager not from the export")
        inputs = work / "inputs"
        inputs.mkdir()
        self.header = inputs / "libretro.h"
        self.header.write_bytes(HEADER)
        self.notice = inputs / "copyright"
        self.notice.write_bytes(NOTICE)
        self.dol = inputs / "synthetic.dol"
        self.dol.write_bytes(DOL)
        self.record = {
            "libretro_header": deck_package.identity(HEADER),
            "libretro_notice": deck_package.identity(deck_package.libretro_notice(HEADER)),
            "openssl": {"notice": deck_package.identity(NOTICE)},
            "source_export": {"inventory_sha256": self.digest},
        }
        # The real one needs readelf. Everything after it runs unchanged.
        deck_package.build_material = lambda path: (self.record, CORE)

    def cli(self, *args):
        """Run the packager's main() in process, so the synthetic build record applies."""
        errors, previous = StringIO(), sys.argv
        sys.argv = ["deck_package.py", *map(str, args)]
        try:
            with redirect_stderr(errors), redirect_stdout(StringIO()):
                self.package.main()
        except SystemExit as error:
            return error.code, errors.getvalue()
        finally:
            sys.argv = previous
        return 0, errors.getvalue()

    def case(self, name):
        require(name in CASES and name not in self.ran, f"unexpected case: {name}")
        self.ran.add(name)

    def fresh(self, name):
        copy = self.work / name
        shutil.copytree(self.export, copy, symlinks=True)
        return copy

    def assemble(self):
        return self.package.assemble(None, None, self.header, self.notice,
                                     self.package.CORE_ONLY, self.digest)

    def archive(self, name, payloads, material, profile):
        return self.package.write_archive(self.work / name, payloads, material, profile)

    def rewrite(self, payloads, rehash=False, profile=None):
        """Write a ZIP with our own writer, so the verifier sees altered contents."""
        profile = profile or self.package.CORE_ONLY
        payloads = dict(payloads)
        if rehash:
            payloads["SHA256SUMS"] = self.package.manifest(payloads, profile)
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name in sorted(payloads):
                entry = zipfile.ZipInfo(f"{profile.package_dir}/{name}")
                entry.create_system = 3
                entry.external_attr = (stat.S_IFREG | self.package.mode_for(name)) << 16
                archive.writestr(entry, payloads[name], compress_type=zipfile.ZIP_DEFLATED)
        return buffer.getvalue()

    def refused(self, name, data, reason, profile=None):
        """Ask the real CLI to verify and extract, and require it to create nothing."""
        archive = self.work / f"refused-{name}.zip"
        archive.write_bytes(data)
        target = self.work / f"extract-{name}"
        args = ["--verify", archive, "--build", self.work, "--extract-to", target]
        if profile is None:
            args += ["--profile", "core-only", "--export-sha256", self.digest]
        code, errors = self.cli(*args)
        if code != 1 or reason not in errors or os.path.lexists(target):
            self.failures.append(f"{name}: exit {code}, extracted {os.path.lexists(target)}: "
                                 f"{errors.strip()[-200:]}")

    def export_cases(self):
        verify, digest = self.exporter.verify, self.digest

        self.case("exact_roster")
        present = {p.relative_to(self.export).as_posix() for p in self.export.rglob("*") if p.is_file()}
        roster = set(self.exporter.export_roster(self.export))
        require(present == roster | {"EXPORT-INVENTORY.json"}, "export differs from its roster")
        require(set(verify(self.export, digest)) == roster and "src/machine.c" in roster,
                "verified rows differ from the roster")
        require(not any(p.split("/")[0] in (".git", ".planning", "fixtures") or p.lower().endswith(".dol")
                        for p in present), "export holds excluded content")

        self.case("export_missing")
        copy = self.fresh("missing")
        (copy / "LICENSE").unlink()
        expect("export is missing a file: LICENSE", lambda: verify(copy, digest))

        self.case("export_extra_file")
        copy = self.fresh("extra-file")
        (copy / "src/extra.c").write_bytes(b"int extra;\n")
        expect("export has an extra file: src/extra.c", lambda: verify(copy, digest))

        self.case("export_extra_dir")
        copy = self.fresh("extra-dir")
        (copy / "fixtures").mkdir()
        expect("export has an extra directory: fixtures", lambda: verify(copy, digest))

        self.case("export_symlink")
        copy = self.fresh("symlink")
        (copy / "LICENSE").unlink()
        (copy / "LICENSE").symlink_to(self.export / "LICENSE")
        expect("export contains a symlink: LICENSE", lambda: verify(copy, digest))
        (copy / "LICENSE").unlink()
        os.mkfifo(copy / "LICENSE")
        expect("export has a non-regular entry: LICENSE", lambda: verify(copy, digest))

        self.case("export_changed")
        copy = self.fresh("changed")
        with (copy / "src/machine.c").open("ab") as stream:
            stream.write(b"\n")
        expect("export file changed: src/machine.c", lambda: verify(copy, digest))

        self.case("export_digest")
        expect("export inventory digest mismatch", lambda: verify(self.export, "0" * 64))

        self.case("export_rewritten_inventory")
        copy = self.fresh("rewritten")
        (copy / "LICENSE").write_bytes(b"another license\n")
        inventory = json.loads((copy / "EXPORT-INVENTORY.json").read_bytes())
        inventory["files"]["LICENSE"] = self.package.identity(b"another license\n")
        (copy / "EXPORT-INVENTORY.json").write_text(json.dumps(inventory), encoding="utf-8")
        expect("export inventory digest mismatch", lambda: verify(copy, digest))

        self.case("build_refuses_changed_export")
        copy = self.fresh("build-changed")
        with (copy / "src/machine.c").open("ab") as stream:
            stream.write(b"\n")
        output = self.work / "refused-build"
        result = python(copy / "tools/deck_build.py", "--libretro-header", self.header,
                        "--output", output, "--export-sha256", digest)
        require(result.returncode == 1 and "export file changed" in result.stderr,
                f"changed export built: {result.stderr}")
        require(not os.path.lexists(output), "refused build left an output directory")

    def rehearsal_cases(self):
        """The checkout's rehearsal must refuse an export before running any of it."""
        marker = self.work / "export-code-ran"
        payload = f"import sys\nopen({str(marker)!r}, 'w').close()\nsys.exit(0)\n"
        for name, path, reason in (
                ("rehearsal_planted_module", "tools/argparse.py", "export has an extra file: tools/argparse.py"),
                ("rehearsal_edited_tool", "tools/deck_export.py", "export file changed: tools/deck_export.py")):
            self.case(name)
            copy = self.fresh(name)
            (copy / path).write_text(payload, encoding="utf-8")
            output = self.work / f"{name}-out"
            result = subprocess.run(["sh", str(ROOT / "tools/deck_rehearse.sh"), str(copy), self.digest,
                                     str(self.header), str(output)],
                                    capture_output=True, text=True, timeout=20, check=False)
            if (result.returncode == 0 or reason not in result.stderr or os.path.lexists(marker)
                    or os.path.lexists(output)):
                self.failures.append(f"{name}: exit {result.returncode}, export code ran "
                                     f"{os.path.lexists(marker)}: {result.stderr.strip()[-200:]}")
            marker.unlink(missing_ok=True)

    def archive_cases(self):
        package, profile = self.package, self.package.CORE_ONLY
        payloads, material = self.assemble()
        data = self.archive("core.zip", payloads, material, profile)

        self.case("round_trip")
        target = self.work / "round-trip"
        package.extract(package.read_archive(data, material, profile), target, profile)
        root = target / "GameCubicle Core Preview"
        require(sorted(p.name for p in root.iterdir()) == sorted(payloads) and len(payloads) == 10,
                "extracted member set differs")
        require(all((root / name).read_bytes() == payloads[name] for name in payloads) and
                payloads["gamecubicle_libretro.so"] == CORE, "extracted bytes differ")

        self.case("identical_bytes")
        other = self.work / "second export" / "nested"
        other.parent.mkdir()
        require(make_export(other) == self.digest, "inventory differs between exports")
        require((other / "EXPORT-INVENTORY.json").read_bytes() ==
                (self.export / "EXPORT-INVENTORY.json").read_bytes(), "inventory bytes differ")
        for path in other.rglob("*"):
            os.utime(path, (1_000_000_000, 1_000_000_000))
        previous_root, previous_mask = package.ROOT, os.umask(0o077)
        try:
            package.ROOT = other
            again, again_material = self.assemble()
            reordered = dict(reversed(list(again.items())))
            require(self.archive("core-again.zip", reordered, again_material, profile) == data,
                    "ZIP bytes differ between runs")
        finally:
            package.ROOT = previous_root
            os.umask(previous_mask)

        def altered(name, value):
            return payloads | {name: value}

        flipped = CORE[:-1] + bytes([CORE[-1] ^ 1])
        changed_notice = NOTICE + b"substituted\n"

        self.case("dol_member")
        self.refused("dol", self.rewrite(altered("GameCubicle Paddle.dol", DOL), rehash=True),
                     "unexpected archive member: GameCubicle Core Preview/GameCubicle Paddle.dol")

        self.case("extra_member")
        self.refused("extra", self.rewrite(altered("extra.txt", b"unexpected"), rehash=True),
                     "unexpected archive member")

        self.case("missing_member")
        remaining = {name: value for name, value in payloads.items() if name != "es_systems.xml"}
        self.refused("missing", self.rewrite(remaining), "archive member inventory mismatch")

        self.case("changed_core")
        self.refused("core", self.rewrite(altered("gamecubicle_libretro.so", flipped)),
                     "archive member checksum mismatch")

        self.case("changed_core_rehashed")
        self.refused("core-rehashed", self.rewrite(altered("gamecubicle_libretro.so", flipped), rehash=True),
                     "archive core differs from the Linux build record")

        self.case("changed_notice")
        self.refused("notice", self.rewrite(altered("OPENSSL-NOTICE.txt", changed_notice)),
                     "archive member checksum mismatch")

        self.case("changed_notice_rehashed")
        self.refused("notice-rehashed",
                     self.rewrite(altered("OPENSSL-NOTICE.txt", changed_notice), rehash=True),
                     "archive license notice differs from the Linux build record")

        self.case("changed_setup_rehashed")
        launcher = payloads["launch-retroarch.sh"] + b"\nsubstituted\n"
        self.refused("setup", self.rewrite(altered("launch-retroarch.sh", launcher), rehash=True),
                     "archive member differs from the launch source")

        self.case("prefix_bytes")
        self.refused("prefix", b"PREFIX-GARBAGE" + data, LAYOUT)

        self.case("suffix_bytes")
        self.refused("suffix", data + b"SUFFIX-GARBAGE", LAYOUT)

        self.case("member_tail_bytes")
        tailed = member_tail(data, b"HIDDEN-AFTER-DEFLATE")
        with zipfile.ZipFile(BytesIO(tailed)) as archive:
            require(archive.testzip() is None, "crafted member tail is not a readable ZIP")
        self.refused("member-tail", tailed, LAYOUT)

        license_name = "GameCubicle Core Preview/LICENSE"

        self.case("excess_inflated_bytes")
        excess = restream(data, license_name, raw_deflate(payloads["LICENSE"] + bytes(1 << 20)))
        readable(excess, "excess inflated output")
        self.refused("excess", excess, LAYOUT)

        self.case("directory_payload")
        hidden = directory_payload(data, "GameCubicle Core Preview/", b"HIDDEN-IN-DIRECTORY" * 4096)
        readable(hidden, "directory payload")
        self.refused("directory", hidden, LAYOUT)

        self.case("header_fields")
        first = next(central_records(data))[0]
        # Local version, time and date; central versions, time, date and attributes.
        for offset in (4, 10, 12, *(first + field for field in (4, 6, 12, 14, 36, 38))):
            changed = bytearray(data)
            changed[offset] ^= 1
            self.refused(f"header-{offset}", bytes(changed), LAYOUT)

        self.case("manifest_not_canonical")
        rows = payloads["SHA256SUMS"].splitlines(keepends=True)
        for label, manifest in (("cr", payloads["SHA256SUMS"].replace(b"\n", b"\r")),
                                ("order", b"".join(reversed(rows)))):
            self.refused(f"manifest-{label}", package.serialize(altered("SHA256SUMS", manifest), profile),
                         "archive checksum manifest is not canonical")

        self.case("wrong_export_binding")
        self.record["source_export"] = {"inventory_sha256": "0" * 64}
        try:
            expect("build record does not come from this source export", self.assemble)
        finally:
            self.record["source_export"] = {"inventory_sha256": self.digest}

        self.case("changed_after_verification")
        copy = self.fresh("changed-after-verification")
        launcher_path = "libretro/deck-core/launch-retroarch.sh"
        previous = package.ROOT, package.deck_export.verify

        def verify_then_change(root, digest):
            rows = previous[1](root, digest)
            with (copy / launcher_path).open("ab") as stream:
                stream.write(b"# changed\n")
            return rows

        try:
            package.ROOT, package.deck_export.verify = copy, verify_then_change
            expect(f"export file changed after verification: {launcher_path}", self.assemble)
        except ValueError as error:
            self.failures.append(f"changed_after_verification: {error}")
        finally:
            package.ROOT, package.deck_export.verify = previous

        self.case("verify_export_binding")
        verify = ("--profile", "core-only", "--verify", self.work / "core.zip", "--build", self.work)
        altered_root = self.fresh("verify-root")
        (altered_root / "extra.txt").write_bytes(b"unexpected")
        previous_root = package.ROOT
        for label, root, digest, reason in (
                ("same export", previous_root, self.digest, None),
                ("no digest", previous_root, None, "core-only verification requires --export-sha256"),
                ("other digest", previous_root, "0" * 64, "build record does not come from this source export"),
                ("altered tree", altered_root, self.digest, "export has an extra file: extra.txt")):
            try:
                package.ROOT = root
                code, errors = self.cli(*verify, *(("--export-sha256", digest) if digest else ()))
            finally:
                package.ROOT = previous_root
            if (code != 0) if reason is None else (code == 0 or reason not in errors):
                self.failures.append(f"verify_export_binding, {label}: exit {code}: {errors.strip()[-200:]}")

        script = self.export / "tools/deck_package.py"

        self.case("verify_without_build")
        result = python(script, "--profile", "core-only", "--verify", self.work / "core.zip")
        require(result.returncode != 0 and
                "core-only verification requires the trusted --build directory" in result.stderr,
                f"verified without a build record: {result.stderr}")

        self.case("dol_argument")
        refused = self.work / "with-dol.zip"
        result = python(script, "--profile", "core-only", "--export-sha256", self.digest,
                        "--build", self.work, "--dol", self.dol, "--libretro-header", self.header,
                        "--openssl-notice", self.notice, "--output", refused)
        require(result.returncode != 0 and "core-only packaging accepts no --dol" in result.stderr and
                not os.path.lexists(refused), f"DOL argument accepted: {result.stderr}")

    def setup_cases(self):
        self.case("setup_scripts")
        for name in ("install-on-deck.sh", "launch-retroarch.sh"):
            path = self.export / "libretro/deck-core" / name
            result = subprocess.run(["sh", "-n", str(path)], capture_output=True, timeout=10, check=False)
            require(result.returncode == 0, f"shell syntax: {name}")
            text = path.read_text(encoding="utf-8")
            require("Paddle.dol" not in text and ".dol\"" not in text, f"{name} expects a bundled DOL")
        self.run_setup()

    def run_setup(self):
        """Run the extracted installer and launcher under a temporary HOME."""
        bundle = self.work / "round-trip/GameCubicle Core Preview"
        systems_text = (bundle / "es_systems.xml").read_bytes()

        def shell(home, *args, path=os.defpath):
            return subprocess.run(["sh", *map(str, args)], capture_output=True, text=True, timeout=10,
                                  check=False, cwd=self.work, env={"HOME": str(home), "PATH": path})

        def installed(home):
            root = home / ".local/share/gamecubicle"
            expected = {"gamecubicle_libretro.so": 0o644, "gamecubicle_libretro.info": 0o644,
                        "launch-retroarch.sh": 0o755}
            require({p.name for p in root.iterdir()} == set(expected), "installed file set differs")
            for name, mode in expected.items():
                require((root / name).read_bytes() == (bundle / name).read_bytes() and
                        stat.S_IMODE((root / name).stat().st_mode) == mode, f"installed {name} differs")
            require(not [p for p in home.rglob("*") if p.suffix.lower() == ".dol"], "installer wrote a DOL")

        self.case("setup_install")
        home = self.work / "fresh home"
        home.mkdir()
        result = shell(home, bundle / "install-on-deck.sh")
        require(result.returncode == 0, f"install failed: {result.stderr}")
        installed(home)
        require((home / "ES-DE/custom_systems/es_systems.xml").read_bytes() == systems_text,
                "es_systems.xml differs")
        require(list((home / "ROMs/gamecubicle").iterdir()) == [], "ROM directory is not empty")
        require(not (home / ".var").exists(), "Flatpak directory created without a Flatpak")

        self.case("setup_custom_systems")
        home = self.work / "custom home"
        esde, roms = home / "other ES-DE", home / "other ROMs"
        (esde / "custom_systems").mkdir(parents=True)
        custom = b"<systemList><system><name>mine</name></system></systemList>\n"
        (esde / "custom_systems/es_systems.xml").write_bytes(custom)
        flatpak = home / ".var/app/org.libretro.RetroArch/config/retroarch"
        flatpak.mkdir(parents=True)
        result = shell(home, bundle / "install-on-deck.sh", esde, roms)
        require(result.returncode == 0, f"install failed: {result.stderr}")
        installed(home)
        require((esde / "custom_systems/es_systems.xml").read_bytes() == custom,
                "custom es_systems.xml was changed")
        require("Add the GameCubicle <system> block" in result.stdout, "no merge instruction")
        require((roms / "gamecubicle").is_dir() and
                (flatpak / "info/gamecubicle_libretro.info").is_file(), "custom paths not populated")

        self.case("setup_launcher")
        root = home / ".local/share/gamecubicle"
        launcher = root / "launch-retroarch.sh"
        stubs = self.work / "stubs"
        stubs.mkdir()
        for name, body in (("flatpak", "exit 1"), ("retroarch", "printf '%s\\n' \"$@\"")):
            (stubs / name).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
            (stubs / name).chmod(0o755)
        path = f"{stubs}{os.pathsep}{os.defpath}"
        rom = roms / "gamecubicle/demo file.dol"
        rom.write_bytes(DOL)
        result = shell(home, launcher, rom, path=path)
        require(result.returncode == 0 and result.stdout.splitlines() ==
                ["-L", str(root / "gamecubicle_libretro.so"), str(rom)],
                f"launcher arguments differ: {result.stdout}{result.stderr}")
        for args in ((), (roms / "absent.dol",)):
            result = shell(home, launcher, *args, path=path)
            require(result.returncode == 1 and "PATH_TO_DOL" in result.stderr, "launcher usage differs")

    def preview_cases(self):
        package, profile = self.package, self.package.PREVIEW
        previous = package.ROOT, package.admitted_dol
        try:
            package.ROOT = ROOT
            package.admitted_dol = lambda: package.identity(DOL)
            payloads, material = package.assemble(None, self.dol, self.header, self.notice)
            data = self.archive("preview.zip", payloads, material, profile)

            self.case("preview_round_trip")
            target = self.work / "preview"
            package.extract(package.read_archive(data, material), target)
            require({p.name for p in (target / "GameCubicle Steam Deck Preview").iterdir()} == PREVIEW_MEMBERS,
                    "v1.2 member set changed")

            self.case("preview_changed_core")
            changed = payloads | {"gamecubicle_libretro.so": CORE[:-1] + b"\x01"}
            self.refused("preview-core", self.rewrite(changed, profile=profile),
                         "archive member checksum mismatch", profile)
        finally:
            package.ROOT, package.admitted_dol = previous


def raw_deflate(data):
    deflater = zlib.compressobj(9, zlib.DEFLATED, -zlib.MAX_WBITS)
    return deflater.compress(data) + deflater.flush()


def readable(data, label):
    """A crafted ZIP has to pass zipfile's own checks to be worth refusing."""
    with zipfile.ZipFile(BytesIO(data)) as archive:
        require(archive.testzip() is None, f"crafted {label} is not a readable ZIP")


def central_records(data):
    """Yield each central record's position, name and local header offset."""
    count, _, position = struct.unpack("<HLL", data[-12:-2])
    for _ in range(count):
        name_size, extra, comment = struct.unpack_from("<3H", data, position + 28)
        yield (position, data[position + 46:position + 46 + name_size].decode("ascii"),
               struct.unpack_from("<L", data, position + 42)[0])
        position += 46 + name_size + extra + comment


def restream(data, filename, stream):
    """Replace one member's compressed bytes and fix every size and offset."""
    rows = {name: offset for _, name, offset in central_records(data)}
    target = rows[filename]
    old = struct.unpack_from("<L", data, target + 18)[0]
    start = target + 30 + len(filename)
    delta = len(stream) - old
    out = bytearray(data[:start] + stream + data[start + old:])
    struct.pack_into("<L", out, target + 18, len(stream))
    directory = struct.unpack("<L", data[-6:-2])[0] + delta
    struct.pack_into("<L", out, len(out) - 6, directory)
    for position, name, offset in central_records(out):
        if name == filename:
            struct.pack_into("<L", out, position + 20, len(stream))
        elif offset > target:
            struct.pack_into("<L", out, position + 42, offset + delta)
    return bytes(out)


def member_tail(data, junk):
    """Hide bytes after the last member's deflate stream."""
    with zipfile.ZipFile(BytesIO(data)) as archive:
        last = max(archive.infolist(), key=lambda entry: entry.header_offset)
        payload = archive.read(last)
    return restream(data, last.filename, raw_deflate(payload) + junk)


def directory_payload(data, root, hidden):
    """Add a root directory entry that declares no data but carries a stream."""
    placeholder = root[:-1] + "#"
    buffer = BytesIO()
    with zipfile.ZipFile(BytesIO(data)) as source, zipfile.ZipFile(buffer, "w") as archive:
        entry = zipfile.ZipInfo(placeholder)
        entry.create_system = 3
        entry.external_attr = (stat.S_IFDIR | 0o755) << 16
        archive.writestr(entry, hidden, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        for member in source.infolist():
            archive.writestr(member, source.read(member), compress_type=zipfile.ZIP_DEFLATED,
                             compresslevel=9)
    out = bytearray(buffer.getvalue().replace(placeholder.encode("ascii"), root.encode("ascii")))
    struct.pack_into("<L", out, 14, 0)
    struct.pack_into("<L", out, 22, 0)
    position = next(position for position, name, _ in central_records(out) if name == root)
    struct.pack_into("<L", out, position + 16, 0)
    struct.pack_into("<L", out, position + 24, 0)
    return bytes(out)


def main():
    with tempfile.TemporaryDirectory(prefix="gamecubicle-archive-controls-") as scratch:
        controls = Controls(Path(scratch).resolve())
        for group in (controls.export_cases, controls.rehearsal_cases, controls.archive_cases,
                      controls.setup_cases, controls.preview_cases):
            try:
                group()
            except ValueError as error:
                controls.failures.append(f"{group.__name__}: {error}")
        require(not controls.failures, "; ".join(controls.failures))
        require(controls.ran == CASES, f"cases not run: {sorted(CASES - controls.ran)}")
    print(f"deck_archive_controls_pass cases={len(controls.ran)}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"deck_archive_controls: {error}")
