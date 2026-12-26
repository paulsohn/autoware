#include "exchange.hpp"
#include "iox2/iceoryx2.hpp"
namespace ix = iox2;
using Slice = ix::bb::Slice<uint8_t>;
struct Node {
  ix::Node<ix::ServiceType::Ipc> node = ix::NodeBuilder().create<ix::ServiceType::Ipc>().value();
  auto create_service() {
    return node.service_builder(ix::ServiceName::create("p5/bytes").value())
        .publish_subscribe<Slice>()
        .subscriber_max_borrowed_samples(4)
        .open_or_create()
        .value();
  }
};
struct Provider {
  struct Writer : Node {
    decltype(std::declval<Node>().create_service()) service = create_service();
    std::remove_cvref_t<decltype(service.publisher_builder().create().value())> publisher =
        service.publisher_builder().initial_max_slice_len(4194304).create().value();
    void put(Packet &p) {
      auto sample = publisher.loan_slice_uninit(p.size).value();
      fill(&sample.payload_mut()[0], p);
      require(ix::send(ix::assume_init(std::move(sample))).value() == 1, "iceoryx2 recipients");
    }
  };
  struct Reader : Node {
    decltype(std::declval<Node>().create_service()) service = create_service();
    std::remove_cvref_t<decltype(service.subscriber_builder().create().value())> subscriber =
        service.subscriber_builder().create().value();
    Sample get(const Packet &p) {
      auto sample = subscriber.receive().value();
      require(sample.has_value(), "no slice");
      auto owner = std::make_shared<std::remove_cvref_t<decltype(*sample)>>(std::move(*sample));
      auto slice = owner->payload();
      require(slice.number_of_bytes() == p.size, "slice length");
      return {{&slice[0], p.size}, owner};
    }
  };
};
int main(int argc, char **argv) { return exchange<Provider>(argc, argv); }
