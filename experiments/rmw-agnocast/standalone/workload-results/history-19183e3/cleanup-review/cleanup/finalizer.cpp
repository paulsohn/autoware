extern "C" void (*original)(void *);
extern "C" int * count;
void (*original)(void *);
int * count;
extern "C" void finish(void * data) {
  original(data);
  __atomic_fetch_add(count, 1, __ATOMIC_SEQ_CST);
}
