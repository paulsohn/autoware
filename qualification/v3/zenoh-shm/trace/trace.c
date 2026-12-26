// Diagnostic runs only. Observe the actual Zenoh bytes before put and at receive.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <zenoh.h>

static void record(const char *role, const z_loaned_keyexpr_t *key,
                   const z_loaned_bytes_t *bytes)
{
    const z_loaned_shm_t *shm = NULL;
    const int backed = z_bytes_as_loaned_shm(bytes, &shm) == Z_OK;
    z_view_string_t view;
    z_keyexpr_as_view_string(key, &view);
    const z_loaned_string_t *name = z_view_string_loan(&view);
    fprintf(stderr, "PROOF %s %zu %d %zu %.*s\n", role, z_bytes_len(bytes),
            backed, backed ? z_shm_len(shm) : 0,
            (int)z_string_len(name), z_string_data(name));
}

const z_loaned_bytes_t *z_sample_payload(const z_loaned_sample_t *sample)
{
    __typeof__(&z_sample_payload) next = dlsym(RTLD_NEXT, "z_sample_payload");
    if (!next) abort();
    const z_loaned_bytes_t *bytes = next(sample);
    record("receive", z_sample_keyexpr(sample), bytes);
    return bytes;
}

z_result_t ze_advanced_publisher_put(const ze_loaned_advanced_publisher_t *pub,
                                   z_moved_bytes_t *payload,
                                   ze_advanced_publisher_put_options_t *opts)
{
    __typeof__(&ze_advanced_publisher_put) next = dlsym(RTLD_NEXT, "ze_advanced_publisher_put");
    if (!next) abort();
    record("publish", ze_advanced_publisher_keyexpr(pub), z_bytes_loan(&payload->_this));
    return next(pub, payload, opts);
}
