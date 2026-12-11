#!/bin/bash
# Copyright (C) 2026 mumuxiao722 <zy349931@163.com>
# Licensed under the GPL-3.0-or-later. See LICENSE for details.
#
# Every device package except xiaomi-sheng-keyboard-backlight comes from
# GhfunNiHe/sheng-fedora-packages.  The backlight helper is not packaged
# there, so it is the only RPM still built here.
set -e

FEDORA_VERSION="${1:-44}"

echo "=== Building RPMs in Fedora ${FEDORA_VERSION} ==="

# Install build dependencies
dnf install -y rpm-build gcc gcc-c++ make pkg-config git glib2-devel systemd-rpm-macros

# Set up rpmbuild directory in workspace
mkdir -p /workspace/rpmbuild/{BUILD,RPMS,SOURCES,SPECS,SRPMS}

# Clone source repo to /tmp
cd /tmp
git clone --depth 1 https://github.com/slhssb/xiaomi-sheng-keyboard-backlight.git
echo "✓ Source repo cloned"

# Create source tarball
mv xiaomi-sheng-keyboard-backlight xiaomi-sheng-keyboard-backlight-1.0
tar -czf /workspace/rpmbuild/SOURCES/xiaomi-sheng-keyboard-backlight-1.0.tar.gz \
  xiaomi-sheng-keyboard-backlight-1.0/
echo "✓ Source tarball created"

# Build RPM
cd /workspace
export RPM_TOPDIR=/workspace/rpmbuild
cp /workspace/*.patch /workspace/rpmbuild/SOURCES/ 2>/dev/null || true

echo "=== Building xiaomi-sheng-keyboard-backlight ==="
rpmbuild --define "_topdir $RPM_TOPDIR" -ba xiaomi-sheng-keyboard-backlight.spec

echo "✓ RPM build complete"
ls -la /workspace/rpmbuild/RPMS/
