from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable
from email.message import EmailMessage
from functools import lru_cache
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from httpx import AsyncClient

try:
    import tomllib  # ty: ignore
except ModuleNotFoundError:
    # noinspection PyUnresolvedReferences
    import tomli as tomllib  # ty: ignore


name = "rustup"
rustup_targets = {
    "aarch64-apple-darwin": "f7c7e11eb2e07f006e532a8aaac77b32f4527d305ac386c0c633ca6133d35ca9",
    "aarch64-linux-android": "827ae8db432a41c3e91a0f81b7b4d9bcdff3febc6bdb6550935c10b920b06b2d",
    "aarch64-pc-windows-msvc": "58005a321c5dcb9c4457c0a13bb5d6a56a5793efaef429004edaa1db33019b59",
    "aarch64-unknown-linux-gnu": "a9c168dbea81a84671c6b7a5c1795cb0eb699020110d107ddfca427bd797e697",
    "aarch64-unknown-linux-musl": "7fdbb23acf6495efee2e371580c52b365917551b4835090a225c44ac30915235",
    "arm-linux-androideabi": "ffe4cef61f0c55f838ddef0193e0677b0129a2ae956da0fc40e6f9920daca900",
    "arm-unknown-linux-gnueabi": "46ea65d28e588eb54987037f3ff06f580906aaab1d0f97d09261e5e0164230a3",
    "arm-unknown-linux-gnueabihf": "2287f3a80cc7e96ec0add42d2d2b391f0620c34e11f4445e82e48fadb99801fb",
    "armv7-linux-androideabi": "d7acd55f085e1cc240f37ba32a207346e049cee3b9417aedd65a9557f556d106",
    "armv7-unknown-linux-gnueabihf": "fb8cc6c0ff713fd405a6940c80138516da9b75e6649e280cb65342afa3dcf188",
    "i686-apple-darwin": "0d4b45d8570a2dacf4a60e66d1271d61baa8df6938896075dd9521d67f4cef75",
    "i686-linux-android": "bd30e87240a9bc30297cbf2d703f2fdebcb0d2d966285100a64182b41104ea19",
    "i686-pc-windows-gnu": "6a74aebd4c4e9dae7c274d9297660a670990d99d3a68814cb84c386695378c7a",
    "i686-pc-windows-msvc": "26f8b9042534b7d3d22d6c14deb6c9b1d21c99625156a1f6e89614ee99840f0b",
    "i686-unknown-linux-gnu": "01c158bbee6bf70a57bd2642349b6f70e0be8b98b366fc4bbe38dfe7f82e1acb",
    "loongarch64-unknown-linux-gnu": "e5326b473968a7b0e0958609a13d8f6f1afa8da4c8a2a4c496dfa947bc1f65f0",
    "loongarch64-unknown-linux-musl": "92e4418e0556d58eea9556527910d365dd7819d8dd0c86463fe706abe8bf7c4b",
    "mips-unknown-linux-gnu": "d06121ac0e196c4d7c0d3b3e8f1910fe757338ea1531f077c70c98e8b3747ccc",
    "mips64-unknown-linux-gnuabi64": "631ed18bfccfba20405ac6d94b9aaee17fb31415ffbc60007f08bbef324fc427",
    "mips64el-unknown-linux-gnuabi64": "644cec63e594707a6098585038cf47e28546c2abe0dde7149cde71d79a0be674",
    "mipsel-unknown-linux-gnu": "13be3b14c23ff04b26a9b187602728ff640724ebe25a5a855c9d3481ad2317af",
    "powerpc-unknown-linux-gnu": "e11873fedc27a3a191229eb4b7230bac48cf4a9bd08398b7dc5a5c3b0834f419",
    "powerpc64-unknown-linux-gnu": "9e98b6b46f7b083a9e18e1492b9fa0527b46262c481a95386aa48cfa1c32a110",
    "powerpc64le-unknown-linux-gnu": "96d46b6164ff778288c789e7e94dd09ce55d35777043aabe4e7af1d99b04bd71",
    "powerpc64le-unknown-linux-musl": "d0f97151d3ed165ca11c68b460cabf1b828dc605525ce68bb0ef8f62f78ac8b6",
    "s390x-unknown-linux-gnu": "c60999321d0363f6e4d75b646f59ba25feb41b20f872ffb3a46b9a9aea6da1fc",
    "x86_64-apple-darwin": "b9610730ddeef52765723847866fd1e3540b2bf7d5ab0c324aa143a5edf25ba0",
    "x86_64-linux-android": "82cf95a9dd333c4f12b54adb031872be2a81d99da5ed95055194b99e93e80f0c",
    "x86_64-pc-windows-gnu": "d2845ad914acf5add202100c0a7ddf19ab1c3e52521e12841bafff13888e49bb",
    "x86_64-pc-windows-msvc": "00f139da614dced87d3c3d4121c43eebdac3c1bf8a5ee86b9d80dfd71c8d70fd",
    "x86_64-unknown-freebsd": "75761aeaa57195f998cb0dd641508a10c528b4d8ea6dcd91465ead110b969439",
    "x86_64-unknown-illumos": "f8d09f899b6021881e3bbd46fb758096284e15a97604ea1f8f274db88efd2890",
    "x86_64-unknown-linux-gnu": "5be191e8c70a5007074254cb74d78dbfdd25cd5a61c27de7b8e5410122ec24f4",
    "x86_64-unknown-linux-musl": "2ba97d668c06dc4b1884f2a3fa6f4cf14b9bd0c1db379af7e4f87a705ff19edd",
    "x86_64-unknown-netbsd": "a129f99a981c6e7ea6b9c22930be7387eb91b06ab1e3d50571edf2e2d3cd40d0",
}


