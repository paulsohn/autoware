// Diagnostic only. Capture the stack before libstdc++ unwinds the throwing thread.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <execinfo.h>
#include <stdio.h>
#include <unistd.h>

void _ZSt20__throw_length_errorPKc(const char * reason)
{
  void (*original)(const char *) = dlsym(RTLD_NEXT, "_ZSt20__throw_length_errorPKc");
  void * stack[64];
  int count = backtrace(stack, 64);
  dprintf(2, "length_error pid=%d reason=%s\n", getpid(), reason);
  backtrace_symbols_fd(stack, count, 2);
  original(reason);
}
