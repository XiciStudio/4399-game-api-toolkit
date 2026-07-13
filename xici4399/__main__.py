"""命令行入口。

Examples:
    # 把 Base64 字符串从 stdin 喂入，输出 JSON 解码结果
    echo "eNpj48w..." | python -m xici4399 decode

    # 把 JSON 文件编码为 Base64 + zlib + AMF3
    python -m xici4399 encode save.json

    # 不带 zlib 的纯 AMF3 二进制（输出 Base64 以便传输）
    python -m xici4399 encode --raw save.json

    # 显示版本
    python -m xici4399 version
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
from typing import NoReturn

from ._version import __version__
from .codec import (
    amf_decode,
    amf_encode,
    decode_save_blob,
    encode_save_blob,
)


def _cmd_decode(args: argparse.Namespace) -> int:
    """默认走 4399 完整路径（Base64 → zlib → AMF3 → JSON）。"""
    payload = _read_input(args.input)
    if args.raw:
        obj = amf_decode(payload)
    else:
        obj = decode_save_blob(payload)
    json.dump(obj, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


def _cmd_encode(args: argparse.Namespace) -> int:
    """默认走 4399 完整路径（JSON → AMF3 → zlib → Base64）。"""
    raw = _read_input(args.input)
    obj = json.loads(raw)
    if args.raw:
        encoded = amf_encode(obj)
        # AMF3 字节是二进制，必须 Base64 后才能在终端里打印
        sys.stdout.write(base64.b64encode(encoded).decode("ascii") + "\n")
    else:
        sys.stdout.write(encode_save_blob(obj) + "\n")
    return 0


def _cmd_version(_: argparse.Namespace) -> int:
    print(f"xici4399 {__version__}")
    return 0


def _read_input(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="xici4399",
        description="4399 平台 AMF3 / Base64 编解码 CLI",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_dec = sub.add_parser("decode", help="把 Base64 字符串解码为 JSON")
    p_dec.add_argument("input", nargs="?", default="-", help="输入文件路径（默认 stdin）")
    p_dec.add_argument(
        "--raw", action="store_true",
        help="不带 zlib 的纯 AMF3 Base64 字符串（输入也是不带 zlib 的）",
    )
    p_dec.set_defaults(func=_cmd_decode)

    p_enc = sub.add_parser("encode", help="把 JSON 编码为 Base64 + (zlib) + AMF3")
    p_enc.add_argument("input", nargs="?", default="-", help="输入文件路径（默认 stdin）")
    p_enc.add_argument(
        "--raw", action="store_true",
        help="不带 zlib 的纯 AMF3 编码（输出仍是 Base64 字符串）",
    )
    p_enc.set_defaults(func=_cmd_encode)

    p_ver = sub.add_parser("version", help="显示版本号")
    p_ver.set_defaults(func=_cmd_version)

    return parser


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()
    return args.func(args)


def cli_entry() -> NoReturn:
    """Console-script entry point (for ``pyproject.toml``)."""
    sys.exit(main())


if __name__ == "__main__":
    cli_entry()
