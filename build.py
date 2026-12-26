# -*- coding: utf-8 -*-
"""从仓库源码生成 WorkBuddy 可导入的 photo-fix.zip。

兼容两种布局：
1) 标准结构：photo-fix/SKILL.md、photo-fix/scripts/photo_cleanup.py、photo-fix/references/presets.md
2) 根目录散放：SKILL.md、photo_cleanup.py、presets.md（GitHub 网页逐文件上传时的常见结果）

输出统一为顶层 photo-fix/ 目录的 zip，条目顺序与官方打包一致。
"""
import hashlib
import os
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "photo-fix.zip")

ENTRIES = [
    ("photo-fix/SKILL.md", ["photo-fix/SKILL.md", "SKILL.md"]),
    ("photo-fix/references/presets.md", ["photo-fix/references/presets.md", "references/presets.md", "presets.md"]),
    ("photo-fix/scripts/photo_cleanup.py", ["photo-fix/scripts/photo_cleanup.py", "scripts/photo_cleanup.py", "photo_cleanup.py"]),
]


def locate(candidates):
    for rel in candidates:
        full = os.path.join(ROOT, *rel.split("/"))
        if os.path.isfile(full):
            return full
    return None


def main():
    payload = []
    for arc, candidates in ENTRIES:
        src = locate(candidates)
        if src is None:
            raise SystemExit("缺少源文件: " + " 或 ".join(candidates))
        with open(src, "rb") as f:
            payload.append((arc, f.read()))

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for arc, data in payload:
            z.writestr(arc, data)

    print("已生成:", OUT, "|", round(os.path.getsize(OUT) / 1024, 1), "KB")
    for arc, data in payload:
        print(" ", arc, "|", len(data), "bytes | sha256:", hashlib.sha256(data).hexdigest()[:16])

    with zipfile.ZipFile(OUT) as z:
        names = z.namelist()
    expect = [arc for arc, _ in payload]
    print("结构自检:", "通过" if names == expect else "异常 " + str(names))


if __name__ == "__main__":
    main()
