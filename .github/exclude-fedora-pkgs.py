#!/usr/bin/env python3
# Copyright (C) 2026 mumuxiao722 <zy349931@163.com>
# Licensed under the GPL-3.0-or-later. See LICENSE for details.
"""Add packages to excludepkgs= in every Fedora repo section.

Usage: exclude-fedora-pkgs.py ROOTFS_MOUNT PKG [PKG ...]

dnf5 on Fedora 41+ reads the distro repos from /usr/share/dnf5/repos.d;
older layouts keep them in /etc/yum.repos.d. Patch whichever exists, once:
editing both would leave a redundant copy behind.
"""

import glob
import os
import sys


def main() -> int:
    if len(sys.argv) < 3:
        print("usage: exclude-fedora-pkgs.py ROOTFS_MOUNT PKG [PKG ...]",
              file=sys.stderr)
        return 2
    root, wanted = sys.argv[1], sys.argv[2:]

    files = []
    for directory in ("usr/share/dnf5/repos.d", "etc/yum.repos.d"):
        found = sorted(glob.glob(os.path.join(root, directory, "fedora*.repo")))
        if found:
            files = found
            break
    if not files:
        print("error: no Fedora repo files under the rootfs", file=sys.stderr)
        return 1

    sections = 0
    for path in files:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines(keepends=True)

        out = []
        in_section = False
        has_exclude = False
        insert_at = 0
        file_sections = 0

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("["):
                if in_section and not has_exclude:
                    out.insert(insert_at, "excludepkgs=" + " ".join(wanted) + "\n")
                    file_sections += 1
                in_section = True
                has_exclude = False
                out.append(line)
                insert_at = len(out)
                continue
            if not in_section:
                out.append(line)
                continue
            key, sep, value = line.partition("=")
            if sep and key.strip().lower() == "excludepkgs":
                current = value.split()
                added = [pkg for pkg in wanted if pkg not in current]
                if added:
                    out.append("excludepkgs=" + " ".join(current + added) + "\n")
                    file_sections += 1
                else:
                    out.append(line)
                has_exclude = True
                continue
            out.append(line)

        if in_section and not has_exclude:
            out.insert(insert_at, "excludepkgs=" + " ".join(wanted) + "\n")
            file_sections += 1

        if file_sections:
            with open(path, "w", encoding="utf-8") as fh:
                fh.writelines(out)
            sections += file_sections

    print(f"✓ excludepkgs updated in {sections} repo section(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
