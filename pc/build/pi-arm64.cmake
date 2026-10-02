# CMake toolchain: build for the Pi with the PC's own aarch64 cross compiler,
# against the arm64 root that setup-buildenv.sh made (libraries, headers, Qt).
# Programs that run during the build (moc, qmlcachegen, protoc, ...) are the
# PC's own builds of the same versions, from setup-cross.sh.
#
# SPDX-License-Identifier: MIT

set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR aarch64)

if(NOT PI_ROOT)
  set(PI_ROOT "$ENV{PI_ROOT}")
endif()
if(NOT PI_ROOT)
  set(PI_ROOT /srv/pi-arm64)
endif()
# Try-compiles run in fresh projects that only see what is forwarded.
list(APPEND CMAKE_TRY_COMPILE_PLATFORM_VARIABLES PI_ROOT)

set(CMAKE_SYSROOT "${PI_ROOT}")
set(CMAKE_LIBRARY_ARCHITECTURE aarch64-linux-gnu)
set(CMAKE_C_COMPILER aarch64-linux-gnu-gcc)
set(CMAKE_CXX_COMPILER aarch64-linux-gnu-g++)

# Libraries, headers and CMake packages from the Pi root; programs from the PC.
set(CMAKE_FIND_ROOT_PATH "${PI_ROOT}")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)

set(ENV{PKG_CONFIG_SYSROOT_DIR} "${PI_ROOT}")
set(ENV{PKG_CONFIG_LIBDIR}
    "${PI_ROOT}/usr/lib/aarch64-linux-gnu/pkgconfig:${PI_ROOT}/usr/share/pkgconfig")
set(ENV{PKG_CONFIG_PATH} "")

# Qt's build-time tools come from the PC's Qt, which must be the same version.
set(QT_HOST_PATH /usr)
set(QT_HOST_PATH_CMAKE_DIR /usr/lib/x86_64-linux-gnu/cmake)
