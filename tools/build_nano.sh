#!/bin/bash
# nano with Cyrillic (UTF-8) for the recovery terminal. The ncurses in the TWRP tree is
# built without wide characters, so nano is linked here, statically, with its own ncursesw.
# usage: build_nano.sh <nano sources> <ncurses sources> <output file>
# needs: pip install ziglang==0.17.1, a host compiler, tic and the bg1.25 terminfo entry
set -e
me=$(realpath "$0")
nano=$(cd "$1" && pwd)
ncurses=$(cd "$2" && pwd)
out=$(realpath -m "$3")
work=$(mktemp -d)
cc="python3 -m ziglang cc -target arm-linux-musleabihf"

cp -a "$ncurses/." "$work/ncurses"
cd "$work/ncurses"
# the terminal of the recovery is compiled in, no terminfo files are needed
CC="$cc" AR="python3 -m ziglang ar" RANLIB="python3 -m ziglang ranlib" BUILD_CC=gcc ./configure \
    --host=arm-linux-musleabihf --build="$(./config.guess)" --enable-widec --without-shared \
    --without-debug --without-ada --without-cxx --without-cxx-binding --without-manpages \
    --without-progs --without-tests --without-tack --disable-stripping --disable-home-terminfo \
    --with-fallbacks=bg1.25 >"$work/configure.log" 2>&1 || { tail -30 "$work/configure.log"; exit 1; }
make -j"$(nproc)" libs >"$work/ncurses.log" 2>&1 || { grep -m20 -i 'error' "$work/ncurses.log"; exit 1; }

# config.h of the tree is meant for Android; musl has the same calls
srcs=$(sed -n 's/^\s*\(src\/[a-z]*\.c\).*/\1/p' "$nano/Android.mk")
cd "$nano"
here=$(cd "$(dirname "$me")" && pwd)
$cc -static -Os -s -include "$here/nano_compat.h" -I. -I"$work/ncurses/include" -D_GNU_SOURCE -DHAVE_CONFIG_H -DLOCALEDIR=\"/data/locale\" \
    -DSYSCONFDIR=\"/system/etc/nano\" -w $srcs "$work/ncurses/lib/libncursesw.a" -o "$out"
