// Evidence only. Observe the PSMX reader ingress before DDS hands data to the RMW.
#define _GNU_SOURCE
#include <dds/dds.h>
#include <dds/ddsc/dds_psmx.h>
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>

static void record(dds_entity_t reader, const dds_loaned_sample_t *sample)
{
    char topic[256] = "?";
    dds_get_name(dds_get_topic(reader), topic, sizeof(topic));
    const dds_psmx_metadata_t *m = sample->metadata;
    const char *state = m->sample_state == DDS_LOANED_SAMPLE_STATE_RAW_DATA ? "raw" :
        m->sample_state == DDS_LOANED_SAMPLE_STATE_SERIALIZED_DATA ? "serialized" : "other";
    fprintf(stderr, "PSMX %s %s %u\n", topic, state, m->sample_size);
}

dds_return_t dds_reader_store_loaned_sample(dds_entity_t reader, dds_loaned_sample_t *sample)
{
    __typeof__(&dds_reader_store_loaned_sample) next = dlsym(RTLD_NEXT, "dds_reader_store_loaned_sample");
    if (!next) abort();
    record(reader, sample);
    return next(reader, sample);
}

dds_return_t dds_reader_store_loaned_sample_wr_metadata(dds_entity_t reader,
    dds_loaned_sample_t *sample, int32_t strength, bool dispose, dds_duration_t lifespan)
{
    __typeof__(&dds_reader_store_loaned_sample_wr_metadata) next =
        dlsym(RTLD_NEXT, "dds_reader_store_loaned_sample_wr_metadata");
    if (!next) abort();
    record(reader, sample);
    return next(reader, sample, strength, dispose, lifespan);
}

// Log the DDS history policy before a writer attempts registration with RouDi.
dds_entity_t dds_create_writer(dds_entity_t parent, dds_entity_t topic,
    const dds_qos_t *qos, const dds_listener_t *listener)
{
    __typeof__(&dds_create_writer) next = dlsym(RTLD_NEXT, "dds_create_writer");
    if (!next) abort();
    char name[256] = "?";
    dds_get_name(topic, name, sizeof(name));
    int32_t depth = 0;
    dds_history_kind_t kind = DDS_HISTORY_KEEP_LAST;
    if (qos) dds_qget_durability_service(qos, NULL, &kind, &depth, NULL, NULL, NULL);
    fprintf(stderr, "WRITER %s kind=%d depth=%d\n", name, (int)kind, depth);
    return next(parent, topic, qos, listener);
}
