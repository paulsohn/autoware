// Reproduce cv_bridge's matching-encoding matFromImage path with writable
// local storage. Never draw into a real read-only transport mapping.
#include <rosidl_buffer/buffer.hpp>
#include <opencv2/imgproc.hpp>
#include <iostream>
#include <utility>

int main()
{
  using Bytes = std::vector<uint8_t>;
  for (bool clone : {false, true}) {
    auto owner = std::make_shared<Bytes>(8 * 8 * 3, 0);
    const rosidl::Buffer<uint8_t> source(
      std::make_unique<rosidl::BorrowedCpuBuffer<uint8_t>>(owner));
    const auto peer = source;
    const cv::Mat view(8, 8, CV_8UC3, const_cast<uchar *>(&source[0]), 24);
    cv::Mat image = clone ? view.clone() : view;
    cv::line(image, {0, 0}, {7, 7}, {0, 255, 0}, 2);
    std::cout << "clone=" << clone << " peer_green=" << int(peer[1]) << '\n';
    if (peer[1] != (clone ? 0 : 255) || image.data[1] != 255) return 1;
  }
}
