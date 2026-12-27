#include <iox2/iceoryx2.hpp>

#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string>

namespace ix = iox2;

int main(int argc, char ** argv)
{
  if (argc != 2) return 1;
  auto node = ix::NodeBuilder().create<ix::ServiceType::Ipc>().value();
  if (std::string(argv[1]) == "node") {
    // Pause before opening any service to isolate default node-creation cleanup.
    std::cout << "ready" << std::endl;
    std::string ignored;
    std::cin >> ignored;
    return 0;
  }
  auto service = node.service_builder(ix::ServiceName::create("loans/recovery").value())
    .publish_subscribe<uint64_t>()
    .max_publishers(1).max_subscribers(1).history_size(0)
    .subscriber_max_borrowed_samples(2).subscriber_max_buffer_size(1)
    .open_or_create().value();

  std::string command;
  if (std::string(argv[1]) == "writer") {
    auto writer = service.publisher_builder().max_loaned_samples(1).create().value();
    std::cout << "ready" << std::endl;
    while (std::cin >> command) {
      if (command == "send") {
        uint64_t value;
        std::cin >> value;
        std::cout << "sent " << writer.send_copy(value).value() << std::endl;
      } else if (command == "count") {
        std::cout << "count " << service.dynamic_config().number_of_subscribers() << std::endl;
      } else if (command == "clean") {
        auto report = node.try_cleanup_dead_nodes();
        std::cout << "clean " << report.cleanups << " " << report.failed_cleanups << std::endl;
      } else if (command == "refresh") {
        writer.update_connections().value();
        std::cout << "refreshed" << std::endl;
      } else if (command == "exit") {
        std::_Exit(42);  // Deliberately skip the node and port destructors.
      } else return 2;
    }
  } else {
    auto reader = service.subscriber_builder().create().value();
    std::cout << "ready" << std::endl;
    while (std::cin >> command) {
      if (command == "exit") std::_Exit(42);
      if (command != "take") return 3;
      auto sample = reader.receive().value();
      if (!sample.has_value()) return 4;
      std::cout << "held " << sample->payload() << std::endl;
      if (!(std::cin >> command)) return 5;
      if (command == "exit") std::_Exit(42);
      if (command == "overlap") {
        // Force a connection update while the old publisher's sample is still live.
        auto next = reader.receive().value();
        if (!next.has_value()) return 6;
        std::cout << "both " << sample->payload() << " " << next->payload() << std::endl;
        if (!(std::cin >> command) || command != "release-old") return 7;
        sample.reset();
        std::cout << "retained " << next->payload() << std::endl;
        if (!(std::cin >> command) || command != "check") return 8;
        std::cout << "checked " << next->payload() << std::endl;
        continue;
      }
      if (command != "release") return 9;
      const auto value = sample->payload();
      sample.reset();
      std::cout << "released " << value << std::endl;
    }
  }
}
