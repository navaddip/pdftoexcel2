"""Unit tests for ImagePreprocessor."""

import unittest
import numpy as np
from PIL import Image
from src.image_preprocessor import ImagePreprocessor


class TestImagePreprocessor(unittest.TestCase):

    def setUp(self):
        self.preprocessor = ImagePreprocessor(upscale_factor=3)

    def test_upscale(self):
        img = Image.new("RGB", (100, 50), color="white")
        upscaled = self.preprocessor.upscale(img, factor=3)
        self.assertEqual(upscaled.width, 300)
        self.assertEqual(upscaled.height, 150)

    def test_preprocess_profile_standard(self):
        img = Image.new("RGB", (100, 100), color="gray")
        res = self.preprocessor.preprocess_profile_standard(img)
        self.assertIsInstance(res, Image.Image)
        self.assertEqual(res.size, (300, 300))

    def test_preprocess_profile_adaptive_thresh(self):
        img = Image.new("RGB", (100, 100), color="white")
        res = self.preprocessor.preprocess_profile_adaptive_thresh(img)
        self.assertIsInstance(res, Image.Image)
        self.assertEqual(res.size, (300, 300))

    def test_preprocess_profile_otsu(self):
        img = Image.new("RGB", (100, 100), color="white")
        res = self.preprocessor.preprocess_profile_otsu(img)
        self.assertIsInstance(res, Image.Image)
        self.assertEqual(res.size, (300, 300))


if __name__ == "__main__":
    unittest.main()
