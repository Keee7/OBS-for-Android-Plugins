#!/usr/bin/env python3
"""Static ELF64/AArch64 and .obsplugin archive inspection aligned with OBS for Android host validator."""
from __future__ import annotations

import hashlib
import json
import re
import struct
from pathlib import Path
from zipfile import BadZipFile, ZipFile

MODULE_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")
MAX_ARCHIVE_COMPRESSED_BYTES = 64 * 1024 * 1024
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 128 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 1024
MAX_BINARY_BYTES = 64 * 1024 * 1024
S_IFMT = 0o170000
S_IFLNK = 0o120000
PT_LOAD = 1
SHT_DYNAMIC = 6
SHT_DYNSYM = 11
SHT_GNU_VERNEED = 0x6FFFFFFE
SHT_GNU_VERSYM = 0x6FFFFFFF
DT_NULL = 0
DT_NEEDED = 1
SHN_UNDEF = 0
STB_GLOBAL = 1
STB_WEAK = 2

ABI_NOTE_SECTION = ".note.obs.android.abi"
ABI_NOTE_NAME = b"OBS_ANDROID_ABI\x00"
ABI_NOTE_TYPE = 0x4F425331
ABI_NOTE_MAGIC = 0x41424F53
ABI_NOTE_STRUCT_VER = 1
TIER_PURE_C = 1
TIER_QT_UI = 2

REQUIRED_EXPORTS = (
    "obs_module_load",
    "obs_module_set_pointer",
    "obs_module_ver",
    "obs_android_plugin_abi_version",
)


def read_cstr(buf: bytes, table_off: int, table_sz: int, idx: int) -> str:
    if idx >= table_sz:
        return ""
    start = table_off + idx
    end = buf.find(b"\x00", start, table_off + table_sz)
    if end < 0:
        end = table_off + table_sz
    return buf[start:end].decode("utf-8", errors="replace")


def format_qt_version(encoded: int) -> str:
    if encoded == 0:
        return ""
    return f"{(encoded >> 16) & 0xFF}.{(encoded >> 8) & 0xFF}.{encoded & 0xFF}"


def qt_minor_series(version_str: str) -> tuple[int, int] | None:
    parts = version_str.split(".")
    if len(parts) < 2 or not all(p.isdigit() for p in parts[:2]):
        return None
    return int(parts[0]), int(parts[1])


def parse_host_symbol_manifest(path: Path) -> dict[str, set[str]]:
    libs: dict[str, set[str]] = {}
    current: set[str] | None = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("@"):
            current = libs.setdefault(line[1:], set())
        elif current is not None:
            current.add(line)
    return libs


def parse_verneed_map(data: bytes, sections: list[dict], verneed_sec: dict | None) -> dict[int, tuple[str, str]]:
    ver_map: dict[int, tuple[str, str]] = {}
    if not verneed_sec or verneed_sec["size"] == 0:
        return ver_map
    str_sec = sections[verneed_sec["link"]]
    pos = 0
    max_entries = verneed_sec["info"] or 256
    for _ in range(max_entries):
        if pos + 16 > verneed_sec["size"]:
            break
        base = verneed_sec["offset"] + pos
        _vn_ver, vn_cnt, vn_file, vn_aux, vn_next = struct.unpack_from("<HHIII", data, base)
        lib_name = read_cstr(data, str_sec["offset"], str_sec["size"], vn_file)
        aux_pos = pos + vn_aux
        for _ in range(vn_cnt):
            if aux_pos + 16 > verneed_sec["size"]:
                break
            a_base = verneed_sec["offset"] + aux_pos
            _vna_hash, _vna_flags, vna_other, vna_name, vna_next = struct.unpack_from("<IHHII", data, a_base)
            ver_idx = vna_other & 0x7FFF
            ver_name = read_cstr(data, str_sec["offset"], str_sec["size"], vna_name)
            if ver_idx >= 2 and ver_name:
                ver_map[ver_idx] = (lib_name, ver_name)
            if vna_next == 0:
                break
            aux_pos += vna_next
        if vn_next == 0:
            break
        pos += vn_next
    return ver_map


