#include "exchange.hpp"
#include <zenoh.h>
#include <condition_variable>
#include <mutex>

bool fallback;
#define check(call)                                                                                \
  do {                                                                                             \
    int rc = (call);                                                                               \
    if (rc != 0) {                                                                                 \
      std::cerr << #call << " result " << rc << std::endl;                                         \
      throw std::runtime_error("Zenoh API");                                                       \
    }                                                                                              \
  } while (false)
struct Peer {
  z_owned_session_t session;
  z_view_keyexpr_t key;
  Peer(bool listen) {
    z_owned_config_t cfg;
    check(z_config_default(&cfg));
    auto put = [&](const char *key, const char *value) {
      if (zc_config_insert_json5(z_loan_mut(cfg), key, value))
        throw std::runtime_error(key);
    };
    put("mode", "'peer'");
    put("scouting/multicast/enabled", "false");
    put("listen/endpoints", listen ? "['tcp/127.0.0.1:17727']" : "[]");
    if (!listen)
      put("connect/endpoints", "['tcp/127.0.0.1:17727']");
    put("transport/shared_memory/enabled", fallback ? "false" : "true");
    check(z_open(&session, z_move(cfg), nullptr));
    check(z_view_keyexpr_from_str(&key, "p5/data"));
  }
  ~Peer() { z_drop(z_move(session)); }
};
struct Publisher : Peer {
  z_owned_publisher_t pub;
  z_owned_shm_provider_t pool;
  Publisher() : Peer(false) {
    check(z_posix_shm_provider_new(&pool, 32 * 1024 * 1024));
    check(z_declare_publisher(z_loan(session), &pub, z_loan(key), nullptr));
    z_matching_status_t status{};
    do {
      usleep(10000);
      check(z_publisher_get_matching_status(z_loan(pub), &status));
    } while (!status.matching);
    usleep(300000);
  }
  ~Publisher() {
    z_drop(z_move(pub));
    z_drop(z_move(pool));
  }
};
struct Owned {
  z_owned_bytes_t data;
  explicit Owned(const z_loaned_bytes_t *bytes) { z_bytes_clone(&data, bytes); }
  ~Owned() { z_drop(z_move(data)); }
};
struct Provider {
  struct Writer {
    std::unique_ptr<Publisher> writer;
    void put(Packet &p) {
      if (!writer)
        writer = std::make_unique<Publisher>();
      z_buf_layout_alloc_result_t buf;
      z_shm_provider_alloc_gc(&buf, z_loan(writer->pool), p.size);
      require(buf.status == ZC_BUF_LAYOUT_ALLOC_STATUS_OK, "SHM capacity");
      fill(z_shm_mut_data_mut(z_loan_mut(buf.buf)), p);
      if (fallback)
        p.id = {};
      z_owned_bytes_t bytes;
      check(z_bytes_from_shm_mut(&bytes, z_move(buf.buf)));
      check(z_publisher_put(z_loan(writer->pub), z_move(bytes), nullptr));
    }
  };
  struct Reader : Peer {
    std::mutex lock;
    std::condition_variable ready;
    std::shared_ptr<Owned> item;
    z_owned_subscriber_t sub;
    static void receive(z_loaned_sample_t *sample, void *self) {
      auto &r = *static_cast<Reader *>(self);
      std::lock_guard hold(r.lock);
      require(!r.item, "duplicate");
      r.item = std::make_shared<Owned>(z_sample_payload(sample));
      r.ready.notify_one();
    }
    Reader() : Peer(true) {
      z_owned_closure_sample_t closure;
      z_closure(&closure, receive, nullptr, this);
      check(z_declare_subscriber(z_loan(session), &sub, z_loan(key), z_move(closure), nullptr));
    }
    ~Reader() { z_drop(z_move(sub)); }
    Sample get(const Packet &p) {
      std::unique_lock hold(lock);
      ready.wait(hold, [&] { return !!item; });
      auto owner = std::move(item);
      hold.unlock();
      const z_loaned_shm_t *shm = nullptr;
      auto bytes = z_loan(owner->data);
      bool shared = z_bytes_as_loaned_shm(bytes, &shm) == 0 && shm;
      require(shared != fallback, "Zenoh delivery path");
      if (shared) {
        require(z_shm_len(shm) == p.size, "SHM length");
        return {{z_shm_data(shm), p.size}, owner};
      }
      auto copy = std::make_shared<std::vector<uint8_t>>(p.size);
      auto reader = z_bytes_get_reader(bytes);
      require(z_bytes_len(bytes) == p.size &&
                  z_bytes_reader_read(&reader, copy->data(), p.size) == p.size,
              "fallback");
      return {*copy, copy};
    }
  };
};
int main(int argc, char **argv) {
  fallback = std::getenv("NO_SHM") != nullptr;
  return exchange<Provider>(argc, argv);
}
