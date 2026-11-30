// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <matplotlibcpp17/pyplot.h>
#include <pybind11/embed.h>

#include <vector>

int main(int argc, char ** argv)
{
  if (argc != 2) return 2;
  pybind11::scoped_interpreter interpreter{};
  auto plot = matplotlibcpp17::pyplot::import();
  plot.plot(pybind11::make_tuple(std::vector<double>{0, 1, 2}, std::vector<double>{0, 1, 4}));
  plot.savefig(pybind11::make_tuple(argv[1]));
  return 0;
}
