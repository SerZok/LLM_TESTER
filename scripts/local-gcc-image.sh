#!/usr/bin/env bash
# Compact offline alternative for Debian 13 amd64 with g++-14.
set -euo pipefail
cd /
tools=(usr/bin/{g++,as,ld,timeout,sleep,sh,cat} usr/libexec/gcc/x86_64-linux-gnu/14/{cc1plus,collect2,liblto_plugin.so})
mapfile -t libs < <(ldd "${tools[@]}" | awk '/=> \// {print substr($3,2)}' | sort -u)
tar -chf - "${tools[@]}" "${libs[@]}" usr/include usr/lib/gcc/x86_64-linux-gnu/14 \
 lib/x86_64-linux-gnu/libmvec.so.1 lib64/ld-linux-x86-64.so.2 usr/lib/x86_64-linux-gnu/{*crt*.o,libc_nonshared.a,libc.so,libm.so,libmvec.so.1,libgcc_s.so.1,libc.so.6,libm.so.6,libstdc++.so.6} |
 docker import - dcmf-local:gcc14