# Target for which we can upload wheels to PyPI
# https://github.com/pypi/warehouse/blob/0093be2a41b135995c567915012596c6f0d66e6b/warehouse/forklift/legacy.py#L116-L132
# glibc 2.17 is good enough
pypi_targets = {
    "aarch64-apple-darwin": "macosx_11_0_arm64",
    "aarch64-pc-windows-msvc": "win_arm64",
    "aarch64-unknown-linux-gnu": "manylinux_2_17_aarch64",
    "aarch64-unknown-linux-musl": "musllinux_1_1_aarch64",
    # TODO: abi or abihf?
    "arm-unknown-linux-gnueabi": "linux_armv6l",
    "armv7-unknown-linux-gnueabihf": "manylinux_2_17_armv7l",
    "i686-pc-windows-msvc": "win32",
    "i686-unknown-linux-gnu": "manylinux_2_17_i686",
    "powerpc64-unknown-linux-gnu": "manylinux_2_17_ppc64",
    "powerpc64le-unknown-linux-gnu": "manylinux_2_17_ppc64le",
    "powerpc64le-unknown-linux-musl": "musllinux_1_1_ppc64le",
    "s390x-unknown-linux-gnu": "manylinux_2_17_s390x",
    "x86_64-apple-darwin": "macosx_10_12_x86_64",
    "x86_64-pc-windows-msvc": "win_amd64",
    "x86_64-unknown-linux-gnu": "manylinux_2_17_x86_64",
    "x86_64-unknown-linux-musl": "musllinux_1_1_x86_64",
}


@lru_cache
def get_versions() -> tuple[str, str]:
    """The version of rustup is the version of this package."""
    pyproject_toml = tomllib.loads(
        Path(__file__).parent.parent.parent.joinpath("pyproject.toml").read_text()
    )
    version = pyproject_toml["project"]["version"]
    # strip post-release using the fourth digit
    rustup_version = ".".join(version.split(".")[:3])
    if pyproject_toml["project"]["name"] != "rustup":
        raise ValueError("`project.name` in pyproject.toml must be rustup")

    return version, rustup_version


def get_project_version() -> str:
    return get_versions()[0]


def get_rustup_version() -> str:
    return get_versions()[1]


def make_message(headers: Iterable[tuple[str, str | list[str]]], payload=None):
    msg = EmailMessage()
    for key, value in headers:
        if isinstance(value, list):
            for value_part in value:
                msg[key] = value_part
        else:
            msg[key] = value
    if payload:
        msg.set_payload(payload)
    return msg


def exe_suffix_for_target(target: str) -> str:
    if target.split("-")[2] == "windows":
        return ".exe"
    else:
        return ""


