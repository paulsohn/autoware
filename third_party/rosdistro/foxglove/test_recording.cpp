// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <foxglove/channel.hpp>
#include <foxglove/context.hpp>
#include <foxglove/mcap.hpp>
#include <gtest/gtest.h>

#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <optional>
#include <string>
#include <vector>

TEST(FoxgloveSdk, RecordsRawMessagesThroughSharedCppWrapper)
{
  const char * temporary = std::getenv("TEST_TMPDIR");
  ASSERT_NE(temporary, nullptr);
  const std::string path = (std::filesystem::path(temporary) / "sdk.mcap").string();
  const auto context = foxglove::Context::create();
  foxglove::McapWriterOptions options;
  options.context = context;
  options.path = path;
  options.profile = "bazel-sdk-test";
  options.compression = foxglove::McapCompression::None;
  options.use_chunks = false;
  options.truncate = true;
  auto writer = foxglove::McapWriter::create(options);
  ASSERT_TRUE(writer.has_value());
  auto channel = foxglove::RawChannel::create("bazel/portability", "json", std::nullopt, context);
  ASSERT_TRUE(channel.has_value());
  EXPECT_EQ(channel->topic(), "bazel/portability");
  EXPECT_EQ(channel->messageEncoding(), "json");
  EXPECT_TRUE(channel->hasSinks());
  const std::vector<std::string> payloads = {"{\"value\":7}", "", "{\"value\":8}"};
  for (std::size_t index = 0; index < payloads.size(); ++index) {
    const auto & payload = payloads[index];
    EXPECT_EQ(channel->log(reinterpret_cast<const std::byte *>(payload.data()), payload.size(),
      100 + index), foxglove::FoxgloveError::Ok);
  }
  EXPECT_EQ(writer->flush(), foxglove::FoxgloveError::Ok);
  EXPECT_EQ(writer->close(), foxglove::FoxgloveError::Ok);
  channel->close();

  // Read the public MCAP record format independently of the SDK writer.
  std::ifstream stream(path, std::ios::binary);
  ASSERT_TRUE(stream.good());
  const std::vector<unsigned char> bytes(
    (std::istreambuf_iterator<char>(stream)), std::istreambuf_iterator<char>());
  const std::string magic = "\x89MCAP0\r\n";
  ASSERT_GE(bytes.size(), 2 * magic.size());
  EXPECT_EQ(std::string(bytes.begin(), bytes.begin() + 8), magic);
  EXPECT_EQ(std::string(bytes.end() - 8, bytes.end()), magic);
  auto integer = [&bytes](std::size_t offset, std::size_t count) {
    std::uint64_t value = 0;
    for (std::size_t index = 0; index < count; ++index) {
      value |= static_cast<std::uint64_t>(bytes.at(offset + index)) << (8 * index);
    }
    return value;
  };
  std::size_t messages = 0;
  std::uint64_t channel_id = 0;
  bool found_channel = false;
  for (std::size_t offset = 8; offset < bytes.size() - 8;) {
    ASSERT_LE(offset + 9, bytes.size() - 8);
    const auto opcode = bytes[offset];
    const auto length = integer(offset + 1, 8);
    offset += 9;
    ASSERT_LE(length, bytes.size() - 8 - offset);
    if (opcode == 4) {
      ASSERT_GE(length, 8);
      channel_id = integer(offset, 2);
      const auto topic_size = integer(offset + 4, 4);
      ASSERT_LE(topic_size, length - 8);
      EXPECT_EQ(std::string(bytes.begin() + offset + 8,
        bytes.begin() + offset + 8 + topic_size), "bazel/portability");
      found_channel = true;
    } else if (opcode == 5) {
      ASSERT_TRUE(found_channel);
      ASSERT_GE(length, 22);
      ASSERT_LT(messages, payloads.size());
      EXPECT_EQ(integer(offset, 2), channel_id);
      EXPECT_EQ(integer(offset + 6, 8), 100 + messages);
      EXPECT_EQ(std::string(bytes.begin() + offset + 22,
        bytes.begin() + offset + length), payloads[messages]);
      ++messages;
    }
    offset += length;
  }
  EXPECT_TRUE(found_channel);
  EXPECT_EQ(messages, payloads.size());
}
