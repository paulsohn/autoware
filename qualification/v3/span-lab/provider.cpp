#include "exchange.hpp"
#include <shmem_buffer/shmem_buffer_ipc_manager.hpp>
#ifdef EXPLICIT_PROVIDER
#include <shmem_buffer/shmem_buffer_api.hpp>
#endif

namespace sb = shmem_buffer;
struct Provider {
  struct Writer {
    std::shared_ptr<sb::ShmemBufferMemoryPool> pool = std::make_shared<sb::ShmemBufferMemoryPool>();
    sb::ShmemBufferBlock *held = nullptr;
    ~Writer() {
      if (held)
        pool->free(held);
    }
    void put(Packet &p) {
      // The prior descriptor was acknowledged after acquisition. An imported
      // reference protects it from reuse even if its final view outlives the ACK.
      if (held)
        pool->free(held);
      held = pool->allocate(p.size);
      auto name = pool->register_block_for_ipc(held);
      require(name.size() < sizeof p.path && !name.empty(), "broker");
      std::memcpy(p.path, name.data(), name.size());
      p.pid = getpid();
      p.generation = pool->assign_uid(held);
      p.index = held->block_id;
      p.extent = held->mapped_size;
      fill(static_cast<uint8_t *>(held->mapping) + sb::kShmemBufferPayloadOffset, p);
      pool->mark_published(held);
    }
  };
  struct Reader {
    std::shared_ptr<sb::ShmemBufferImportedBlock> block;
    Sample get(const Packet &p) {
      auto acquire = [&](uint64_t uid) {
        return sb::ShmemBufferHandleCache::import_block(p.path, p.pid, p.index, p.extent, p.size,
                                                        uid);
      };
      if (!p.i) {
        bool rejected = false;
        try {
          acquire(p.generation + 1);
        } catch (const std::runtime_error &e) {
          rejected = std::string(e.what()).find("stale") != std::string::npos;
        }
        require(rejected, "generation validation");
      }
      block = acquire(p.generation);
      block->acquire_reader();
      std::shared_ptr<const void> owner(block->payload(),
                                        [b = block](auto) { b->release_reader(); });
      require(block->control()->ipc_uid.load() == p.generation, "reused block");
      return {{block->payload(), p.size}, owner};
    }
#ifdef EXPLICIT_PROVIDER
    auto bind(rosidl::Buffer<uint8_t> &buffer, const Sample &sample, const Packet &p) {
      sb::ShmemBuffer raw(
          block->payload(), p.size, [lease = sample.owner](auto) {}, block->control(), block,
          p.index, p.extent, false, p.pid, p.path, p.generation);
      buffer = rosidl::Buffer<uint8_t>(
          std::make_unique<sb::ShmemBufferImpl<uint8_t>>(std::move(raw), p.size));
      return std::make_shared<sb::ReadHandle>(sb::from_input_buffer(buffer));
    }
#endif
  };
};
int main(int argc, char **argv) { return exchange<Provider>(argc, argv); }
