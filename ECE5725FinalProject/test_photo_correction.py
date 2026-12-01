"""Image geometry tests, without a camera or OCR model."""
import unittest
import numpy as np
import cv2
import camera_app


def text_image():
    image = np.full((320, 800, 3), 255, np.uint8)
    for y, text in [(80, 'HELLO WORLD CAMERA'), (160, 'AUTOMATIC TEXT ALIGNMENT'),
                    (240, 'Writing on paper 12345')]:
        cv2.putText(image, text, (35, y), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
    return image


class AutoPhotoTests(unittest.TestCase):
    def correction(self, image):
        self.assertTrue(hasattr(camera_app, 'auto_correct'), 'Automatic photo pipeline is missing')
        return camera_app.auto_correct(image)

    def test_blank_keeps_original(self):
        image = np.full((320, 800, 3), 255, np.uint8)
        out, meta = self.correction(image)
        np.testing.assert_array_equal(out, image)
        self.assertFalse(meta['applied'])

    def test_positive_and_negative_tilt_are_corrected(self):
        image = text_image()
        for angle in [-12, -5, 7, 15]:
            matrix = cv2.getRotationMatrix2D((400, 160), angle, 1)
            tilted = cv2.warpAffine(image, matrix, (800, 320), borderValue=(255, 255, 255))
            out, meta = self.correction(tilted)
            self.assertEqual(meta['deskew']['status'], 'applied', meta)
            self.assertAlmostEqual(meta['deskew']['angle_degrees'], -angle, delta=1.0)
            self.assertGreaterEqual(out.shape[0], tilted.shape[0])
            self.assertGreaterEqual(out.shape[1], tilted.shape[1])
            # The corrected text should not need a second rotation.
            _, second = self.correction(out)
            self.assertNotEqual(second['deskew']['status'], 'applied', second)

    def test_horizontal_is_not_resampled(self):
        image = text_image()
        out, meta = self.correction(image)
        np.testing.assert_array_equal(out, image)
        self.assertFalse(meta['applied'])

    def test_random_noise_has_no_confident_angle(self):
        rng = np.random.default_rng(42)
        image = np.full((320, 800, 3), 255, np.uint8)
        for x, y in rng.integers([10, 10], [790, 310], size=(150, 2)):
            cv2.circle(image, (int(x), int(y)), 2, (0, 0, 0), -1)
        _, meta = self.correction(image)
        self.assertFalse(meta['applied'], meta)

    def test_short_word_is_left_for_manual_review(self):
        image = np.full((200, 500, 3), 255, np.uint8)
        cv2.putText(image, 'CAT', (80, 100), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 0), 2)
        out, meta = self.correction(image)
        self.assertFalse(meta['applied'])
        np.testing.assert_array_equal(out, image)

    def test_expanded_rotation_keeps_all_four_input_corners(self):
        from photo_correction import rotate_expanded
        image = np.full((180, 340, 3), 255, np.uint8)
        points = np.float64([[0, 0, 1], [339, 0, 1], [339, 179, 1], [0, 179, 1]])
        for angle in [-20, 20]:
            out, matrix = rotate_expanded(image, angle)
            mapped = points @ matrix.T
            self.assertTrue((mapped[:, :2] >= 0).all())
            self.assertTrue((mapped[:, 0] <= out.shape[1] - 1).all())
            self.assertTrue((mapped[:, 1] <= out.shape[0] - 1).all())

    def test_perspective_page_and_text_tilt(self):
        paper = text_image()
        rotation = cv2.getRotationMatrix2D((400, 160), 6, 1)
        paper = cv2.warpAffine(paper, rotation, (800, 320), borderValue=(255, 255, 255))
        corners = np.float32([[80, 100], [900, 75], [920, 500], [50, 525]])
        matrix = cv2.getPerspectiveTransform(np.float32([[0, 0], [799, 0], [799, 319], [0, 319]]), corners)
        scene = cv2.warpPerspective(paper, matrix, (1000, 600), borderValue=(30, 30, 30))
        original = scene.copy()
        out, meta = self.correction(scene)
        self.assertEqual(meta['page']['status'], 'applied')
        self.assertEqual(meta['deskew']['status'], 'applied', meta)
        self.assertLess(out.shape[1], scene.shape[1])
        np.testing.assert_array_equal(scene, original)

    def test_missing_cv2_returns_original(self):
        import sys
        from unittest.mock import patch
        image = text_image()
        with patch.dict(sys.modules, {'cv2': None}):
            out, meta = self.correction(image)
        np.testing.assert_array_equal(out, image)
        self.assertFalse(meta['applied'])
        self.assertEqual(meta['page']['status'], 'unavailable')


if __name__ == '__main__':
    unittest.main()
