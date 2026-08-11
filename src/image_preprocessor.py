"""Image Preprocessor: Multi-profile preprocessing pipeline for low-resolution (~115 DPI) cards."""

from typing import Dict, Optional, Tuple, Union
import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
from src.config import CLAHE_CLIP_LIMIT, CLAHE_GRID_SIZE, UPSCALE_FACTOR


class ImagePreprocessor:
    """Provides multiple preprocessing profiles for low-resolution electoral card crops."""

    def __init__(self, upscale_factor: int = UPSCALE_FACTOR):
        self.upscale_factor = upscale_factor
        self.clahe = cv2.createCLAHE(
            clipLimit=CLAHE_CLIP_LIMIT,
            tileGridSize=CLAHE_GRID_SIZE
        )

    def upscale(self, image: Image.Image, factor: Optional[int] = None) -> Image.Image:
        """Upscale image using high-quality Lanczos interpolation."""
        scale = factor or self.upscale_factor
        if scale <= 1:
            return image
        new_size = (int(image.width * scale), int(image.height * scale))
        return image.resize(new_size, Image.Resampling.LANCZOS)

    def to_grayscale_array(self, image: Union[Image.Image, np.ndarray]) -> np.ndarray:
        """Convert PIL Image or numpy array to single-channel grayscale numpy array."""
        if isinstance(image, Image.Image):
            arr = np.array(image.convert("RGB"))
            return cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
        elif isinstance(image, np.ndarray):
            if len(image.shape) == 3:
                return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY if image.shape[2] == 3 else cv2.COLOR_BGRA2GRAY)
            return image.copy()
        else:
            raise TypeError("Unsupported image type")

    def deskew(self, gray: np.ndarray) -> np.ndarray:
        """Detect skew angle and deskew image."""
        coords = np.column_stack(np.where(gray < 200))
        if len(coords) < 50:
            return gray
        rect = cv2.minAreaRect(coords)
        angle = rect[-1]
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle

        if abs(angle) > 15.0 or abs(angle) < 0.5:
            # Ignore extreme or negligible angles
            return gray

        (h, w) = gray.shape[:2]
        center = (w // 2, h // 2)
        m = cv2.getRotationMatrix2D(center, angle, 1.0)
        deskewed = cv2.warpAffine(
            gray, m, (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE
        )
        return deskewed

    def sharpen_kernel(self, gray: np.ndarray) -> np.ndarray:
        """Apply unsharp mask filter to enhance text character edges."""
        gaussian = cv2.GaussianBlur(gray, (0, 0), 2.0)
        sharpened = cv2.addWeighted(gray, 1.5, gaussian, -0.5, 0)
        return sharpened

    def preprocess_profile_standard(self, image: Image.Image) -> Image.Image:
        """
        Profile 1 (Standard): 3x Lanczos -> Grayscale -> CLAHE -> Bilateral Denoise -> Sharpen.
        Best for general name and address reading.
        """
        upscaled = self.upscale(image)
        gray = self.to_grayscale_array(upscaled)
        if gray.shape[0] < 16 or gray.shape[1] < 16:
            return Image.fromarray(gray)
        enhanced = self.clahe.apply(gray)
        denoised = cv2.bilateralFilter(enhanced, 7, 50, 50)
        sharpened = self.sharpen_kernel(denoised)
        return Image.fromarray(sharpened)

    def preprocess_profile_adaptive_thresh(self, image: Image.Image) -> Image.Image:
        """
        Profile 2 (Adaptive Threshold): 3x Lanczos -> Grayscale -> CLAHE -> Adaptive Gaussian Threshold -> Morph Opening.
        Best for noisy background / varying lighting.
        """
        upscaled = self.upscale(image)
        gray = self.to_grayscale_array(upscaled)
        enhanced = self.clahe.apply(gray)
        denoised = cv2.medianBlur(enhanced, 3)
        thresh = cv2.adaptiveThreshold(
            denoised, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 15, 4
        )
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
        opened = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
        return Image.fromarray(opened)

    def preprocess_profile_otsu(self, image: Image.Image) -> Image.Image:
        """
        Profile 3 (Otsu & Deskew): 3x Lanczos -> Grayscale -> Deskew -> Otsu Binarization.
        Best for sharp digit reading (EPIC & Serial box).
        """
        upscaled = self.upscale(image)
        gray = self.to_grayscale_array(upscaled)
        deskewed = self.deskew(gray)
        blur = cv2.GaussianBlur(deskewed, (3, 3), 0)
        _, otsu = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        return Image.fromarray(otsu)

    def preprocess_profile_denoise_heavy(self, image: Image.Image) -> Image.Image:
        """
        Profile 4 (Heavy Denoise): 3x Lanczos -> FastNlMeans Denoising -> CLAHE -> Sharpen.
        Best for degraded / compressed cards.
        """
        upscaled = self.upscale(image)
        gray = self.to_grayscale_array(upscaled)
        denoised = cv2.fastNlMeansDenoising(gray, h=10, templateWindowSize=7, searchWindowSize=21)
        enhanced = self.clahe.apply(denoised)
        sharpened = self.sharpen_kernel(enhanced)
        return Image.fromarray(sharpened)

    def get_preprocessed_image(self, image: Image.Image, profile_name: str = "standard") -> Image.Image:
        """Apply a specified preprocessing profile name."""
        if profile_name == "adaptive_thresh":
            return self.preprocess_profile_adaptive_thresh(image)
        elif profile_name == "otsu":
            return self.preprocess_profile_otsu(image)
        elif profile_name == "denoise_heavy":
            return self.preprocess_profile_denoise_heavy(image)
        else:
            return self.preprocess_profile_standard(image)
