// Test only. Let a real server heartbeat advance while the calling thread checks its lease.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <sys/stat.h>
#include <unistd.h>

static _Thread_local int armed;
void arm_lease_probe(void) { armed = 1; }
int probe_status(void) { return armed; }

int fstat(int fd, struct stat *st)
{
  int (*next)(int, struct stat *) = dlsym(RTLD_NEXT, "fstat");
  int rc = next(fd, st);
  if (!rc && armed == 1 && S_ISREG(st->st_mode)) {
    char kind;
    if (pread(fd, &kind, 1, 0) == 1 && kind == 'V') {
      struct timespec before = st->st_mtim;
      armed = 2;
      for (int i = 0; i < 150; ++i) {
        usleep(1000);
        rc = next(fd, st);
        if (rc) break;
        if (st->st_mtim.tv_sec != before.tv_sec || st->st_mtim.tv_nsec != before.tv_nsec) {
          armed = 3;
          break;
        }
      }
    }
  }
  return rc;
}
