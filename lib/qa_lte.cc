/*
 * Copyright 2012 Free Software Foundation, Inc.
 *
 * This file is part of GNU Radio
 *
 * GNU Radio is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 3, or (at your option)
 * any later version.
 *
 * GNU Radio is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with GNU Radio; see the file COPYING.  If not, write to
 * the Free Software Foundation, Inc., 51 Franklin Street,
 * Boston, MA 02110-1301, USA.
 */

/*
 * This class gathers together all the test cases for the gr-filter
 * directory into a single test suite.  As you create new test cases,
 * add them here.
 */

#include "qa_lte.h"
#include <cppunit/TestAssert.h>
#include <cppunit/TestCaller.h>
#include <cppunit/TestFixture.h>
#include <lte/correlator.h>
#include <lte/pss.h>
#include <cmath>

namespace {
class qa_lte_helpers : public CppUnit::TestFixture
{
public:
  void test_pss()
  {
    for(int cell_id = 0; cell_id < 3; ++cell_id) {
      gr_complex sequence[62], time[128], conjugate[128];
      gr::lte::pss::zc(sequence, cell_id);
      gr::lte::pss::gen_pss_t(time, cell_id, 128);
      gr::lte::pss::gen_conj_pss_t(conjugate, cell_id, 128);
      for(int i = 0; i < 62; ++i)
        CPPUNIT_ASSERT_DOUBLES_EQUAL(1.0, std::abs(sequence[i]), 1e-5);
      for(int i = 0; i < 128; ++i)
        CPPUNIT_ASSERT(std::abs(conjugate[i] - std::conj(time[i])) < 1e-5);
    }
  }

  void test_correlator()
  {
    gr_complex first[64] = {}, second[64] = {}, output[64] = {};
    first[0] = second[0] = gr_complex(1, 0);
    gr::lte::correlator correlator(first, second, output, 64);
    correlator.execute();
    int position;
    float maximum;
    correlator.get_maximum(position, maximum);
    CPPUNIT_ASSERT_EQUAL(63, position);
    CPPUNIT_ASSERT_DOUBLES_EQUAL(64.0, maximum, 1e-5);
    for(int i = 0; i < 64; ++i)
      CPPUNIT_ASSERT(std::abs(output[i] - gr_complex(i == 63 ? 64 : 0, 0)) < 1e-5);
  }
};
}

CppUnit::TestSuite *
qa_lte::suite()
{
  CppUnit::TestSuite *s = new CppUnit::TestSuite("lte");
  s->addTest(new CppUnit::TestCaller<qa_lte_helpers>(
      "pss", &qa_lte_helpers::test_pss));
  s->addTest(new CppUnit::TestCaller<qa_lte_helpers>(
      "correlator", &qa_lte_helpers::test_correlator));

  return s;
}
