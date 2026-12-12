from __future__ import annotations

import hashlib
import sys
from collections.abc import Callable, Iterable
from email.message import EmailMessage
from functools import lru_cache
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

if sys.version_info >= (3, 11):
    from httpx2 import AsyncClient
else:
    from httpx import AsyncClient

try:
    import tomllib  # ty: ignore
except ModuleNotFoundError:
    # noinspection PyUnresolvedReferences
    import tomli as tomllib  # ty: ignore


name = "rustup"
rustup_targets = {
    "aarch64-apple-darwin": "63752a1919a3a4793173ec70f8f212621a7ce38ba6a246095984482f4de20f9f",
    "aarch64-linux-android": "d0efb9baf38d860790ae73883348ac0e0a07ff31ade8066a3f0dbdfc5058b20a",
    "aarch64-pc-windows-msvc": "407e0d72f81d26a01f9d032b8317908cbb2917ba22765474b682b41390792ad9",
    "aarch64-unknown-linux-gnu": "9f608c142e0e38a78957d0661ba1dfaf0b6fb37184cfaa4b9a0aa57af6184282",
    "aarch64-unknown-linux-musl": "956deacdc27ab82ae7ac821d5d3e9e95e4795d476d17efe99743bb8531ca1031",
    "arm-linux-androideabi": "bef55b30b4e827f424b9021c7112188bb66ebd1aa71e9981d3e31dd789e4cfdd",
    "arm-unknown-linux-gnueabi": "4053cbe46140f8c6dd9c657e0b8fead09ec35f77bcd740c8a32f8ce54a80eb57",
    "arm-unknown-linux-gnueabihf": "56319bf0c965276fac4c5be99241782d03b647cc79af8934ba9afda0351288cc",
    "armv7-linux-androideabi": "4ef1522827cb6840229496ac55f439c7613c2655c7349e78ebc2dee7bcb52589",
    "armv7-unknown-linux-gnueabihf": "3d5771c716551ee55368be40e02859705f06d725b31df07c15e3593be2d2a5de",
    "i686-apple-darwin": "0d4b45d8570a2dacf4a60e66d1271d61baa8df6938896075dd9521d67f4cef75",
    "i686-linux-android": "bd30e87240a9bc30297cbf2d703f2fdebcb0d2d966285100a64182b41104ea19",
    "i686-pc-windows-gnu": "6392ca73bf686a868f0567565cc144f742eb3e9e297dbf8a16402ea5ca2b229a",
    "i686-pc-windows-msvc": "fa448cc3839d6fbacb5ed1954c16f60c4d16e7e6476677a66fffb34dc91bd201",
    "i686-unknown-linux-gnu": "ef58377096e940ed8ba0d7f8841e6d125922d9d218e04897a05b7f667cf6f5c5",
    "loongarch64-unknown-linux-gnu": "5bb6b00ef4790882169481d6a6c741cfec3c8353f8ffcbc1d3c7dea7ded794a3",
    "loongarch64-unknown-linux-musl": "5990d16c1f283049dbe444d2f42b1838cc418e5d34873ad90380be309e68ee08",
    "mips-unknown-linux-gnu": "d06121ac0e196c4d7c0d3b3e8f1910fe757338ea1531f077c70c98e8b3747ccc",
    "mips64-unknown-linux-gnuabi64": "631ed18bfccfba20405ac6d94b9aaee17fb31415ffbc60007f08bbef324fc427",
    "mips64el-unknown-linux-gnuabi64": "644cec63e594707a6098585038cf47e28546c2abe0dde7149cde71d79a0be674",
    "mipsel-unknown-linux-gnu": "13be3b14c23ff04b26a9b187602728ff640724ebe25a5a855c9d3481ad2317af",
    "powerpc-unknown-linux-gnu": "91c157149bdc5a7a0abe54b379eba45fdacdb09ca08a004149d09db579a4faec",
    "powerpc64-unknown-linux-gnu": "455438300b07ae7b623bd32f8c4785160438ae3d82579c158807ec491217ba9b",
    "powerpc64le-unknown-linux-gnu": "d5b321db031525fbee38b736846f07a16df22b354a1964bbb79ff83495dbc0c9",
    "powerpc64le-unknown-linux-musl": "334e1e79626a20a31f5cbc4d16e0386b280cc77e46da90bf5db68045b2012a74",
    "s390x-unknown-linux-gnu": "df1762614062280a326ac988019ed1f8ceebeafa5fac95164a7201ff10e31d4b",
    "x86_64-apple-darwin": "bc107f1fb0228de7fa32413c89c1b305cea9cd256e94b01150cd054128145429",
    "x86_64-linux-android": "fc98a8c0dc910fcd0f462e55a1827203a5c416860113dd62d42b94e0297bea0b",
    "x86_64-pc-windows-gnu": "f6289656ce42e1099f3cbc6f10ef6321dfde54773faf599dd36fd3b1f07d9103",
    "x86_64-pc-windows-msvc": "38027d51d69a5d05493627a0634dbea52d6cd793c8f072d2373d3f4163eec7db",
    "x86_64-unknown-freebsd": "6c2fd1ace77dae186d34ad7b59d848d37d48f447cfc02c60c211e3503dc789cf",
    "x86_64-unknown-illumos": "4fb138d4630ff9892427dde0f6cc4498ad839f13f695b7d5982bc99a2ede7828",
    "x86_64-unknown-linux-gnu": "b1c8cb14e30889e7e2999e6b69e62d9e9b9ffc0f4df8180564d306d9680e6c55",
    "x86_64-unknown-linux-musl": "1552169aba2836777136ccff7a381e95c17233b5d8250cd5e10ae3cb971bfcfc",
    "x86_64-unknown-netbsd": "b3b81e3e737bc9465acfa5872c9c0afee7c6430bceaa52c038fbd9f3c327b51d",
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

    pyproject_toml = Path(__file__).parent.parent.parent.joinpath("pyproject.toml")
    project = tomllib.loads(pyproject_toml.read_text())["project"]
    metadata = [
        ("Metadata-Version", "2.4"),
        ("Name", name),
        ("Version", get_project_version()),
        ("Summary", project["description"]),
        ("Description-Content-Type", "text/markdown"),
        ("Project-URL", "Source Code, https://github.com/konstin/rustup-pypi"),
        # Captures both the Python code and rustup
        ("License-Expression", "MIT OR Apache-2.0"),
    ]
    metadata = make_message(
        metadata, Path(__file__).parent.parent.parent.joinpath("Readme.md").read_text()
    ).as_string()
    write_file(f"{dist_info_dir}/METADATA", metadata)

    proxy_names = project["scripts"]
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
