#include <nebula_velodyne_decoders/decoders/vlp16_decoder.hpp>
#include <nebula_velodyne_decoders/decoders/vlp32_decoder.hpp>
#include <nebula_velodyne_decoders/decoders/vls128_decoder.hpp>
#include <cstring>
#include <iostream>
#include <new>
#include <stdexcept>

using namespace nebula::drivers;

template<class T>
int probe(const char * name, int pattern)
{
  auto config = std::make_shared<VelodyneSensorConfiguration>();
  config->scan_phase = 0;
  config->return_mode = ReturnMode::DUAL;
  auto calibration = std::make_shared<VelodyneCalibrationConfiguration>();
  alignas(T) unsigned char storage[sizeof(T)];
  std::memset(storage, pattern, sizeof storage);
  auto * decoder = new (storage) T(config, calibration);
  std::cout << name << " fill=" << pattern << " " << std::flush;
  int failure = 0;
  try {
    decoder->reset_pointcloud(1.0);
    decoder->reset_pointcloud(1.1);
    std::cout << "OK\n";
  } catch (const std::length_error & ex) {
    std::cout << "length_error " << ex.what() << "\n";
    failure = 1;
  }
  decoder->~T();
  return failure;
}

int main()
{
  int failures = 0;
  for (int pattern : {0, 255, 165}) {
    failures += probe<vls128::Vls128Decoder>("VLS128", pattern);
    failures += probe<vlp16::Vlp16Decoder>("VLP16", pattern);
    failures += probe<vlp32::Vlp32Decoder>("VLP32", pattern);
  }
  return failures;
}
