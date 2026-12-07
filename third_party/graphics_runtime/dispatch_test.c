// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <dlfcn.h>
#include <stdio.h>
#include <string.h>

int main(int argc, char ** argv)
{
  const int require_vendor = argc == 2 && strcmp(argv[1], "--require-vendor") == 0;
  if (argc != 1 && !require_vendor) {
    fprintf(stderr, "Usage: %s [--require-vendor]\n", argv[0]);
    return 1;
  }
  const char * libraries[] = {
    "libGLdispatch.so.0", "libGL.so.1", "libGLX.so.0", "libOpenGL.so.0", "libEGL.so.1"};
  void * handles[5];
  for (int i = 0; i < 5; ++i) {
    handles[i] = dlopen(libraries[i], RTLD_NOW | RTLD_LOCAL);
    if (!handles[i]) {
      fprintf(stderr, "%s: %s\n", libraries[i], dlerror());
      return 1;
    }
  }
  typedef const char * (*QueryString)(void *, int);
  QueryString query = (QueryString)dlsym(handles[4], "eglQueryString");
  int (*get_error)(void) = dlsym(handles[4], "eglGetError");
  const char * version = query ? query(NULL, 0x3054 /* EGL_VERSION */) : NULL;
  if (!version || !strstr(version, "libglvnd") || !get_error) {
    fprintf(stderr, "Real EGL dispatch did not report its version/API\n");
    return 1;
  }
  const char * extensions = query ? query(NULL, 0x3055 /* EGL_EXTENSIONS */) : NULL;
  if (
    !extensions ||
    (require_vendor ? !strstr(extensions, "EGL_EXT_client_extensions") : extensions[0] != '\0')) {
    fprintf(stderr, "Unexpected EGL client extensions for the selected vendor environment\n");
    return 1;
  }
  if (
    query(NULL, 0x3053 /* EGL_VENDOR */) != NULL || get_error() != 0x3008 /* EGL_BAD_DISPLAY */ ||
    get_error() != 0x3000 /* EGL_SUCCESS */) {
    fprintf(stderr, "EGL dispatch did not preserve and clear its error state\n");
    return 1;
  }
  printf("EGL dispatch version: %s\n", version);
  printf("EGL client extensions: %s\n", extensions);
  for (int i = 4; i >= 0; --i) {
    dlclose(handles[i]);
  }
  return 0;
}