async def download_binary(client: AsyncClient, target: str, output_dir: Path) -> str:
    exe_suffix = exe_suffix_for_target(target)
    url = f"https://static.rust-lang.org/rustup/archive/{get_rustup_version()}/{target}/rustup-init{exe_suffix}"
    output_path = output_dir.joinpath(f"rustup-init-{target}{exe_suffix}")

    async with client.stream("GET", url) as response:
        response.raise_for_status()
        with output_path.open("wb") as f:
            async for chunk in response.aiter_bytes():
                f.write(chunk)

    output_path.chmod(0o755)

    return target


def get_dist_info_dir() -> str:
    return f"rustup-{get_project_version()}.dist-info"


def write_metadata(
    write_file: Callable[[str, str], None], tag: str
) -> tuple[str, str, str]:
    """Split out for prepare_metadata_for_build_wheel"""
    dist_info_dir = get_dist_info_dir()
    wheel = [
        ("Wheel-Version", "1.0"),
        ("Generator", "rustup-pypi rustup.build_rustup_wheels"),
        ("Root-Is-Purelib", "false"),
        ("Tag", tag),
    ]
    wheel = make_message(wheel).as_string()
    write_file(f"{dist_info_dir}/WHEEL", wheel)

    metadata = [
        ("Metadata-Version", "2.4"),
        ("Name", name),
        ("Version", get_project_version()),
        ("Description-Content-Type", "text/markdown"),
        ("Project-URL", "Source Code, https://github.com/konstin/rustup-pypi"),
        # Captures both the Python code and rustup
        ("License-Expression", "MIT OR Apache-2.0"),
    ]
    metadata = make_message(
        metadata, Path(__file__).parent.parent.parent.joinpath("Readme.md").read_text()
    ).as_string()
    write_file(f"{dist_info_dir}/METADATA", metadata)

    pyproject_toml = Path(__file__).parent.parent.parent.joinpath("pyproject.toml")
    proxy_names = tomllib.loads(pyproject_toml.read_text())["project"]["scripts"]
    entry_points = "[console_scripts]\n"
    for proxy_name, proxy_symbol in proxy_names.items():
        entry_points += f"{proxy_name} = {proxy_symbol}\n"
    write_file(f"{dist_info_dir}/entry_points.txt", entry_points)

    return metadata, wheel, entry_points


def write_wheel(
    binary_dir: Path, sha256: str, dist_dir: Path, target_triple: str, pypi_target: str
) -> str:
    tag = f"py3-none-{pypi_target}"
    wheel_basename = f"rustup-{get_project_version()}-{tag}.whl"

    exe_suffix = exe_suffix_for_target(target_triple)
    binary_path = binary_dir.joinpath(f"rustup-init-{target_triple}{exe_suffix}")

    with ZipFile(dist_dir.joinpath(wheel_basename), "w", ZIP_DEFLATED) as fp:
        scripts_dir = f"rustup-{get_project_version()}.data/scripts"
        # Not rustup-init, but rustup, we want the installed binary
        fp.write(binary_path, f"{scripts_dir}/rustup{exe_suffix}")

        record: list[tuple[str, str, int | str]] = []
        shim_py = Path(__file__).parent.joinpath("shim.py")
        shim = shim_py.read_text()
        fp.writestr("rustup/shim.py", shim)
        record.append(
            (
                "rustup/shim.py",
                f"sha256={hashlib.sha256(shim.encode()).hexdigest()}",
                shim_py.stat().st_size,
            )
        )

        dist_info_dir = get_dist_info_dir()
        metadata, wheel, entry_points = write_metadata(fp.writestr, tag)
        record += [
            (
                f"{scripts_dir}/rustup{exe_suffix}",
                f"sha256={sha256}",
                binary_dir.stat().st_size,
            ),
            (
                f"{dist_info_dir}/entry_points.txt",
                f"sha256={hashlib.sha256(entry_points.encode()).hexdigest()}",
                len(entry_points.encode()),
            ),
            (
                f"{dist_info_dir}/WHEEL",
                f"sha256={hashlib.sha256(wheel.encode()).hexdigest()}",
                len(wheel.encode()),
            ),
            (
                f"{dist_info_dir}/METADATA",
                f"sha256={hashlib.sha256(metadata.encode()).hexdigest()}",
                len(metadata.encode()),
            ),
            (
                f"{dist_info_dir}/RECORD",
                "",
                "",
            ),
        ]
        record_text = "\n".join(
            f"{file_name},{file_hash},{size}" for file_name, file_hash, size in record
        )
        fp.writestr(f"{dist_info_dir}/RECORD", record_text)

    return wheel_basename
