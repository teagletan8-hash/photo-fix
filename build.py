# -*- coding: utf-8 -*-
"""把仓库里的 photo-fix/ 目录打包成 WorkBuddy 可导入的 photo-fix.zip。"""
import os
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "photo-fix")
OUT = os.path.join(ROOT, "photo-fix.zip")


def main():
    if not os.path.isdir(SRC):
        raise SystemExit("找不到 photo-fix/ 目录")
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for dirpath, _, files in os.walk(SRC):
            for fn in sorted(files):
                full = os.path.join(dirpath, fn)
                arc = os.path.relpath(full, ROOT).replace("\\", "/")
                z.write(full, arc)
    print("已生成:", OUT, "|", round(os.path.getsize(OUT) / 1024, 1), "KB")
    with zipfile.ZipFile(OUT) as z:
        for name in z.namelist():
            print(" ", name)


if __name__ == "__main__":
    main()
