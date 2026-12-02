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
    "aarch64-apple-darwin": "ec1b9233e7f72990ecd8e62063fa7f6c3dfc2bec8e97f88bff165f9100ac696a",
    "aarch64-linux-android": "3a4a2964258fb730d7203f96bcd88110712463e25e3ce6118b961f736b59420d",
    "aarch64-pc-windows-msvc": "01aa49cf9574a8bd0ae52005d7de2590e8f27181ded6748236e702c92aef826d",
    "aarch64-unknown-linux-gnu": "15f6e4ce9f583b929c996c91562bad6d4454f3281de858b02cdfdef615fac433",
    "aarch64-unknown-linux-musl": "1ddf36182ac5d1782dbeefcb9bea7f5f9412d88f4a0d5047b1564a223624e8c6",
    "arm-linux-androideabi": "563b7a7dba7966f7c4e18bd1eaece4adfa8029104115bce69330cb8717614f68",
    "arm-unknown-linux-gnueabi": "3e600096efb006e3d195ab51b52d84a8ac0c42cdda640aca908d89cbb6534106",
    "arm-unknown-linux-gnueabihf": "b09b0b665fb7ea11f9b477f720e73ac1ec30c3f8661c99ca03941d365432c4c5",
    "armv7-linux-androideabi": "91288572bbd3f514539dd3cc7a637c1efc6cdd6bbf0612e59d2a9c017a623e81",
    "armv7-unknown-linux-gnueabihf": "6f34abb0d553273ce08306ea3adb758d0171f21090cc5ad5426f474ded5504d1",
    "i686-apple-darwin": "0d4b45d8570a2dacf4a60e66d1271d61baa8df6938896075dd9521d67f4cef75",
    "i686-linux-android": "bd30e87240a9bc30297cbf2d703f2fdebcb0d2d966285100a64182b41104ea19",
    "i686-pc-windows-gnu": "6277a10e2d854e2656751e675c88a031667dfafdcf5aab784446785d7e05d6cc",
    "i686-pc-windows-msvc": "c036fd639f3a1df5ba673e5f5c2decc685c3881dfb3ea8dbd21c439f9ed643a0",
    "i686-unknown-linux-gnu": "5b993042a9f0d3577592f08cb76f8b850951487c2556d90f6e9846abbb083a88",
    "loongarch64-unknown-linux-gnu": "8b1321b6983331bc8186bb1b35ff5c26465777d35394358eb1f25c6cbca899a8",
    "loongarch64-unknown-linux-musl": "9deac3ea405a1b9f3abde5a62b3b9e59b6bb8e4c1623b82ba1f8aa07e7bbbb69",
    "mips-unknown-linux-gnu": "d06121ac0e196c4d7c0d3b3e8f1910fe757338ea1531f077c70c98e8b3747ccc",
    "mips64-unknown-linux-gnuabi64": "631ed18bfccfba20405ac6d94b9aaee17fb31415ffbc60007f08bbef324fc427",
    "mips64el-unknown-linux-gnuabi64": "644cec63e594707a6098585038cf47e28546c2abe0dde7149cde71d79a0be674",
    "mipsel-unknown-linux-gnu": "13be3b14c23ff04b26a9b187602728ff640724ebe25a5a855c9d3481ad2317af",
    "powerpc-unknown-linux-gnu": "ee16cd944ee4267caea2eebb0cbbc597ccdb4adc3d15fb32ab55d4109d857701",
    "powerpc64-unknown-linux-gnu": "53e7b80007a395347e312b45beaca376563fdd32412b5f29413d35e98621697a",
    "powerpc64le-unknown-linux-gnu": "86ebc5b46b20013fca57dff4f83aa0c325ee90914626ce1c80ae76e126e48afb",
    "powerpc64le-unknown-linux-musl": "8bee6e9158cbfba278df2b28941e64450be4b4aac423881ee380d3e85f774deb",
    "s390x-unknown-linux-gnu": "312ac9390467fd7870f8aff6557c7cb3bff0a04bb11b263173fdfd81586da641",
    "x86_64-apple-darwin": "259e2b84274434085163fe8d556510571772cda2aa6d87ca6aa664f57bc644e3",
    "x86_64-linux-android": "58a68e1f5dbbd5bce6fce883e6855f3051cbf34477ce8ab203fbd353619d7aa6",
    "x86_64-pc-windows-gnu": "6d5b5709addc0122c916d8c810da8d8a7b086a5d64fa805ef404d506392aadc8",
    "x86_64-pc-windows-msvc": "6f4bef66261261fcb43131be8720bab817d403a09edec7455c371974b90bdb7e",
    "x86_64-unknown-freebsd": "af29791be32fd2f926865a983edc97f452078e6d1b4a6037d12ca2f8e67ffa3d",
    "x86_64-unknown-illumos": "0eb2fcda476b638a4f46f70865dfb9f0ac8fa42cea2225f72787119ead6d0d05",
    "x86_64-unknown-linux-gnu": "dda7234360b7f578ca8b0ddcb80145646fa61a67c1720a5abc7051b35c9fcb71",
    "x86_64-unknown-linux-musl": "331228566cc931f32cd684f9bebc5956a5e5d7394c8d5de595f196a658ab98e6",
    "x86_64-unknown-netbsd": "f131e9b55c14895dce911bcee768a9f700408379779426c70ee98dbd9c7f79ad",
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
