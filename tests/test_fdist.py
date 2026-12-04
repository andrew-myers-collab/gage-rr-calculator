import unittest

from grr import fdist


class FdistTests(unittest.TestCase):
    def test_known_value(self):
        self.assertAlmostEqual(fdist.sf(4.0, 2, 10), 1.8 ** -5, delta=1e-6)
        self.assertAlmostEqual(fdist.sf(4.0, 2, 10), 0.052922, delta=1e-6)

    def test_zero(self):
        self.assertEqual(fdist.sf(0.0, 3, 7), 1.0)

    def test_large_f_near_zero(self):
        self.assertLess(fdist.sf(1000.0, 4, 20), 1e-10)

    def test_closed_form_df2_equals_2(self):
        for df1, f in ((2, 2.0), (4, 1.5), (6, 7.0)):
            exact = 1 - (df1 * f / (2 + df1 * f)) ** (df1 / 2)
            self.assertAlmostEqual(fdist.sf(f, df1, 2), exact, delta=1e-9)
        self.assertAlmostEqual(fdist.sf(2.0, 2, 2), 1 / 3, delta=1e-9)

    def test_monotone(self):
        values = [fdist.sf(f / 4, 3, 12) for f in range(0, 80)]
        self.assertTrue(all(a >= b for a, b in zip(values, values[1:])))


if __name__ == "__main__":
    unittest.main()
