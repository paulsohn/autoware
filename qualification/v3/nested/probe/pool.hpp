#pragma once

#include <cstdio>
#include <fstream>
#include <stdexcept>
#include <cstdint>

inline void require(bool check, const char * reason)
{
  if (!check)
    throw std::runtime_error(reason);
}

// Use only the Agnocast mapping that contains this process's loan.
// No receiver reads a payload outside the mapping, even to compare values.
struct Pool
{
  uintptr_t start, end;
  // Check the address against a private mapping before opening the loan.
  static void require_private(const void * data)
  {
    std::ifstream maps("/proc/self/maps");
    std::string line;
    auto address = reinterpret_cast<uintptr_t>(data);
    while (std::getline(maps, line))
    {
      unsigned long begin, end;
      char perm[5]{};
      if (std::sscanf(line.c_str(), "%lx-%lx %4s", &begin, &end, perm) == 3 && address >= begin &&
          address < end)
      {
        require(perm[3] == 'p', "source mapping must be private");
        return;
      }
    }
    throw std::runtime_error("missing source storage");
  }

  static Pool locate(const void * root, bool writer)
  {
    std::ifstream maps("/proc/self/maps");
    std::string line;
    const auto address = reinterpret_cast<uintptr_t>(root);
    while (std::getline(maps, line))
    {
      if (line.find("/dev/shm/agnocast@") == std::string::npos)
        continue;
      unsigned long begin, end;
      char perm[5]{};
      if (std::sscanf(line.c_str(), "%lx-%lx %4s", &begin, &end, perm) != 3)
        continue;
      if (address >= begin && address < end)
      {
        require(perm[0] == 'r' && perm[3] == 's' && (perm[1] == 'w') == writer, "mapping mode");
        return {begin, end};
      }
    }
    throw std::runtime_error("loan root outside expected mapping");
  }
};

template <class M> auto & outer(M & m)
{
  if constexpr (requires { m.poses; })
    return m.poses;
  else if constexpr (requires { m.points; })
    return m.points;
  else
    return m.objects;
}