def parse_elf_metadata(data: bytes, label: str = "<binary>") -> dict:
    """Parse structural ELF64 AArch64 metadata without binding to a specific host contract."""
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError(f"Not an ELF file: {label}")
    if data[4] != 2 or data[5] != 1:
        raise ValueError(f"Expected 64-bit little-endian ELF: {label}")
    e_type, e_machine = struct.unpack_from("<HH", data, 16)
    if e_type != 3:
        raise ValueError(f"Expected ET_DYN shared object (e_type={e_type}): {label}")
    if e_machine != 183:
        raise ValueError(f"Expected EM_AARCH64 (183), got {e_machine}: {label}")

    e_phoff, e_shoff = struct.unpack_from("<QQ", data, 32)
    e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHHHH", data, 54)

    min_align: int | None = None
    for i in range(e_phnum):
        base = e_phoff + i * e_phentsize
        p_type = struct.unpack_from("<I", data, base)[0]
        if p_type == PT_LOAD:
            p_align = struct.unpack_from("<Q", data, base + 48)[0]
            min_align = p_align if min_align is None else min(min_align, p_align)
    if min_align is None or min_align < 16384:
        raise ValueError(f"Binary is not 16 KB page-aligned (min PT_LOAD p_align={min_align})")

    sections = []
    for i in range(e_shnum):
        base = e_shoff + i * e_shentsize
        sh_name, sh_type = struct.unpack_from("<II", data, base)
        sh_offset, sh_size = struct.unpack_from("<QQ", data, base + 24)
        sh_link, sh_info = struct.unpack_from("<II", data, base + 40)
        sh_entsize = struct.unpack_from("<Q", data, base + 56)[0]
        sections.append({
            "name_idx": sh_name,
            "type": sh_type,
            "offset": sh_offset,
            "size": sh_size,
            "link": sh_link,
            "info": sh_info,
            "entsize": sh_entsize,
        })
    shstr = sections[e_shstrndx]
    for sec in sections:
        sec["name"] = read_cstr(data, shstr["offset"], shstr["size"], sec["name_idx"])

    abi_sec = next((s for s in sections if s["name"] == ABI_NOTE_SECTION), None)
    if not abi_sec or abi_sec["size"] < 60:
        raise ValueError(f"Missing {ABI_NOTE_SECTION} section in {label}")
    nb = abi_sec["offset"]
    namesz, descsz, ntype = struct.unpack_from("<III", data, nb)
    nname = data[nb + 12:nb + 28]
    if namesz != 16 or descsz != 32 or ntype != ABI_NOTE_TYPE or nname != ABI_NOTE_NAME:
        raise ValueError(f"Malformed {ABI_NOTE_SECTION} header in {label}")
    magic, struct_ver, abi_ver, tier, ndk_major, min_sdk, libobs_api_ver, qt_ver_enc = struct.unpack_from(
        "<8I", data, nb + 28
    )
    if magic != ABI_NOTE_MAGIC or struct_ver != ABI_NOTE_STRUCT_VER:
        raise ValueError(f"Invalid ABI note magic/version in {label}")
    if tier not in (TIER_PURE_C, TIER_QT_UI):
        raise ValueError(f"Unsupported plugin tier={tier}")
    is_qt_ui = tier == TIER_QT_UI
    qt_version_str = format_qt_version(qt_ver_enc) if is_qt_ui else ""
    if not is_qt_ui and qt_ver_enc != 0:
        raise ValueError(f"Pure-C plugin must have qt_version=0 in ELF note (got 0x{qt_ver_enc:x})")

    dyn_sec = next((s for s in sections if s["type"] == SHT_DYNAMIC), None)
    dynsym_sec = next((s for s in sections if s["type"] == SHT_DYNSYM), None)
    verneed_sec = next((s for s in sections if s["type"] == SHT_GNU_VERNEED), None)
    versym_sec = next((s for s in sections if s["type"] == SHT_GNU_VERSYM), None)
    if not dyn_sec or not dynsym_sec:
        raise ValueError(f"Missing .dynamic or .dynsym in {label}")

    dynstr = sections[dyn_sec["link"]]
    dt_needed: list[str] = []
    ent_sz = dyn_sec["entsize"] or 16
    for pos in range(0, dyn_sec["size"], ent_sz):
        tag, val = struct.unpack_from("<QQ", data, dyn_sec["offset"] + pos)
        if tag == DT_NULL:
            break
        if tag == DT_NEEDED:
            dt_needed.append(read_cstr(data, dynstr["offset"], dynstr["size"], val))

    verneed_map = parse_verneed_map(data, sections, verneed_sec)
    private_verneeds = [
        f"{ver_name} ({lib_name})"
        for lib_name, ver_name in verneed_map.values()
        if ver_name == "Qt_6_PRIVATE_API" or ver_name.endswith("_PRIVATE_API")
    ]
    if private_verneeds:
        raise ValueError("Disallowed Qt private API version: " + ", ".join(sorted(private_verneeds)))

    symstr = sections[dynsym_sec["link"]]
    sym_ent_sz = dynsym_sec["entsize"] or 24
    exported: set[str] = set()
    undefined_global: list[tuple[str, str]] = []
    for sym_idx, pos in enumerate(range(0, dynsym_sec["size"], sym_ent_sz)):
        st_name, st_info, _other, st_shndx = struct.unpack_from("<IBBH", data, dynsym_sec["offset"] + pos)
        if st_name == 0:
            continue
        sym = read_cstr(data, symstr["offset"], symstr["size"], st_name)
        bind = st_info >> 4
        if st_shndx != SHN_UNDEF:
            if bind in (STB_GLOBAL, STB_WEAK):
                exported.add(sym)
        elif bind == STB_GLOBAL:
            ver_lib = ""
            if versym_sec and (sym_idx + 1) * 2 <= versym_sec["size"]:
                v_idx = struct.unpack_from("<H", data, versym_sec["offset"] + sym_idx * 2)[0] & 0x7FFF
                if v_idx in verneed_map:
                    ver_lib = verneed_map[v_idx][0]
            undefined_global.append((sym, ver_lib))

    for req in REQUIRED_EXPORTS:
        if req not in exported:
            raise ValueError(f"Missing required exported symbol '{req}'")

    return {
        "abi_version": abi_ver,
        "tier": "qt-ui" if is_qt_ui else "pure-c",
        "qt_version": qt_version_str,
        "ndk_major": ndk_major,
        "min_sdk": min_sdk,
        "libobs_api_ver": libobs_api_ver,
        "min_align": min_align,
        "dt_needed": dt_needed,
        "undefined_global": undefined_global,
        "binary_sha256": hashlib.sha256(data).hexdigest(),
    }


