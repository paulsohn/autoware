#pragma once
#include <rclcpp/serialized_message.hpp>
#include <rclcpp/serialization.hpp>

// Pressure test only. A provider unable to reserve another slot must either
// report an error or send a complete serialized message, never a stale handle.
template <class Message> void serialized_fallback(Pool &pool) {
  unsigned index;
  for (int i = 0; i < 3; i++)
    require(pool.reserve(index, 1), "reserve");
  int ends[2];
  require(!socketpair(AF_UNIX, SOCK_SEQPACKET, 0, ends), "control");
  pid_t writer = fork();
  require(writer >= 0, "fork");
  if (!writer) {
    close(ends[0]);
    if (pool.reserve(index, 1))
      _exit(2);
    Message msg;
    auto storage = std::make_shared<std::vector<uint8_t>>(65536, 42);
    msg.data = decltype(msg.data)::borrow_cpu(*storage, storage);
    msg.header.frame_id = "pressure";
    msg.height = 1;
    msg.width = storage->size();
    rclcpp::Serialization<Message> codec;
    rclcpp::SerializedMessage wire;
    // The available Cyclone serializer requires owned CPU storage. The
    // patched type support for Pilot 5 alone is insufficient here.
    msg.data.make_owned();
    codec.serialize_message(&msg, &wire);
    auto &raw = wire.get_rcl_serialized_message();
    require(!msg.data.is_borrowed() && wire.size() > storage->size(), "source codec");
    require(send(ends[1], raw.buffer, wire.size(), MSG_NOSIGNAL) == ssize_t(wire.size()),
            "cdr send");
    _exit(0);
  }
  close(ends[1]);
  int status;
  require(waitpid(writer, &status, 0) == writer, "waitpid");
  if (status)
    std::cerr << "writer status " << status << std::endl;
  require(status == 0, "fallback writer");
  rclcpp::SerializedMessage wire(131072);
  auto &raw = wire.get_rcl_serialized_message();
  auto count = recv(ends[0], raw.buffer, raw.buffer_capacity, 0);
  require(count > 65536, "wire");
  raw.buffer_length = count;
  Message result;
  rclcpp::Serialization<Message> codec;
  codec.deserialize_message(&wire, &result);
  require(result.header.frame_id == "pressure" && result.width == 65536 &&
              result.data.size() == 65536 && !result.data.is_borrowed(),
          "fallback metadata");
  verify(result.data.read_view(), 42);
  close(ends[0]);
  for (auto &s : pool.slots)
    require(s.refs.exchange(0) == 1, "reservation changed");
}
