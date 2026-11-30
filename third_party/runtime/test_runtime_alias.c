// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <dlfcn.h>
#include <stdio.h>

int main(int argc, char ** argv)
{
  if (argc != 3) return 1;
  for (int i = 1; i < argc; ++i) {
    void * library = dlopen(argv[i], RTLD_NOW | RTLD_LOCAL);
    if (!library) {
      fprintf(stderr, "%s: %s\n", argv[i], dlerror());
      return 2;
    }
    if (dlclose(library) != 0) return 3;
  }
  return 0;
}