def check_elf_against_host(
    elf_meta: dict,
    contract: dict,
    host_symbols: dict[str, set[str]] | None,
    host_qt_override: str = "",
) -> tuple[bool, str]:
    """Check parsed ELF metadata against a single host ABI contract + symbol manifest."""
    is_qt_ui = elf_meta["tier"] == "qt-ui"
    if elf_meta["abi_version"] != contract["abi_version"]:
        return False, f"ABI mismatch (plugin={elf_meta['abi_version']}, host={contract['abi_version']})"
    if elf_meta["ndk_major"] != contract["ndk_major"]:
        return False, f"NDK major mismatch (plugin=r{elf_meta['ndk_major']}, host=r{contract['ndk_major']})"
    if elf_meta["min_sdk"] == 0 or elf_meta["min_sdk"] > contract["min_sdk"]:
        return False, f"min_sdk too high (plugin={elf_meta['min_sdk']}, host<={contract['min_sdk']})"

    if is_qt_ui:
        expected_qt = host_qt_override or contract.get("qt_version", "")
        elf_series = qt_minor_series(elf_meta["qt_version"])
        exp_series = qt_minor_series(expected_qt)
        if not elf_series or not exp_series or elf_series != exp_series:
            return False, f"Qt major.minor mismatch (plugin={elf_meta['qt_version']}, host={expected_qt})"

    allowed_needed = set(contract["allowed_dt_needed"])
    if is_qt_ui:
        allowed_needed |= set(contract.get("allowed_qt_ui_dt_needed", []))
    disallowed = [dep for dep in elf_meta["dt_needed"] if dep not in allowed_needed]
    if disallowed:
        return False, f"Disallowed DT_NEEDED: {', '.join(disallowed)}"

    allowed_fe = set(contract["allowed_frontend_api_symbols"])
    if is_qt_ui:
        allowed_fe |= set(contract.get("allowed_qt_ui_frontend_api_symbols", []))
    forbidden_qt_frags = tuple(contract.get("forbidden_qt_private_symbols", []))

    forbidden_fe = []
    forbidden_priv = []
    missing_host = []
    for sym, ver_lib in elf_meta["undefined_global"]:
        if sym.startswith("obs_frontend_") and sym not in allowed_fe:
            forbidden_fe.append(sym)
        if is_qt_ui and any(frag in sym for frag in forbidden_qt_frags):
            forbidden_priv.append(sym)
        if host_symbols:
            if ver_lib and ver_lib in host_symbols:
                if sym not in host_symbols[ver_lib]:
                    missing_host.append(f"{sym} ({ver_lib})")
            elif sym.startswith("obs_frontend_") and "libobs-frontend-api.so" in host_symbols:
                if sym not in host_symbols["libobs-frontend-api.so"]:
                    missing_host.append(f"{sym} (libobs-frontend-api.so)")
            elif (sym.startswith("obs_") or sym.startswith("gs_")) and "liblibobs.so" in host_symbols:
                if sym not in host_symbols["liblibobs.so"] and sym not in host_symbols.get("libobs-frontend-api.so", set()):
                    missing_host.append(f"{sym} (liblibobs.so)")

    if forbidden_priv:
        return False, "Disallowed Qt private symbols: " + ", ".join(sorted(forbidden_priv)[:5])
    if forbidden_fe:
        return False, "Disallowed obs-frontend-api symbols: " + ", ".join(sorted(forbidden_fe)[:5])
    if missing_host:
        return False, "Host missing required symbols: " + ", ".join(missing_host[:5])

    return True, ""


