// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <gtest/gtest.h>

extern "C" int first_rdc_value(float * output);
extern "C" int second_rdc_value(float * output);

TEST(CudaRdc, DistinctSameNamedSourcesAndCrossTranslationUnitDeviceCall)
{
  float first = 0.F;
  float second = 0.F;
  ASSERT_EQ(first_rdc_value(&first), 0);
  ASSERT_EQ(second_rdc_value(&second), 0);
  EXPECT_FLOAT_EQ(first, 5.F);
  EXPECT_FLOAT_EQ(second, 9.F);
}