def inspect_obsplugin_archive(
    pkg_path: Path,
    expected_module: str | None = None,
    expected_id: str | None = None,
    expected_version: str | None = None,
) -> dict:
    """Validate .obsplugin archive structure, limits, manifest consistency, and parsed ELF metadata."""
    raw_pkg = pkg_path.read_bytes()
    pkg_sha = hashlib.sha256(raw_pkg).hexdigest()
    file_size = len(raw_pkg)
    if file_size > MAX_ARCHIVE_COMPRESSED_BYTES:
        raise ValueError(
            f"Archive exceeds {MAX_ARCHIVE_COMPRESSED_BYTES // (1024 * 1024)} MB compressed limit "
            f"({file_size / (1024 * 1024):.1f} MB)"
        )

    try:
        zf = ZipFile(pkg_path, "r")
    except BadZipFile as exc:
        raise ValueError(f"Invalid .obsplugin ZIP archive: {exc}") from exc

    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ARCHIVE_ENTRIES:
            raise ValueError(f"Archive exceeds {MAX_ARCHIVE_ENTRIES} entries limit (found {len(infos)})")

        names: set[str] = set()
        so_entries: list[str] = []
        total_uncompressed = 0
        for zi in infos:
            name = zi.filename
            names.add(name)
            if name.startswith("/") or ".." in Path(name).parts or "\\" in name:
                raise ValueError(f"Unsafe path in archive: {name}")
            mode = (zi.external_attr >> 16) & S_IFMT
            if mode == S_IFLNK:
                raise ValueError(f"Plugin packages must not contain symbolic links: {name}")
            if zi.is_dir() or name.endswith("/"):
                continue
            total_uncompressed += zi.file_size
            if total_uncompressed > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                raise ValueError(
                    f"Archive exceeds {MAX_ARCHIVE_UNCOMPRESSED_BYTES // (1024 * 1024)} MB uncompressed limit"
                )
            if name.startswith("data/") and name.endswith(".so"):
                raise ValueError(f"data/ must not contain shared libraries: {name}")
            if name.endswith(".so"):
                so_entries.append(name)

        if len(so_entries) != 1:
            raise ValueError(
                f"Expected exactly 1 arm64-v8a .so binary (bin/arm64-v8a/<module>.so), found {so_entries}"
            )
        so_entry = so_entries[0]
        if not so_entry.startswith("bin/arm64-v8a/") or "/" in so_entry[len("bin/arm64-v8a/"):]:
            raise ValueError(f"Invalid entry binary path (expected bin/arm64-v8a/<module>.so, got {so_entry})")

        module = Path(so_entry).stem
        if not MODULE_RE.fullmatch(module):
            raise ValueError(f"Invalid module name '{module}' in archive binary '{so_entry}'")
        if expected_module is not None and module != expected_module:
            raise ValueError(f"Expected binary bin/arm64-v8a/{expected_module}.so, found {so_entry}")
        if "data/manifest.json" not in names:
            raise ValueError("Missing data/manifest.json in archive")

        manifest = json.loads(zf.read("data/manifest.json").decode("utf-8"))
        so_bytes = zf.read(so_entry)

    if not isinstance(manifest, dict):
        raise ValueError("data/manifest.json must be a JSON object")
    if len(so_bytes) < 64 or len(so_bytes) > MAX_BINARY_BYTES:
        raise ValueError(f"Invalid plugin .so file size ({len(so_bytes)} bytes)")
    if expected_id is not None and manifest.get("id") != expected_id:
        raise ValueError(f"manifest.json id mismatch: archive={manifest.get('id')!r}, plugin.json={expected_id!r}")
    if expected_version is not None and str(manifest.get("version", "")) != expected_version:
        raise ValueError(
            f"manifest.json version mismatch: archive={manifest.get('version')!r}, plugin.json={expected_version!r}"
        )

    elf_meta = parse_elf_metadata(so_bytes, so_entry)
    android_meta = manifest.get("android")
    if not isinstance(android_meta, dict):
        raise ValueError("data/manifest.json is missing the 'android' metadata object")
    if android_meta.get("arch") != "arm64-v8a":
        raise ValueError(f"manifest.json android.arch must be 'arm64-v8a' (got {android_meta.get('arch')!r})")
    if android_meta.get("tier") != elf_meta["tier"]:
        raise ValueError(
            f"manifest.json android.tier ({android_meta.get('tier')!r}) does not match ELF ({elf_meta['tier']!r})"
        )
    if android_meta.get("abi_version") != elf_meta["abi_version"]:
        raise ValueError(
            f"manifest.json android.abi_version ({android_meta.get('abi_version')!r}) "
            f"does not match ELF ({elf_meta['abi_version']!r})"
        )
    if android_meta.get("ndk_major") != elf_meta["ndk_major"]:
        raise ValueError(
            f"manifest.json android.ndk_major ({android_meta.get('ndk_major')!r}) "
            f"does not match ELF ({elf_meta['ndk_major']!r})"
        )
    if android_meta.get("min_sdk") != elf_meta["min_sdk"]:
        raise ValueError(
            f"manifest.json android.min_sdk ({android_meta.get('min_sdk')!r}) "
            f"does not match ELF ({elf_meta['min_sdk']!r})"
        )
    if elf_meta["tier"] == "qt-ui" and android_meta.get("qt_version") != elf_meta["qt_version"]:
        raise ValueError(
            f"manifest.json android.qt_version ({android_meta.get('qt_version')!r}) "
            f"does not match ELF ({elf_meta['qt_version']!r})"
        )
    if android_meta.get("binary_sha256") and android_meta["binary_sha256"] != elf_meta["binary_sha256"]:
        raise ValueError("manifest.json android.binary_sha256 does not match ELF binary")

    return {
        "module": module,
        "id": str(manifest.get("id", "")),
        "version": str(manifest.get("version", "")),
        "file_size": file_size,
        "package_sha256": pkg_sha,
        "manifest": manifest,
        "elf": elf_meta,
    }
